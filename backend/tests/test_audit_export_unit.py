"""Unit tests for audit export with Arabic UTF-8 content."""

from app.services.export_service import export_rows


def test_csv_export_preserves_arabic_utf8_bom():
    rows = [
        {
            "occurred_at": "2026-05-27T10:00:00+00:00",
            "action": "create",
            "event_type": "shipment",
            "actor_name": "مدير العمليات",
            "actor_role": "org_admin",
            "old_values": {"city": "دمشق"},
            "new_values": {"city": "حلب"},
        }
    ]
    content, media_type, ext = export_rows(rows, "csv")
    text = content.decode("utf-8-sig")
    assert media_type == "text/csv"
    assert ext == "csv"
    assert "مدير العمليات" in text
    assert "دمشق" in text


def test_export_filename_extensions():
    rows = [{"occurred_at": "t", "action": "a", "event_type": "e", "actor_name": "n", "actor_role": "r", "old_values": None, "new_values": None}]
    _, _, csv_ext = export_rows(rows, "csv")
    _, _, xlsx_ext = export_rows(rows, "excel")
    _, _, pdf_ext = export_rows(rows, "pdf")
    assert csv_ext == "csv"
    assert xlsx_ext == "xlsx"
    assert pdf_ext == "pdf"
