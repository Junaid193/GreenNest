from email.utils import parseaddr
import logging

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
import requests

logger = logging.getLogger(__name__)


class BrevoEmailError(Exception):
    """Raised when sending an email via Brevo Transactional Email API fails."""

    def __init__(
        self,
        detail: str,
        *,
        is_config_error: bool = False,
        is_auth_error: bool = False,
    ):
        super().__init__(detail)
        self.detail = detail
        self.is_config_error = is_config_error
        self.is_auth_error = is_auth_error


def _parse_email_address(raw_value: str) -> dict | None:
    name, addr = parseaddr((raw_value or "").strip())
    addr = addr.strip()
    if not addr:
        return None
    entry = {"email": addr}
    if name.strip():
        entry["name"] = name.strip()
    return entry


def _build_brevo_payload(message) -> dict | None:
    raw_from = (
        getattr(message, "from_email", "")
        or getattr(settings, "DEFAULT_FROM_EMAIL", "")
        or ""
    ).strip()
    parsed_name, parsed_email = parseaddr(raw_from)
    sender_email = parsed_email.strip()
    if not sender_email:
        raise BrevoEmailError(
            "Sender email address is not configured.",
            is_config_error=True,
        )

    sender_name = (
        getattr(settings, "DEFAULT_FROM_NAME", "")
        or parsed_name
        or "GreenNest"
    ).strip()
    sender = {"email": sender_email}
    if sender_name:
        sender["name"] = sender_name

    to_list = [
        item
        for item in (_parse_email_address(addr) for addr in (message.to or []))
        if item is not None
    ]
    if not to_list:
        return None

    payload = {
        "sender": sender,
        "to": to_list,
        "subject": message.subject or "",
    }

    cc_list = [
        item
        for item in (_parse_email_address(addr) for addr in (getattr(message, "cc", None) or []))
        if item is not None
    ]
    if cc_list:
        payload["cc"] = cc_list

    bcc_list = [
        item
        for item in (_parse_email_address(addr) for addr in (getattr(message, "bcc", None) or []))
        if item is not None
    ]
    if bcc_list:
        payload["bcc"] = bcc_list

    reply_to_list = getattr(message, "reply_to", None) or []
    if reply_to_list:
        reply_to = _parse_email_address(reply_to_list[0])
        if reply_to:
            payload["replyTo"] = reply_to

    text_content = ""
    html_content = ""
    if getattr(message, "content_subtype", "plain") == "html":
        html_content = message.body or ""
    else:
        text_content = message.body or ""

    for content, mimetype in getattr(message, "alternatives", None) or []:
        if mimetype == "text/html" and content:
            html_content = content
        elif mimetype == "text/plain" and content and not text_content:
            text_content = content

    if text_content:
        payload["textContent"] = text_content
    if html_content:
        payload["htmlContent"] = html_content
    if not text_content and not html_content:
        payload["textContent"] = " "

    return payload


class BrevoEmailBackend(BaseEmailBackend):
    """Django EmailBackend that delivers mail via Brevo Transactional Email HTTPS API."""

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        api_key = (getattr(settings, "BREVO_API_KEY", "") or "").strip()
        api_url = (
            getattr(settings, "BREVO_API_URL", "https://api.brevo.com/v3/smtp/email")
            or "https://api.brevo.com/v3/smtp/email"
        ).strip()
        timeout = int(getattr(settings, "BREVO_TIMEOUT", getattr(settings, "EMAIL_TIMEOUT", 15)))

        if not api_key:
            logger.error("Brevo email delivery aborted: BREVO_API_KEY is not configured.")
            if not self.fail_silently:
                raise BrevoEmailError(
                    "Email delivery service is not configured. Please contact support or set BREVO_API_KEY.",
                    is_config_error=True,
                )
            return 0

        headers = {
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        }

        sent_count = 0
        for message in email_messages:
            try:
                payload = _build_brevo_payload(message)
            except BrevoEmailError:
                if not self.fail_silently:
                    raise
                continue

            if not payload:
                continue

            try:
                response = requests.post(
                    api_url,
                    headers=headers,
                    json=payload,
                    timeout=timeout,
                )
            except requests.exceptions.Timeout:
                logger.error("Brevo email API request timed out after %ss.", timeout)
                if not self.fail_silently:
                    raise BrevoEmailError(
                        "Unable to send verification email right now. Please try again shortly."
                    )
                continue
            except requests.exceptions.RequestException as exc:
                logger.error("Brevo email API request failed (%s).", exc.__class__.__name__)
                if not self.fail_silently:
                    raise BrevoEmailError(
                        "Unable to send verification email right now. Please try again shortly."
                    )
                continue

            if response.status_code >= 400:
                err_code = "unknown"
                try:
                    err_code = response.json().get("code", "unknown")
                except ValueError:
                    pass

                if response.status_code in (401, 403):
                    logger.error(
                        "Brevo email API authentication failed (HTTP %s, code=%s).",
                        response.status_code,
                        err_code,
                    )
                    if not self.fail_silently:
                        raise BrevoEmailError(
                            "Email service authentication failed. Please verify Brevo API credentials and try again.",
                            is_auth_error=True,
                        )
                else:
                    logger.error(
                        "Brevo email API rejected request (HTTP %s, code=%s).",
                        response.status_code,
                        err_code,
                    )
                    if not self.fail_silently:
                        raise BrevoEmailError(
                            "Unable to send verification email right now. Please try again shortly."
                        )
                continue

            sent_count += 1
            logger.info(
                "Brevo email delivered (status=%s, recipient_count=%s).",
                response.status_code,
                len(payload["to"]),
            )

        return sent_count
