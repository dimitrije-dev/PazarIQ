from __future__ import annotations

import mimetypes
import smtplib
from email.message import EmailMessage
from pathlib import Path

import keyring
from pydantic import BaseModel, EmailStr, Field


class EmailSettings(BaseModel):
    host: str
    port: int = Field(default=587, ge=1, le=65535)
    email: str
    recipient: str
    use_tls: bool = True
    preset: str = "Custom"


class SmtpSender:
    KEYRING_SERVICE = "Brand Price Monitor SMTP"

    @classmethod
    def save_password(cls, email: str, password: str) -> None:
        keyring.set_password(cls.KEYRING_SERVICE, email, password)

    @classmethod
    def get_password(cls, email: str) -> str | None:
        return keyring.get_password(cls.KEYRING_SERVICE, email)

    def send(self, settings: EmailSettings, subject: str, html_path: Path, attachments: list[Path] | None = None, inline_images: dict[str, Path] | None = None, password: str | None = None) -> None:
        password = password or self.get_password(settings.email)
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
            server.login(settings.email, password)
            server.send_message(message)

    def send_test(self, settings: EmailSettings, password: str | None = None) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.html"
            path.write_text("<h1>PazarIQ</h1><p>Your SMTP settings work.</p>", encoding="utf-8")
            self.send(settings, "PazarIQ • Test email", path, password=password)
