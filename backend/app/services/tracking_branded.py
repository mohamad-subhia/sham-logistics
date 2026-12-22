"""Branded customer tracking notification content (email HTML, plain text, mobile)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape
from typing import Literal, Optional
from urllib.parse import quote

from app.core.config import settings

CustomerLanguage = Literal["ar", "en"]

SLOGAN_AR = "من سوريا إلى العالم"
SLOGAN_EN = "From Syria to the world"
TAGLINE_AR = "منصة لوجستية مدعومة بالذكاء الاصطناعي"
TAGLINE_EN = "AI-powered logistics platform"
SCAN_INSTRUCTION_EN = (
    "Scan the QR code or open the tracking link to follow your shipment."
)
SCAN_INSTRUCTION_AR = "امسح رمز QR أو افتح رابط التتبع لمتابعة شحنتك."
QR_CID = "tracking_qr"
NOTIFICATION_BODY_MAX = 2000

_HTML_TAG_RE = re.compile(r"<[^>]+>")

PLATFORM_LOGO_WIDTH = 140
TENANT_LOGO_MAX_WIDTH = 160
TENANT_LOGO_MAX_HEIGHT = 56
QR_DISPLAY_WIDTH = 180

_LANGUAGE_ATTRS = (
    "language",
    "locale",
    "preferred_language",
    "preferred_locale",
    "notification_language",
    "notification_locale",
)


@dataclass(frozen=True)
class NotifyBranding:
    platform_name: str
    tenant_name: str
    logo_url: Optional[str] = None


def _frontend_base_url() -> str:
    return (settings.PUBLIC_FRONTEND_URL or "http://localhost:3000").rstrip("/")


def normalize_customer_language(
    *,
    explicit: Optional[str] = None,
    user=None,
    shipment=None,
) -> CustomerLanguage:
    """
    Resolve customer notification language.

    No DB language column exists yet on ``User``; when absent, defaults to English.
    Accepts ``ar`` / ``en`` or locale strings (``ar-SY``, ``arabic``, etc.).
    """
    candidates: list[object] = [explicit]
    for obj in (user, shipment):
        if obj is None:
            continue
        for attr in _LANGUAGE_ATTRS:
            candidates.append(getattr(obj, attr, None))

    for raw in candidates:
        lang = _parse_language_value(raw)
        if lang is not None:
            return lang
    return "en"


def _parse_language_value(raw: object) -> Optional[CustomerLanguage]:
    if raw is None:
        return None
    s = str(raw).strip().lower().replace("_", "-")
    if not s:
        return None
    if s.startswith("ar") or s in ("arabic", "arab"):
        return "ar"
    if s.startswith("en") or s in ("english",):
        return "en"
    return "en"


def is_safe_logo_url(url: Optional[str]) -> bool:
    """Allow only http(s) logo URLs for email clients."""
    if not url or not isinstance(url, str):
        return False
    u = url.strip()
    if not u or u.lower() in ("none", "null"):
        return False
    if not u.startswith(("https://", "http://")):
        return False
    lower = u.lower()
    if lower.startswith("javascript:") or lower.startswith("data:"):
        return False
    return len(u) <= 500


def platform_logo_url_for_locale(locale_or_language: Optional[str] = None) -> str:
    """Public Sham Logistics logo URL (served from Next.js ``public/logo``)."""
    lang = normalize_customer_language(explicit=locale_or_language)
    filename = "Logo-ar.png" if lang == "ar" else "Logo-en.png"
    return f"{_frontend_base_url()}/logo/{filename}"


def safe_platform_logo_url(locale_or_language: Optional[str] = None) -> Optional[str]:
    """Return platform logo URL only when safe for ``<img src>``."""
    url = platform_logo_url_for_locale(locale_or_language)
    return url if is_safe_logo_url(url) else None


def platform_slogan_for_locale(locale_or_language: Optional[str] = None) -> str:
    lang = normalize_customer_language(explicit=locale_or_language)
    return SLOGAN_AR if lang == "ar" else SLOGAN_EN


def tenant_branding(tenant) -> NotifyBranding:
    """Build branding from a Tenant ORM row (or None)."""
    platform = (settings.APP_NAME or "Sham Logistics").strip()
    if tenant is None:
        return NotifyBranding(platform_name=platform, tenant_name=platform)
    name = (getattr(tenant, "name", None) or platform).strip() or platform
    raw_logo = getattr(tenant, "logo_url", None)
    logo = raw_logo.strip() if isinstance(raw_logo, str) and raw_logo.strip() else None
    if logo and not is_safe_logo_url(logo):
        logo = None
    return NotifyBranding(platform_name=platform, tenant_name=name, logo_url=logo)


def public_tracking_url(tracking_number: str) -> str:
    """Public customer link — tracking number only, never shipment UUID."""
    base = _frontend_base_url()
    tn = str(tracking_number or "").strip()
    safe_tn = quote(tn, safe="-_.~")
    return f"{base}/tracking/{safe_tn}"


def notification_body_preview(text: str) -> str:
    """Safe plain-text preview for notification history (no HTML/base64)."""
    cleaned = _HTML_TAG_RE.sub(" ", text or "")
    cleaned = " ".join(cleaned.split())
    if len(cleaned) <= NOTIFICATION_BODY_MAX:
        return cleaned
    return cleaned[: NOTIFICATION_BODY_MAX - 1] + "…"


def _esc(value: object) -> str:
    return escape(str(value) if value is not None else "")


def _safe_img_html(
    url: Optional[str],
    alt: str,
    *,
    width: int,
    max_width: Optional[int] = None,
    block: bool = True,
    extra_style: str = "",
) -> str:
    """Render ``<img>`` only when *url* is a safe non-empty http(s) URL."""
    if not url or not is_safe_logo_url(url):
        return ""
    mw = max_width or width
    display = "block" if block else "inline-block"
    margin = "margin:0 auto 8px auto;" if block else ""
    return (
        f'<img src="{_esc(url)}" alt="{_esc(alt)}" width="{width}" '
        f'style="width:{width}px;max-width:{mw}px;height:auto;{display};{margin}{extra_style}" />'
    )


def _email_copy(language: CustomerLanguage) -> dict[str, str]:
    if language == "ar":
        return {
            "greeting": "مرحباً {name}،",
            "shipment_registered": "تم تسجيل شحنتك.",
            "tracking_ready": "تفاصيل تتبع شحنتك جاهزة.",
            "location_updated": "تم تحديث موقع شحنتك.",
            "status_updated": "تم تحديث حالة شحنتك.",
            "status": "الحالة",
            "origin": "المنشأ",
            "destination": "الوجهة",
            "last_location": "آخر موقع مُبلّغ",
            "tracking_number": "رقم التتبع",
            "tracking_link": "رابط التتبع",
            "track_online": "تتبع عبر الإنترنت",
            "scan_primary": SCAN_INSTRUCTION_AR,
            "scan_secondary": SCAN_INSTRUCTION_EN,
            "cta": "فتح التتبع / Open tracking",
            "closing_primary": "شكرًا لاختيارك شام لوجستيك.",
            "closing_secondary": (
                "شحنتك قيد المتابعة — يمكنك تتبعها في أي وقت عبر الرابط أو رمز QR أعلاه."
            ),
            "closing_secondary_en": (
                "Your shipment is on the move — you can track it anytime using the link or QR code above."
            ),
            "thank_plain": "شكرًا لاختيارك شام لوجستيك.",
            "tagline_primary": TAGLINE_AR,
            "tagline_secondary": TAGLINE_EN,
        }
    return {
        "greeting": "Hello {name},",
        "shipment_registered": "Your shipment has been registered.",
        "tracking_ready": "Your shipment tracking details are ready.",
        "location_updated": "Your shipment location has been updated.",
        "status_updated": "Your shipment status has been updated.",
        "status": "Status",
        "origin": "Origin",
        "destination": "Destination",
        "last_location": "Last reported location",
        "tracking_number": "Tracking number",
        "tracking_link": "Tracking link",
        "track_online": "Track online",
        "scan_primary": SCAN_INSTRUCTION_EN,
        "scan_secondary": SCAN_INSTRUCTION_AR,
        "cta": "Open tracking",
        "closing_primary": "Thank you for choosing Sham Logistics.",
        "closing_secondary": (
            "Your shipment is on the move — you can track it anytime using the link or QR code above."
        ),
        "closing_secondary_ar": (
            "شحنتك قيد المتابعة — يمكنك تتبعها في أي وقت عبر الرابط أو رمز QR أعلاه."
        ),
        "thank_plain": "Thank you for choosing Sham Logistics.",
        "tagline_primary": TAGLINE_EN,
        "tagline_secondary": TAGLINE_AR,
    }


def email_copy_for_language(language: CustomerLanguage) -> dict[str, str]:
    return _email_copy(language)


def _tenant_identity_html(branding: NotifyBranding) -> str:
    """Tenant block — image or name only; never duplicate platform name without logo."""
    if branding.logo_url and is_safe_logo_url(branding.logo_url):
        img = _safe_img_html(
            branding.logo_url,
            branding.tenant_name,
            width=TENANT_LOGO_MAX_WIDTH,
            max_width=TENANT_LOGO_MAX_WIDTH,
            extra_style=f"max-height:{TENANT_LOGO_MAX_HEIGHT}px;object-fit:contain;",
        )
        if img:
            return f'<div style="margin-bottom:12px">{img}</div>'

    if branding.tenant_name.strip().lower() != branding.platform_name.strip().lower():
        return (
            f'<div style="font-size:17px;font-weight:600;color:#1a1a2e;margin-bottom:12px">'
            f"{_esc(branding.tenant_name)}</div>"
        )
    return ""


def _brand_header_html(branding: NotifyBranding, language: CustomerLanguage) -> str:
    """Email top block — tenant logo/name only; platform branding stays in the footer."""
    tenant_block = _tenant_identity_html(branding)
    if not tenant_block:
        return ""
    return f"""\
