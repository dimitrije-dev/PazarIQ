from __future__ import annotations

from datetime import date

from PySide6.QtCore import QSettings

from app.email.smtp_sender import EmailSettings, SmtpSender

ORGANIZATION = "BrandPriceMonitor"


def _store() -> QSettings:
    # QSettings needs no QApplication, so the desktop window and the scheduled
    # headless run read exactly the same configuration.
    return QSettings(ORGANIZATION, ORGANIZATION)


def is_configured() -> bool:
    store = _store()
    return all(str(store.value(f"email/{key}", "")).strip() for key in ("host", "email", "recipient"))


def load_email_settings() -> EmailSettings:
    store = _store()
    host = str(store.value("email/host", "")).strip()
    sender = str(store.value("email/email", "")).strip()
    recipient = str(store.value("email/recipient", "")).strip()
    missing = [name for name, value in (("SMTP server", host), ("your address", sender), ("recipient", recipient)) if not value]
    if missing:
        raise ValueError(f"Settings → Email is incomplete ({', '.join(missing)})")
    return EmailSettings(
        host=host, port=int(store.value("email/port", 587)), email=sender, recipient=recipient,
        use_tls=str(store.value("email/use_tls", "true")).lower() in {"1", "true"},
        preset=str(store.value("email/preset", "Custom")),
    )


def send_report(result, report_date: date | None = None) -> None:
    """Deliver a finished analysis; the cid: render is the one mail clients display."""
    settings = load_email_settings()
    html = result.email_html
    if not html or not html.exists():
        raise ValueError("The HTML report was not generated, so there is nothing to send")
    excel = next((path for path in result.report_files if path.suffix == ".xlsx"), None)
    images = {path.stem: path for path in result.report_files if path.suffix == ".png"}
    subject = f"PazarIQ • {result.brand_name} • {report_date or date.today():%d.%m.%Y}"
    SmtpSender().send(settings, subject, html, [excel] if excel else [], images)
