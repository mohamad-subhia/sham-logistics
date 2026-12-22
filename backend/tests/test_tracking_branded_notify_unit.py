"""Branded tracking notification content, QR fail-safe, locale logos, and email dispatch."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.services.email_dispatch import send_email
from app.services.qr_gen import try_tracking_qr_png
from app.services.shipment_created_notify import notify_shipment_created_contacts
from app.services.tracking_branded import (
    SLOGAN_AR,
    SLOGAN_EN,
    is_safe_logo_url,
    normalize_customer_language,
    notification_body_preview,
    platform_logo_url_for_locale,
    public_tracking_url,
    render_branded_email_html,
    tenant_branding,
)
from app.services.tracking_notify import (
    build_shipment_created_email,
    build_shipment_created_mobile,
    build_tracking_email,
    build_whatsapp_message,
)


def test_public_tracking_url_encodes_tracking_number(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="https://track.example.com"),
    )
    url = public_tracking_url("SHAM/TEST 1")
    assert url.startswith("https://track.example.com/tracking/")
    assert "SHAM%2FTEST%201" in url
    assert str(uuid4()) not in url


def test_public_tracking_url_preserves_common_chars(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000"),
    )
    url = public_tracking_url("SHAM-ABC_123")
    assert url == "http://localhost:3000/tracking/SHAM-ABC_123"


def test_platform_logo_url_english_default(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000/"),
    )
    assert platform_logo_url_for_locale("en") == (
        "http://localhost:3000/logo/Logo-en.png"
    )
    assert platform_logo_url_for_locale(None) == (
        "http://localhost:3000/logo/Logo-en.png"
    )
    assert platform_logo_url_for_locale("fr-FR") == (
        "http://localhost:3000/logo/Logo-en.png"
    )


def test_platform_logo_url_arabic(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="https://app.example.com"),
    )
    assert platform_logo_url_for_locale("ar") == (
        "https://app.example.com/logo/Logo-ar.png"
    )
    assert platform_logo_url_for_locale("ar-SY") == (
        "https://app.example.com/logo/Logo-ar.png"
    )


def test_normalize_customer_language_from_user_attribute():
    user = MagicMock()
    user.language = "ar-SY"
    assert normalize_customer_language(user=user) == "ar"

    user.language = None
    user.preferred_locale = "en-US"
    assert normalize_customer_language(user=user) == "en"

    assert normalize_customer_language(user=None, shipment=None) == "en"


def test_email_english_uses_logo_en_and_slogan(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000", APP_NAME="Sham Logistics"),
    )
    branding = tenant_branding(None)
    _subj, text, html = build_shipment_created_email(
        "Ada",
        "TN-99",
        "Damascus",
        "Aleppo",
        "CREATED",
        "https://app.example/tracking/TN-99",
        branding=branding,
        language="en",
    )
    assert SLOGAN_EN in text
    assert "http://localhost:3000/logo/Logo-en.png" in html
    assert SLOGAN_EN in html
    assert "dir=\"ltr\"" in html
    assert "https://app.example/tracking/TN-99" in text
    assert "Scan the QR code" in text
    assert "Thank you for choosing Sham Logistics" in text
    assert "Thank you for choosing Sham Logistics" in html
    assert 'width="120"' in html
    assert "AI-powered logistics platform" in html
    assert 'src=""' not in html
    assert 'src="None"' not in html


def test_email_arabic_uses_logo_ar_and_slogan(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000", APP_NAME="Sham Logistics"),
    )
    branding = tenant_branding(None)
    _subj, text, html = build_shipment_created_email(
        "Ada",
        "TN-99",
        "Damascus",
        "Aleppo",
        "CREATED",
        "https://app.example/tracking/TN-99",
        branding=branding,
        language="ar",
    )
    assert SLOGAN_AR in text
    assert "http://localhost:3000/logo/Logo-ar.png" in html
    assert SLOGAN_AR in html
    assert "dir=\"rtl\"" in html
    assert "امسح رمز QR" in text
    assert "شكرًا لاختيارك شام لوجستيك" in text
    assert "شكرًا لاختيارك شام لوجستيك" in html
    assert 'width="120"' in html
    assert "منصة لوجستية مدعومة بالذكاء الاصطناعي" in html
    assert 'src=""' not in html


def test_no_tenant_id_or_uuid_in_customer_body():
    tenant_id = str(uuid4())
    shipment_id = str(uuid4())
    tenant = MagicMock()
    tenant.name = "Acme Co"
    tenant.logo_url = "https://cdn.example/logo.png"
    branding = tenant_branding(tenant)
    _subj, text, html = build_tracking_email(
        "Bob",
        "TRACK-1",
        "https://app.example/tracking/TRACK-1",
        branding=branding,
        language="en",
    )
    assert tenant_id not in text
    assert shipment_id not in text
    assert tenant_id not in html
    assert shipment_id not in html
    assert "Acme Co" in html
    assert "https://cdn.example/logo.png" in html


def test_unsafe_tenant_logo_not_in_email():
    tenant = MagicMock()
    tenant.name = "Acme Co"
    tenant.logo_url = "javascript:alert(1)"
    branding = tenant_branding(tenant)
    _subj, _text, html = build_tracking_email(
        "Bob",
        "TRACK-1",
        "https://app.example/tracking/TRACK-1",
        branding=branding,
    )
    assert "javascript:" not in html
    assert "Acme Co" in html


def test_mobile_message_english_includes_platform_and_tracking_url():
    tenant = MagicMock()
    tenant.name = "Sham Demo"
    tenant.logo_url = None
    branding = tenant_branding(tenant)
    msg = build_whatsapp_message(
        "TN-1",
        "https://app.example/tracking/TN-1",
        branding=branding,
        language="en",
    )
    assert "Sham Logistics" in msg
    assert "https://app.example/tracking/TN-1" in msg
    assert SLOGAN_EN in msg
    assert "Tracking number:" in msg


def test_mobile_message_arabic_includes_platform_and_tracking_url():
    tenant = MagicMock()
    tenant.name = "Sham Demo"
    tenant.logo_url = None
    branding = tenant_branding(tenant)
    msg = build_whatsapp_message(
        "TN-1",
        "https://app.example/tracking/TN-1",
        branding=branding,
        language="ar",
    )
    assert "Sham Logistics" in msg
    assert SLOGAN_AR in msg
    assert "رقم التتبع:" in msg
    assert "https://app.example/tracking/TN-1" in msg


def test_shipment_created_mobile_includes_platform_and_url():
    tenant = MagicMock()
    tenant.name = "Tenant X"
    tenant.logo_url = None
    branding = tenant_branding(tenant)
    msg = build_shipment_created_mobile(
        "TN-2",
        "Damascus",
        "Aleppo",
        "IN_TRANSIT",
        "https://app.example/tracking/TN-2",
        branding=branding,
        language="en",
    )
    assert "Sham Logistics" in msg
    assert "https://app.example/tracking/TN-2" in msg


def test_notification_body_preview_no_base64_dump():
    blob = "x" * 5000
    preview = notification_body_preview(f"Hello {blob}")
    assert len(preview) <= 2000
    assert "base64" not in preview.lower()


def test_is_safe_logo_url_rejects_unsafe():
    assert is_safe_logo_url("javascript:alert(1)") is False
    assert is_safe_logo_url("data:image/png;base64,abc") is False
    assert is_safe_logo_url("https://cdn.example/logo.png") is True
    assert is_safe_logo_url("") is False
    assert is_safe_logo_url(None) is False
    assert is_safe_logo_url("None") is False
    assert is_safe_logo_url("null") is False


def test_tenant_logo_appears_before_platform_footer(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000", APP_NAME="Sham Logistics"),
    )
    tenant = MagicMock()
    tenant.name = "Acme Co"
    tenant.logo_url = "https://cdn.example/acme.png"
    branding = tenant_branding(tenant)
    html = render_branded_email_html(
        branding=branding,
        greeting="Hello Bob,",
        intro_html="<p>Ready.</p>",
        tracking_number="T-1",
        tracking_url="https://app.example/tracking/T-1",
        include_qr=False,
        language="en",
    )
    tenant_pos = html.index("https://cdn.example/acme.png")
    platform_pos = html.index("http://localhost:3000/logo/Logo-en.png")
    assert tenant_pos < platform_pos
    assert html.index("Hello Bob,") > tenant_pos


def test_missing_tenant_logo_renders_no_tenant_img(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000", APP_NAME="Sham Logistics"),
    )
    tenant = MagicMock()
    tenant.name = "Acme Co"
    tenant.logo_url = None
    branding = tenant_branding(tenant)
    html = render_branded_email_html(
        branding=branding,
        greeting="Hello Bob,",
        intro_html="<p>Your shipment tracking details are ready.</p>",
        tracking_number="TRACK-1",
        tracking_url="https://app.example/tracking/TRACK-1",
        include_qr=False,
        language="en",
    )
    assert "cdn.example" not in html
    assert "Acme Co" in html
    assert 'src=""' not in html
    assert 'src="None"' not in html
    assert "http://localhost:3000/logo/Logo-en.png" in html


def test_platform_logo_img_only_when_safe_url(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="javascript:bad", APP_NAME="Sham Logistics"),
    )
    branding = tenant_branding(None)
    html = render_branded_email_html(
        branding=branding,
        greeting="Hello Bob,",
        intro_html="<p>Ready.</p>",
        tracking_number="T-1",
        tracking_url="https://app.example/tracking/T-1",
        include_qr=False,
        language="en",
    )
    assert "Logo-en.png" not in html
    assert "Sham Logistics" in html
    assert 'src="javascript:' not in html


def test_email_footer_contains_bilingual_slogan_and_tagline(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000", APP_NAME="Sham Logistics"),
    )
    branding = tenant_branding(None)
    _subj, text, html = build_tracking_email(
        "Bob",
        "TRACK-1",
        "https://app.example/tracking/TRACK-1",
        branding=branding,
        language="en",
    )
    assert SLOGAN_EN in html
    assert SLOGAN_AR in html
    assert "From Syria to the world" in html
    assert "من سوريا إلى العالم" in html
    assert "AI-powered logistics platform" in html
    assert "Thank you for choosing Sham Logistics" in text
    assert SLOGAN_EN in text


def test_notification_preview_strips_html_and_has_no_img_urls():
    html_blob = '<img src="https://cdn.example/x.png">Track https://app.example/t'
    preview = notification_body_preview(html_blob)
    assert "<" not in preview
    assert ">" not in preview
    assert "img" not in preview.lower()
    assert "base64" not in preview.lower()


def test_qr_block_width_when_included(monkeypatch):
    monkeypatch.setattr(
        "app.services.tracking_branded.settings",
        MagicMock(PUBLIC_FRONTEND_URL="http://localhost:3000", APP_NAME="Sham Logistics"),
    )
    branding = tenant_branding(None)
    html = render_branded_email_html(
        branding=branding,
        greeting="Hi,",
        intro_html="<p>Ready.</p>",
        tracking_number="QR-1",
        tracking_url="https://app.example/tracking/QR-1",
        include_qr=True,
        language="en",
    )
    assert 'cid:tracking_qr' in html
    assert 'width="180"' in html
    assert "Thank you for choosing Sham Logistics" in html


def test_try_tracking_qr_png_returns_bytes():
    png = try_tracking_qr_png("https://example.com/tracking/ABC")
    assert png is not None
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.asyncio
async def test_qr_failure_does_not_block_email_send(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(
        "app.services.shipment_created_notify.NotificationService.record_notification",
        capture,
    )
    monkeypatch.setattr(
        "app.services.shipment_created_notify.settings",
        MagicMock(
            EMAIL_ENABLED=True,
            SMTP_HOST="smtp.example.com",
            EMAIL_FROM="noreply@example.com",
            WHATSAPP_ENABLED=False,
            SMS_ENABLED=False,
            NOTIFICATION_MOBILE_DEV_MOCK=False,
            ENVIRONMENT="development",
        ),
    )
    monkeypatch.setattr(
        "app.services.shipment_created_notify.try_tracking_qr_png",
        lambda _url: None,
    )

    send_mock = AsyncMock(return_value=True)
    with patch(
        "app.services.shipment_created_notify.send_email",
        send_mock,
    ):
        from app.models.shipment import ShipmentStatus
        from app.models.user import User, UserRole

        shipment = MagicMock()
        shipment.tenant_id = uuid4()
        shipment.id = uuid4()
        shipment.tracking_number = "SHIP-QR-FAIL"
        shipment.status = ShipmentStatus.CREATED
        shipment.origin = {"city": "Damascus"}
        shipment.destination = {"city": "Aleppo"}
        shipment.notification_email = "who@example.com"
        shipment.notification_phone_e164 = None
        shipment.mobile_notify_preference = "auto"

        customer = MagicMock(spec=User)
        customer.id = uuid4()
        customer.full_name = "Test"
        customer.role = UserRole.CUSTOMER

        db = MagicMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()
        db.refresh = AsyncMock()

        await notify_shipment_created_contacts(
            db, shipment=shipment, customer=customer
        )

    send_mock.assert_awaited_once()
    assert send_mock.await_args.kwargs.get("inline_image") is None
    assert recorded[0]["status"] == "SENT"
    assert SLOGAN_EN in recorded[0]["body"]


@pytest.mark.asyncio
async def test_send_email_plain_html_without_inline_still_works(monkeypatch):
    monkeypatch.setattr(
        "app.services.email_dispatch.settings",
        MagicMock(
            EMAIL_ENABLED=True,
            SMTP_HOST="localhost",
            EMAIL_FROM="noreply@example.com",
            EMAIL_FROM_NAME="Sham",
            SMTP_PORT=1025,
            SMTP_USER="",
            SMTP_PASSWORD="",
            SMTP_USE_SSL=False,
            SMTP_USE_TLS=False,
        ),
    )
    with patch(
        "app.services.email_dispatch.aiosmtplib.send",
        new_callable=AsyncMock,
        return_value=None,
    ) as smtp_send:
        ok = await send_email(
            "test@example.com",
            "Subject",
            "Plain body",
            "<html><body>Hi</body></html>",
        )
    assert ok is True
    smtp_send.assert_awaited_once()
    msg = smtp_send.await_args.args[0]
    assert msg.get_payload()[0].get_content().strip() == "Plain body"


@pytest.mark.asyncio
async def test_send_email_attaches_inline_qr_when_provided(monkeypatch):
    monkeypatch.setattr(
        "app.services.email_dispatch.settings",
        MagicMock(
            EMAIL_ENABLED=True,
            SMTP_HOST="localhost",
            EMAIL_FROM="noreply@example.com",
            EMAIL_FROM_NAME="Sham",
            SMTP_PORT=1025,
            SMTP_USER="",
            SMTP_PASSWORD="",
            SMTP_USE_SSL=False,
            SMTP_USE_TLS=False,
        ),
    )
    png = try_tracking_qr_png("https://example.com/tracking/X")
    with patch(
        "app.services.email_dispatch.aiosmtplib.send",
        new_callable=AsyncMock,
        return_value=None,
    ) as smtp_send:
        ok = await send_email(
            "test@example.com",
            "Subject",
            "Plain",
            '<html><body><img src="cid:tracking_qr"/></body></html>',
            inline_image=(png, "tracking_qr"),
        )
    assert ok is True
    msg = smtp_send.await_args.args[0]
    payload = msg.get_payload()
    assert len(payload) >= 2
