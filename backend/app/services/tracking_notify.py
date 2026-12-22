"""Build public tracking URLs and branded customer message bodies."""

from __future__ import annotations

from typing import Optional

from app.services.tracking_branded import (
    CustomerLanguage,
    NotifyBranding,
    SLOGAN_AR,
    SLOGAN_EN,
    email_copy_for_language,
    build_branded_plain_footer,
    build_tracking_mobile_message,
    normalize_customer_language,
    notification_body_preview,
    public_tracking_url,
    render_branded_email_html,
    tenant_branding,
)

__all__ = [
    "NotifyBranding",
    "SLOGAN_AR",
    "SLOGAN_EN",
    "build_location_update_email",
    "build_location_update_sms",
    "build_shipment_created_email",
    "build_shipment_created_mobile",
    "build_shipment_status_update_email",
    "build_shipment_status_update_mobile",
    "build_tracking_email",
    "build_whatsapp_message",
    "normalize_customer_language",
    "notification_body_preview",
    "public_tracking_url",
    "tenant_branding",
]


def _default_branding() -> NotifyBranding:
    return NotifyBranding(platform_name="Sham Logistics", tenant_name="Sham Logistics")


def _resolve_language(language: Optional[str], **kwargs) -> CustomerLanguage:
    if language is not None:
        return normalize_customer_language(explicit=language, **kwargs)
    return normalize_customer_language(**kwargs)


def build_tracking_email(
    customer_name: str,
    tracking_number: str,
    url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    qr_available: bool = False,
    language: Optional[str] = None,
) -> tuple[str, str, str]:
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    copy = email_copy_for_language(lang)
    subject = (
        f"تتبع شحنتك — {tracking_number} | Track your shipment"
        if lang == "ar"
        else f"Track your shipment — {tracking_number} | تتبع شحنتك"
    )
    text = (
        f"{copy['greeting'].format(name=customer_name)}\n\n"
        f"{copy['tracking_ready']}\n"
        f"{copy['tracking_number']}: {tracking_number}\n"
        f"{copy['tracking_link']}: {url}\n"
        + build_branded_plain_footer(branding, lang)
    )
    html = render_branded_email_html(
        branding=branding,
        greeting=copy["greeting"].format(name=customer_name),
        intro_html=f"<p>{copy['tracking_ready']}</p>",
        tracking_number=tracking_number,
        tracking_url=url,
        include_qr=qr_available,
        language=lang,
    )
    return subject, text, html


def build_whatsapp_message(
    tracking_number: str,
    url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    language: Optional[str] = None,
) -> str:
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    return build_tracking_mobile_message(tracking_number, url, branding, language=lang)


def build_shipment_created_email(
    customer_name: str,
    tracking_number: str,
    origin_city: str,
    destination_city: str,
    status_label: str,
    tracking_url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    qr_available: bool = False,
    language: Optional[str] = None,
) -> tuple[str, str, str]:
    """Safe customer-facing copy (no internal IDs or billing)."""
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    copy = email_copy_for_language(lang)
    subject = (
        f"تم تسجيل الشحنة — {tracking_number} | Shipment registered"
        if lang == "ar"
        else f"Shipment registered — {tracking_number} | تم تسجيل الشحنة"
    )
    extra = [
        f"{copy['status']}: {status_label}",
        f"{copy['origin']}: {origin_city}",
        f"{copy['destination']}: {destination_city}",
    ]
    text = (
        f"{copy['greeting'].format(name=customer_name)}\n\n"
        f"{copy['shipment_registered']}\n"
        f"{copy['tracking_number']}: {tracking_number}\n"
        f"{copy['status']}: {status_label}\n"
        f"{copy['origin']}: {origin_city}\n"
        f"{copy['destination']}: {destination_city}\n"
        f"{copy['track_online']}: {tracking_url}\n"
        + build_branded_plain_footer(branding, lang)
    )
    html = render_branded_email_html(
        branding=branding,
        greeting=copy["greeting"].format(name=customer_name),
        intro_html=f"<p>{copy['shipment_registered']}</p>",
        tracking_number=tracking_number,
        tracking_url=tracking_url,
        include_qr=qr_available,
        language=lang,
        extra_lines=extra,
    )
    return subject, text, html