<div style="margin-bottom:20px;text-align:center;padding-bottom:16px;border-bottom:1px solid #eee">
  {tenant_block}
</div>"""


def _closing_html(language: CustomerLanguage) -> str:
    copy = _email_copy(language)
    if language == "ar":
        secondary_alt = copy.get("closing_secondary_en", "")
    else:
        secondary_alt = copy.get("closing_secondary_ar", "")
    secondary_block = (
        f'<p style="margin:8px 0 0 0;font-size:13px;color:#555;line-height:1.5">'
        f"{_esc(copy['closing_secondary'])}</p>"
    )
    if secondary_alt:
        alt_dir = 'ltr' if language == "ar" else 'rtl'
        secondary_block += (
            f'<p dir="{alt_dir}" style="margin:6px 0 0 0;font-size:12px;color:#888;line-height:1.5">'
            f"{_esc(secondary_alt)}</p>"
        )
    return f"""\
<div style="margin:28px 0 8px 0;padding-top:20px;border-top:1px solid #eee">
  <p style="margin:0;font-size:15px;font-weight:600;color:#1a1a2e">{_esc(copy['closing_primary'])}</p>
  {secondary_block}
</div>"""


def _signature_footer_html(branding: NotifyBranding, language: CustomerLanguage) -> str:
    platform_logo_url = safe_platform_logo_url(language)
    logo = _safe_img_html(
        platform_logo_url,
        branding.platform_name,
        width=120,
        max_width=160,
    )
    if not logo:
        logo = (
            f'<div style="font-size:16px;font-weight:700;color:#1a1a2e;margin-bottom:6px">'
            f"{_esc(branding.platform_name)}</div>"
        )

    return f"""\
