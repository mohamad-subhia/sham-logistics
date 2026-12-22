"""Unit tests for export service (CSV, Excel, PDF)."""

from app.services.export_service import export_rows


def test_export_csv_contains_header():
    rows = [
        {
            "occurred_at": "2026-01-01T00:00:00+00:00",
            "action": "create",
            "event_type": "shipment",
            "actor_name": "Admin",
            "actor_role": "org_admin",
            "old_values": None,
            "new_values": {"status": "created"},
        }
    ]
    content, media_type, ext = export_rows(rows, "csv", title="Test")
    text = content.decode("utf-8-sig")
    assert media_type == "text/csv"
    assert ext == "csv"
    assert "occurred_at" in text
    assert "create" in text


def test_export_excel_returns_xlsx_bytes():
    rows = [
        {
            "occurred_at": "2026-01-01T00:00:00+00:00",
            "action": "shipment_status_changed",
            "event_type": "status_change",
            "actor_name": "Manager",
            "actor_role": "logistics_manager",
            "old_values": {"status": "created"},
            "new_values": {"status": "assigned"},
        }
    ]
    content, media_type, ext = export_rows(rows, "excel", title="Timeline")
    assert media_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert ext == "xlsx"
    assert content[:2] == b"PK"


def test_export_pdf_returns_pdf_bytes():
    rows = [
        {
            "created_at": "2026-01-01T00:00:00+00:00",
            "action": "login_success",
            "entity_type": "user",
            "actor_name": "User",
            "actor_role": "org_admin",
            "old_values": None,
            "new_values": None,
        }
    ]
    content, media_type, ext = export_rows(rows, "pdf", title="Audit")
    assert media_type == "application/pdf"
    assert ext == "pdf"
    assert content.startswith(b"%PDF")
