from unittest.mock import patch

import pytest

from config.config import config
from models.epub_metadata import EpubMetadata
from models.users import Users

URL = "/api/user/kindle"
SEND = "/api/books/kindle-test/send-to-kindle"
SETTINGS = dict(host="smtp.example.org", port=587, starttls=True, username="reader",
                password="private-password", from_address="reader@example.org",
                kindle_address="reader@kindle.com")


def test_kindle_requires_login(client):
    assert client.get(URL).status_code == 401
    assert client.put(URL, json=SETTINGS).status_code == 401
    assert client.post(SEND).status_code == 401


@pytest.mark.parametrize("change", [
    {"port": 0}, {"port": True}, {"starttls": "false"}, {"host": "smtp://example.org"},
    {"password": ""}, {"kindle_address": "invalid"}, {"from_address": "a@example.org\nBcc: bad"},
])
def test_invalid_settings(client, headers, change):
    assert client.put(URL, json=SETTINGS | change, headers=headers).status_code == 400


def test_private_settings(client, headers, headers_other_user, db_session):
    assert not client.get(URL, headers=headers).json["configured"]
    saved = client.put(URL, json=SETTINGS, headers=headers)
    assert saved.status_code == 200
    assert "password" not in saved.json["settings"]
    assert client.get(URL, headers=headers).json == saved.json
    encrypted = db_session.get(Users, 2).kindle_settings
    assert encrypted and SETTINGS["password"] not in encrypted
    assert not client.get(URL, headers=headers_other_user).json["configured"]
    assert client.post(SEND, headers=headers_other_user).status_code == 409
    changed = SETTINGS | {"host": "other.example.org", "password": ""}
    assert client.put(URL, json=changed, headers=headers).status_code == 400
    assert not client.delete(URL, headers=headers).json["configured"]
    assert client.post(SEND, headers=headers).status_code == 409


@pytest.mark.parametrize("starttls", [True, False])
def test_send_epub(client, headers, db_session, tmp_path, monkeypatch, starttls):
    monkeypatch.setattr(config, "BASE_DIRECTORY", str(tmp_path))
    (tmp_path / "book.epub").write_bytes(b"book content")
    book = EpubMetadata(identifier="kindle-test", relative_path="book.epub", title="Test")
    db_session.add(book)
    db_session.commit()
    settings = SETTINGS | {"starttls": starttls, "port": 587 if starttls else 465}
    try:
        assert client.put(URL, json=settings, headers=headers).status_code == 200
        edited = settings | {"password": "", "kindle_address": "updated@kindle.com"}
        assert client.put(URL, json=edited, headers=headers).status_code == 200
        with patch("functions.kindle.PublicSMTP") as factory:
            smtp = factory.return_value.__enter__.return_value
            response = client.post(SEND, headers=headers, json={"kindle_address": "ignored@example.org"})
            assert response.status_code == 200
            assert smtp.starttls.called == starttls
            smtp.login.assert_called_once_with("reader", SETTINGS["password"])
            message = smtp.send_message.call_args.args[0]
            assert str(message["To"]) == edited["kindle_address"]
            assert str(message["From"]) == edited["from_address"]
            attachment, = message.iter_attachments()
            assert attachment.get_content_type() == "application/epub+zip"
            assert attachment.get_payload(decode=True) == b"book content"
            smtp.login.side_effect = OSError(SETTINGS["password"])
            failure = client.post(SEND, headers=headers)
            assert failure.status_code == 502
            assert SETTINGS["password"] not in failure.text
    finally:
        client.delete(URL, headers=headers)
        db_session.delete(book)
        db_session.commit()


def test_private_network_blocked():
    from functions.kindle import PublicSMTP
    with patch("socket.create_connection") as connect, pytest.raises(OSError):
        PublicSMTP(SETTINGS | {"host": "127.0.0.1"})
    connect.assert_not_called()


def test_reject_outside_library(tmp_path, monkeypatch):
    from functions.kindle import send_epub
    monkeypatch.setattr(config, "BASE_DIRECTORY", str(tmp_path / "library"))
    (tmp_path / "library").mkdir()
    (tmp_path / "private.epub").write_bytes(b"private")
    (tmp_path / "library" / "link.epub").symlink_to(tmp_path / "private.epub")
    for path in ("../private.epub", "link.epub"):
        with pytest.raises(FileNotFoundError):
            send_epub(SETTINGS, path, "Book")
