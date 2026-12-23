import ipaddress
import json
import re
import smtplib
import socket
import ssl
from email.message import EmailMessage
from pathlib import Path

from cryptography.fernet import Fernet
from email_validator import validate_email
from flask import current_app

from config.config import config


def encrypt_settings(settings):
    cipher = Fernet(current_app.config["FERNET_KEY"])
    return cipher.encrypt(json.dumps(settings).encode()).decode()


def decrypt_settings(value):
    cipher = Fernet(current_app.config["FERNET_KEY"])
    return json.loads(cipher.decrypt(value)) if value else None


def validate_settings(data, previous):
    if not isinstance(data, dict):
        raise ValueError("Expected SMTP settings.")
    settings = {}
    for field in ("host", "username", "from_address", "kindle_address"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 255 or not value.isprintable():
            raise ValueError("Enter a valid SMTP host, username and both addresses.")
        settings[field] = value.strip()
    host = settings["host"].lower()
    if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
           for part in host.split(".")):
        raise ValueError("Enter an SMTP hostname without a scheme or port.")
    settings["host"] = host
    for field in ("from_address", "kindle_address"):
        settings[field] = validate_email(settings[field], check_deliverability=False,
                                         allow_smtputf8=False).normalized
    port = data.get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Enter a port between 1 and 65535.")
    if not isinstance(data.get("starttls"), bool):
        raise ValueError("Choose a TLS mode.")
    settings.update(port=port, starttls=data["starttls"])
    password = data.get("password", "")
    # Never forward an existing password to a newly selected server.
    if password == "" and previous and all(previous[k] == settings[k]
                                           for k in ("host", "port", "starttls", "username")):
        password = previous["password"]
    if not isinstance(password, str) or not password or len(password) > 2048 or not password.isprintable():
        raise ValueError("Enter the SMTP password for this server and username.")
    settings["password"] = password
    return settings


class PublicSMTP(smtplib.SMTP):
    """Connect only to vetted addresses while retaining the hostname for TLS."""

    def __init__(self, settings):
        self.context = ssl.create_default_context()
        self.implicit_tls = not settings["starttls"]
        super().__init__(settings["host"], settings["port"], timeout=20)

    def _get_socket(self, host, port, timeout):
        for _, _, _, _, address in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
            ip = ipaddress.ip_address(address[0])
            if not ip.is_global or ip.is_multicast:
                continue
            try:
                sock = socket.create_connection((str(ip), port), timeout)
            except OSError:
                continue
            if self.implicit_tls:
                return self.context.wrap_socket(sock, server_hostname=host)
            return sock
        raise OSError("No reachable public SMTP address")


class AttachmentTooLarge(Exception):
    pass


def send_epub(settings, relative_path, title):
    root = Path(config.BASE_DIRECTORY).resolve()
    path = (root / relative_path).resolve()
    in_library = path.is_relative_to(root)
    if config.UPLOADS_ENABLED and config.UPLOADS_DIRECTORY:
        in_library |= path.is_relative_to(Path(config.UPLOADS_DIRECTORY).resolve())
    if not in_library or path.suffix.lower() != ".epub" or not path.is_file():
        raise FileNotFoundError
    if path.stat().st_size > 50 * 1024 * 1024:
        raise AttachmentTooLarge
    message = EmailMessage()
    message["From"] = settings["from_address"]
    message["To"] = settings["kindle_address"]
    message["Subject"] = " ".join((title or path.stem).splitlines())
    message.set_content("Sent from BookHaven.")
    message.add_attachment(path.read_bytes(), maintype="application", subtype="epub+zip",
                           filename=" ".join(path.name.splitlines()))
    with PublicSMTP(settings) as smtp:
        if settings["starttls"]:
            smtp.starttls(context=smtp.context)
        smtp.login(settings["username"], settings["password"])
        smtp.send_message(message)
