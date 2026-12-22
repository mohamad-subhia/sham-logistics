from pydantic import BaseModel, Field


class SendTrackingUpdateBody(BaseModel):
    """Request body for POST /shipments/{id}/notify."""

    send_email: bool = Field(default=True, description="Send HTML email to customer")
    send_whatsapp: bool = Field(
        default=False,
        description="Legacy: same as send_mobile (WhatsApp or SMS per preference)",
    )
    send_mobile: bool = Field(
        default=False,
        description="WhatsApp or SMS via Twilio (preference + TWILIO_* / SMS_ENABLED)",
    )
    #: Override customer phone (E.164). If omitted, uses shipment then customer user.
    whatsapp_phone_e164: str | None = None
