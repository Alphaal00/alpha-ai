"""Secure Supabase Send Email Hook receiver for ALPHA AI 6.0.

Required Railway variables:
  SEND_EMAIL_HOOK_SECRET   The exact v1,whsec_... secret configured in Supabase
  RESEND_API_KEY           Resend API key
  ALPHA_EMAIL_FROM         Verified sender, e.g. ALPHA AI <auth@your-domain>
"""
import base64
import hashlib
import hmac
import html
import json
import os
import time
import urllib.parse
import urllib.request

MAX_HOOK_BYTES = 20 * 1024
MAX_TIMESTAMP_AGE_SECONDS = 300
RESEND_API_URL = "https://api.resend.com/emails"


class EmailHookError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _secrets():
    raw = os.environ.get("SEND_EMAIL_HOOK_SECRET", "").strip()
    if not raw:
        raise EmailHookError(503, "Email hook signing secret is not configured.")
    decoded = []
    for item in raw.split("|"):
        item = item.strip()
        if not item.startswith("v1,whsec_"):
            continue
        try:
            decoded.append(base64.b64decode(item[len("v1,whsec_"):], validate=True))
        except (ValueError, base64.binascii.Error):
            continue
    if not decoded:
        raise EmailHookError(503, "Email hook signing secret has an invalid format.")
    return decoded


def verify_signature(raw_body, headers, now=None):
    """Verify Standard Webhooks headers without logging or exposing the secret."""
    webhook_id = headers.get("webhook-id", "")
    timestamp = headers.get("webhook-timestamp", "")
    signatures = headers.get("webhook-signature", "")
    if not webhook_id or not timestamp or not signatures:
        raise EmailHookError(401, "Missing webhook signature headers.")
    try:
        timestamp_int = int(timestamp)
    except (TypeError, ValueError):
        raise EmailHookError(401, "Invalid webhook timestamp.")
    current = int(time.time() if now is None else now)
    if abs(current - timestamp_int) > MAX_TIMESTAMP_AGE_SECONDS:
        raise EmailHookError(401, "Webhook timestamp is outside the allowed window.")

    signed_content = webhook_id.encode() + b"." + timestamp.encode() + b"." + raw_body
    supplied = []
    for item in signatures.split():
        version, comma, value = item.partition(",")
        if comma and version == "v1":
            try:
                supplied.append(base64.b64decode(value, validate=True))
            except (ValueError, base64.binascii.Error):
                continue
    if not supplied:
        raise EmailHookError(401, "No supported webhook signature was supplied.")

    for secret in _secrets():
        expected = hmac.new(secret, signed_content, hashlib.sha256).digest()
        if any(hmac.compare_digest(expected, candidate) for candidate in supplied):
            return True
    raise EmailHookError(401, "Webhook signature verification failed.")


