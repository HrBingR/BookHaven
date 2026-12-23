from cryptography.fernet import InvalidToken
from flask import Blueprint, jsonify, request

from functions.db import get_session
from functions.extensions import limiter
from functions.kindle import AttachmentTooLarge, decrypt_settings, encrypt_settings, send_epub, validate_settings
from functions.roles import login_required
from models.epub_metadata import EpubMetadata
from models.users import Users

kindle_bp = Blueprint("kindle", __name__, url_prefix="/api")


@kindle_bp.route("/user/kindle", methods=["GET", "PUT", "DELETE"])
@login_required
def kindle_settings(token_state):
    if token_state == "no_token":
        return jsonify(error="Sign in to manage Kindle settings."), 401
    with get_session() as session:
        user = session.get(Users, token_state["user_id"])
        if request.method == "DELETE":
            user.kindle_settings = None
            session.commit()
            return jsonify(configured=False)
        try:
            settings = decrypt_settings(user.kindle_settings)
        except InvalidToken:
            settings = None
        if request.method == "PUT":
            try:
                settings = validate_settings(request.get_json(silent=True), settings)
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            user.kindle_settings = encrypt_settings(settings)
            session.commit()
        if settings:
            settings.pop("password")
        return jsonify(configured=bool(settings), settings=settings), 200, {"Cache-Control": "no-store"}


@kindle_bp.post("/books/<string:identifier>/send-to-kindle")
@login_required
@limiter.limit("5 per minute")
def send_to_kindle(identifier, token_state):
    if token_state == "no_token":
        return jsonify(error="Sign in to send books."), 401
    with get_session() as session:
        user = session.get(Users, token_state["user_id"])
        try:
            settings = decrypt_settings(user.kindle_settings)
        except InvalidToken:
            settings = None
        if not settings:
            return jsonify(error="Set up Send to Kindle in Account Settings first."), 409
        book = session.query(EpubMetadata).filter_by(identifier=identifier).first()
        if not book or not book.relative_path:
            return jsonify(error="Book not found."), 404
        path, title = book.relative_path, book.title
    try:
        send_epub(settings, path, title)
    except FileNotFoundError:
        return jsonify(error="EPUB file not found."), 404
    except AttachmentTooLarge:
        return jsonify(error="The EPUB exceeds BookHaven’s 50 MiB email limit."), 413
    except (OSError, ValueError):
        return jsonify(error="Could not send the book. Check your SMTP settings and mail provider limits."), 502
    return jsonify(message="Your mail server accepted the book for delivery.")