<div style="margin-top:24px;padding:20px 16px;background:#f7f7f8;border-top:1px solid #e5e5e5;text-align:center;border-radius:0 0 8px 8px">
  {logo}
  <div style="font-size:14px;font-weight:600;color:#1a1a2e;margin-top:8px">
    {_esc(branding.platform_name)}
  </div>
  <div style="font-size:12px;color:#555;margin-top:8px;line-height:1.6">
    {SLOGAN_EN}<br />
    <span dir="rtl">{SLOGAN_AR}</span>
  </div>
  <div style="font-size:10px;color:#999;margin-top:10px;line-height:1.5">
    {TAGLINE_EN}<br />
    <span dir="rtl">{TAGLINE_AR}</span>
  </div>
</div>"""


def _qr_block_html(include_qr: bool) -> str:
    if not include_qr:
        return ""
    w = QR_DISPLAY_WIDTH
    return f"""\
<div style="text-align:center;margin:24px 0 28px 0">
  <img src="cid:tracking_qr" alt="Tracking QR code" width="{w}" height="{w}"
       style="display:block;margin:0 auto;border:1px solid #eee;border-radius:8px;width:{w}px;height:{w}px;max-width:220px" />
</div>"""


def render_branded_email_html(
    *,
    branding: NotifyBranding,
    greeting: str,
    intro_html: str,
    tracking_number: str,
    tracking_url: str,
    include_qr: bool,
    language: CustomerLanguage = "en",
    extra_lines: Optional[list[str]] = None,
) -> str:
    copy = _email_copy(language)
    dir_attr = "rtl" if language == "ar" else "ltr"
    text_align = "right" if language == "ar" else "left"
    list_pad = "padding-right:20px;padding-left:0" if language == "ar" else "padding-left:20px"

    extras = ""
    if extra_lines:
        items = "".join(f"<li>{_esc(line)}</li>" for line in extra_lines)
        extras = f'<ul style="margin:12px 0;{list_pad}">{items}</ul>'

    scan_secondary_dir = "ltr" if language == "ar" else "rtl"
    scan_secondary_align = "left" if language == "ar" else "right"

    return f"""\
