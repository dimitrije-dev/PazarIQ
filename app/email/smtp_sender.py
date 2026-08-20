from __future__ import annotations

import mimetypes
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path

import keyring
from pydantic import BaseModel, Field, field_validator

ADDRESS = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmailSettings(BaseModel):
    host: str
    port: int = Field(default=587, ge=1, le=65535)
    email: str
    recipient: str
    use_tls: bool = True
    preset: str = "Custom"

    @field_validator("host")
    @classmethod
    def _host_present(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("SMTP host is required (Gmail uses smtp.gmail.com)")
        return value.strip()

    @field_validator("email", "recipient")
    @classmethod
    def _valid_address(cls, value: str, info) -> str:
        """An empty recipient reaches the server as RCPT TO:<> and is rejected with an
        opaque 555 syntax error, so refuse it here with a message that names the field."""
        field = "Your email address" if info.field_name == "email" else "Recipient"
        value = value.strip()
        if not value:
            raise ValueError(f"{field} is required")
        if not ADDRESS.match(value):
            raise ValueError(f"{field} does not look like an email address: {value!r}")
        return value


class SmtpSender:
    KEYRING_SERVICE = "Brand Price Monitor SMTP"

    @staticmethod
    def normalize_password(password: str) -> str:
        """Google shows app passwords as four spaced groups; the spaces are presentation
        only and SMTP rejects them, so store and send the bare characters."""
        return "".join(password.split())

    @classmethod
    def save_password(cls, email: str, password: str) -> None:
        keyring.set_password(cls.KEYRING_SERVICE, email, cls.normalize_password(password))

    @classmethod
    def get_password(cls, email: str) -> str | None:
        return keyring.get_password(cls.KEYRING_SERVICE, email)

    @classmethod
    def forget_password(cls, email: str) -> None:
        try:
            keyring.delete_password(cls.KEYRING_SERVICE, email)
        except keyring.errors.PasswordDeleteError:
            pass

    @classmethod
    def describe_password(cls, email: str) -> str:
        stored = cls.get_password(email) if email else None
        if not stored:
            return "No password stored yet for this address."
        if len(stored) == 16:
            return "A 16-character app password is stored for this address."
        return f"A {len(stored)}-character password is stored — a Google app password is exactly 16 characters, so this looks like the wrong text was pasted."

    def send(self, settings: EmailSettings, subject: str, html_path: Path, attachments: list[Path] | None = None, inline_images: dict[str, Path] | None = None, password: str | None = None) -> None:
        password = self.normalize_password(password) if password else self.get_password(settings.email)
        if not password:
            raise ValueError("No SMTP password is stored for this email address")
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = settings.email, settings.recipient, subject
        message.set_content("Your PazarIQ price report is attached. Please view the HTML version of this message.")
        message.add_alternative(html_path.read_text(encoding="utf-8"), subtype="html")
        html_part = message.get_payload()[-1]
        for cid, image_path in (inline_images or {}).items():
            mime, _ = mimetypes.guess_type(image_path)
            maintype, subtype = (mime or "image/png").split("/", 1)
            html_part.add_related(image_path.read_bytes(), maintype=maintype, subtype=subtype, cid=f"<{cid}>", filename=image_path.name)
        for path in attachments or []:
            mime, _ = mimetypes.guess_type(path)
            maintype, subtype = (mime or "application/octet-stream").split("/", 1)
            message.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)
        with smtplib.SMTP(settings.host, settings.port, timeout=30) as server:
            server.ehlo()
            if settings.use_tls:
                server.starttls()
                server.ehlo()
            try:
                server.login(settings.email, password)
            except smtplib.SMTPAuthenticationError as exc:
                raise ValueError(self._auth_help(settings, password)) from exc
            server.send_message(message)

    @staticmethod
    def _auth_help(settings: EmailSettings, password: str) -> str:
        """A bare 535 tells the user nothing, so name the two things that actually cause it."""
        lines = [f"{settings.host} rejected the username and password for {settings.email}."]
        if "gmail" in settings.host:
            if len(password) != 16:
                lines.append(f"The stored password is {len(password)} characters. A Google app password is exactly 16 letters — copy only the code itself, not the surrounding text.")
            else:
                lines.append("Check that the app password was generated for this exact Google account, and that it has not been revoked.")
            lines.append("Your normal Gmail password will never work here: Google requires an app password from myaccount.google.com/apppasswords.")
        return "\n\n".join(lines)

    def send_test(self, settings: EmailSettings, password: str | None = None) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.html"
            path.write_text("<h1>PazarIQ</h1><p>Your SMTP settings work.</p>", encoding="utf-8")
            self.send(settings, "PazarIQ • Test email", path, password=password)