def _email_content(payload):
    user = payload.get("user")
    data = payload.get("email_data")
    if not isinstance(user, dict) or not isinstance(data, dict):
        raise EmailHookError(400, "Webhook payload is missing user or email_data.")
    recipient = user.get("email")
    action = data.get("email_action_type")
    token_hash = data.get("token_hash")
    site_url = data.get("site_url")
    redirect_to = data.get("redirect_to")
    if not isinstance(recipient, str) or "@" not in recipient:
        raise EmailHookError(400, "Webhook payload has no valid recipient.")
    if not isinstance(action, str) or not isinstance(token_hash, str) or not token_hash:
        raise EmailHookError(400, "Webhook payload is missing the email action or token hash.")
    if not isinstance(site_url, str) or not site_url.startswith("https://"):
        raise EmailHookError(400, "Webhook payload has no valid HTTPS site URL.")
    if not isinstance(redirect_to, str) or not redirect_to:
        redirect_to = site_url

    verify_url = site_url.rstrip("/") + "/auth/v1/verify?" + urllib.parse.urlencode({
        "token": token_hash,
        "type": action,
        "redirect_to": redirect_to,
    })
    safe_url = html.escape(verify_url, quote=True)
    safe_email = html.escape(recipient)
    token = data.get("token")
    token_text = ""
    if isinstance(token, str) and token:
        token_text = (
            '<p style="margin-top:24px">کد یک‌بارمصرف شما: '
            f'<strong dir="ltr">{html.escape(token)}</strong></p>'
        )

    subjects = {
        "signup": "تأیید ایمیل و فعال‌سازی حساب | ALPHA AI 6.0",
        "recovery": "بازیابی رمز عبور | ALPHA AI 6.0",
        "invite": "دعوت به ALPHA AI 6.0",
        "magiclink": "پیوند ورود امن | ALPHA AI 6.0",
        "email_change": "تأیید تغییر نشانی ایمیل | ALPHA AI 6.0",
        "reauthentication": "تأیید امنیتی حساب | ALPHA AI 6.0",
    }
    subject = subjects.get(action)
    if subject is None:
        raise EmailHookError(400, "Unsupported email action type.")

    if action == "recovery":
        heading = "بازیابی رمز عبور"
        intro = "برای ادامه فرایند بازیابی رمز عبور حساب ALPHA AI، دکمه زیر را انتخاب کنید."
        button = "بازیابی رمز عبور"
    elif action == "email_change":
        heading = "تأیید تغییر ایمیل"
        intro = "برای تأیید تغییر نشانی ایمیل حساب خود، دکمه زیر را انتخاب کنید."
        button = "تأیید تغییر ایمیل"
    else:
        heading = "تأیید ایمیل شما"
        intro = "برای تکمیل فرایند ورود یا ثبت‌نام در ALPHA AI، نشانی ایمیل خود را تأیید کنید."
        button = "تأیید ایمیل و ادامه"

    body = f"""<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"></head>
<body style="margin:0;background:#0b1020;color:#e8edf8;font-family:Tahoma,Arial,sans-serif">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#0b1020;padding:32px 12px">
<tr><td align="center"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background:#151d31;border:1px solid #293653;border-radius:18px;padding:32px">
<tr><td align="center"><div style="font-size:13px;color:#8fb7ff;letter-spacing:1px">⚡ ALPHA AI 6.0</div>
<h1 style="font-size:24px;margin:22px 0;color:#fff">{heading}</h1>
<p style="font-size:15px;line-height:2;color:#d4dced">سلام {safe_email}،</p>
<p style="font-size:15px;line-height:2;color:#d4dced">{intro}</p>
<p style="margin:28px 0"><a href="{safe_url}" style="display:inline-block;background:#3478e5;color:#fff;text-decoration:none;padding:14px 26px;border-radius:10px;font-weight:bold">{button}</a></p>
{token_text}
<p style="font-size:12px;line-height:2;color:#9aa8c0;margin-top:28px">اگر این درخواست از طرف شما نبوده است، این پیام را نادیده بگیرید. برای امنیت حساب، این پیوند را با دیگران به اشتراک نگذارید.</p>
<p style="font-size:12px;color:#7f8da7;margin-top:24px">ALPHA AI 6.0 · دستیار هوشمند شما</p>
</td></tr></table></td></tr></table></body></html>"""
    return recipient, subject, body


def send_with_resend(recipient, subject, html_body):
    api_key = os.environ.get("RESEND_API_KEY", "").strip()
    sender = os.environ.get("ALPHA_EMAIL_FROM", "").strip()
    if not api_key or not sender:
        raise EmailHookError(503, "Email sender is not configured on the application server.")
    payload = json.dumps({
        "from": sender,
        "to": [recipient],
        "subject": subject,
        "html": html_body,
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        RESEND_API_URL,
        data=payload,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=3.5) as response:
            if response.status not in (200, 201, 202):
                raise EmailHookError(503, "Email provider did not accept the message.")
    except EmailHookError:
        raise
    except Exception as error:
        raise EmailHookError(503, "Email provider is temporarily unavailable.") from error


def process_request(raw_body, headers):
    if not isinstance(raw_body, bytes) or len(raw_body) > MAX_HOOK_BYTES:
        raise EmailHookError(413, "Webhook body is too large.")
    verify_signature(raw_body, headers)
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise EmailHookError(400, "Webhook body must be valid JSON.") from error
    if not isinstance(payload, dict):
        raise EmailHookError(400, "Webhook body must be a JSON object.")
    recipient, subject, body = _email_content(payload)
    send_with_resend(recipient, subject, body)
    return {"ok": True}