def build_shipment_created_mobile(
    tracking_number: str,
    origin_city: str,
    destination_city: str,
    status_label: str,
    tracking_url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    language: Optional[str] = None,
) -> str:
    """Short body for SMS / WhatsApp (no internal IDs)."""
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    route = f"{origin_city} → {destination_city}"
    return build_tracking_mobile_message(
        tracking_number,
        tracking_url,
        branding,
        language=lang,
        status_label=status_label,
        route_hint=route,
    )


def build_location_update_email(
    customer_name: str,
    tracking_number: str,
    status_label: str,
    address: str,
    url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    qr_available: bool = False,
    language: Optional[str] = None,
) -> tuple[str, str, str]:
    safe_addr = str(address).replace("<", "")[:500]
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    copy = email_copy_for_language(lang)
    subject = (
        f"تحديث موقع الشحنة {tracking_number} | Location update"
        if lang == "ar"
        else f"Location update — {tracking_number} | تحديث موقع الشحنة"
    )
    extra = [
        f"{copy['status']}: {status_label}",
        f"{copy['last_location']}: {safe_addr}",
    ]
    text = (
        f"{copy['greeting'].format(name=customer_name)}\n\n"
        f"{copy['location_updated']}\n"
        f"{copy['tracking_number']}: {tracking_number}\n"
        f"{copy['status']}: {status_label}\n"
        f"{copy['last_location']}: {safe_addr}\n"
        f"{copy['track_online']}: {url}\n"
        + build_branded_plain_footer(branding, lang)
    )
    html = render_branded_email_html(
        branding=branding,
        greeting=copy["greeting"].format(name=customer_name),
        intro_html=f"<p>{copy['location_updated']}</p>",
        tracking_number=tracking_number,
        tracking_url=url,
        include_qr=qr_available,
        language=lang,
        extra_lines=extra,
    )
    return subject, text, html


def build_location_update_sms(
    tracking_number: str,
    status_label: str,
    address: str,
    url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    language: Optional[str] = None,
) -> str:
    short = str(address)[:80] + ("…" if len(str(address)) > 80 else "")
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    route = f"{status_label} | {short}"
    return build_tracking_mobile_message(
        tracking_number,
        url,
        branding,
        language=lang,
        route_hint=route,
    )


def build_shipment_status_update_email(
    customer_name: str,
    tracking_number: str,
    status_label: str,
    extra_line: str,
    url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    language: Optional[str] = None,
    qr_available: bool = False,
) -> tuple[str, str, str]:
    """Customer email when shipment status or assignment changes."""
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    copy = email_copy_for_language(lang)
    subject = (
        f"تحديث الشحنة {tracking_number} | Shipment update"
        if lang == "ar"
        else f"Shipment update — {tracking_number} | تحديث الشحنة"
    )
    extra = [f"{copy['status']}: {status_label}", extra_line]
    intro = copy["status_updated"]
    text = (
        f"{copy['greeting'].format(name=customer_name)}\n\n"
        f"{intro}\n"
        f"{copy['tracking_number']}: {tracking_number}\n"
        f"{copy['status']}: {status_label}\n"
        f"{extra_line}\n"
        f"{copy['track_online']}: {url}\n"
        + build_branded_plain_footer(branding, lang)
    )
    html = render_branded_email_html(
        branding=branding,
        greeting=copy["greeting"].format(name=customer_name),
        intro_html=f"<p>{intro}</p>",
        tracking_number=tracking_number,
        tracking_url=url,
        include_qr=qr_available,
        language=lang,
        extra_lines=extra,
    )
    return subject, text, html


def build_shipment_status_update_mobile(
    tracking_number: str,
    status_label: str,
    extra_line: str,
    url: str,
    *,
    branding: Optional[NotifyBranding] = None,
    language: Optional[str] = None,
) -> str:
    branding = branding or _default_branding()
    lang = _resolve_language(language)
    route = f"{status_label} | {extra_line[:60]}"
    return build_tracking_mobile_message(
        tracking_number,
        url,
        branding,
        language=lang,
        status_label=status_label,
        route_hint=route,
    )