<html><body dir="{dir_attr}" style="font-family:system-ui,-apple-system,sans-serif;line-height:1.5;color:#222;max-width:560px;margin:0 auto;padding:16px;text-align:{text_align}">
  {_brand_header_html(branding, language)}
  <p>{_esc(greeting)}</p>
  {intro_html}
  {extras}
  <p style="margin:16px 0">
    <strong>{_esc(copy["scan_primary"])}</strong><br />
    <span dir="{scan_secondary_dir}" style="display:inline-block;margin-top:4px;text-align:{scan_secondary_align}">{_esc(copy["scan_secondary"])}</span>
  </p>
  <p style="font-size:15px">
    {_esc(copy["tracking_number"])}: <strong>{_esc(tracking_number)}</strong>
  </p>
  <p style="margin:16px 0">
    <a href="{_esc(tracking_url)}"
       style="display:inline-block;background:#c8a951;color:#fff;text-decoration:none;
              padding:10px 20px;border-radius:6px;font-weight:600">
      {_esc(copy["cta"])}
    </a>
  </p>
  <p style="font-size:12px;word-break:break-all;color:#555">{_esc(tracking_url)}</p>
  {_qr_block_html(include_qr)}
  {_closing_html(language)}
  {_signature_footer_html(branding, language)}
</body></html>"""


def build_branded_plain_footer(
    branding: NotifyBranding,
    language: CustomerLanguage = "en",
) -> str:
    copy = _email_copy(language)
    slogan = platform_slogan_for_locale(language)
    slogan_other = SLOGAN_AR if language == "en" else SLOGAN_EN
    return (
        f"\n\n{copy['thank_plain']}\n"
        f"{copy['closing_secondary']}\n\n"
        f"— {branding.platform_name}\n"
        f"{slogan}\n"
        f"{slogan_other}\n"
        f"{copy['scan_primary']}"
    )


def build_tracking_mobile_message(
    tracking_number: str,
    url: str,
    branding: NotifyBranding,
    *,
    language: CustomerLanguage = "en",
    status_label: Optional[str] = None,
    route_hint: Optional[str] = None,
) -> str:
    slogan = platform_slogan_for_locale(language)
    platform = branding.platform_name

    if language == "ar":
        parts = [f"{platform} — {slogan}", f"رقم التتبع: {tracking_number}"]
        if status_label:
            parts.append(f"الحالة: {status_label}")
        if route_hint:
            parts.append(route_hint)
        parts.append(f"رابط التتبع: {url}")
    else:
        parts = [f"{platform} — {slogan}", f"Tracking number: {tracking_number}"]
        if status_label:
            parts.append(f"Status: {status_label}")
        if route_hint:
            parts.append(route_hint)
        parts.append(f"Tracking link: {url}")

    msg = " — ".join(p for p in parts if p)
    return msg[:1500]
