"""Export audit and shipment history data to CSV, Excel, and PDF."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Literal

ExportFormat = Literal["csv", "excel", "pdf"]

EXPORT_COLUMNS = [
    "occurred_at",
    "action",
    "event_type",
    "actor_name",
    "actor_role",
    "old_values",
    "new_values",
]


def _serialize_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _normalize_rows(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for row in rows:
        normalized.append(
            {
                "occurred_at": _serialize_value(
                    row.get("occurred_at") or row.get("created_at")
                ),
                "action": _serialize_value(row.get("action")),
                "event_type": _serialize_value(
                    row.get("event_type") or row.get("entity_type")
                ),
                "actor_name": _serialize_value(row.get("actor_name")),
                "actor_role": _serialize_value(row.get("actor_role")),
                "old_values": _serialize_value(row.get("old_values")),
                "new_values": _serialize_value(row.get("new_values")),
            }
        )
    return normalized


def export_rows_to_csv(rows: list[dict[str, Any]], *, title: str = "export") -> bytes:
    normalized = _normalize_rows(rows)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    writer.writerows(normalized)
    return buffer.getvalue().encode("utf-8-sig")


def export_rows_to_excel(rows: list[dict[str, Any]], *, title: str = "export") -> bytes:
    from openpyxl import Workbook

    normalized = _normalize_rows(rows)
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31] or "Export"
    ws.append(EXPORT_COLUMNS)
    for row in normalized:
        ws.append([row[col] for col in EXPORT_COLUMNS])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_rows_to_pdf(rows: list[dict[str, Any]], *, title: str = "Export") -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    normalized = _normalize_rows(rows)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
    styles = getSampleStyleSheet()
    elements = [Paragraph(title, styles["Title"]), Spacer(1, 12)]

    table_data = [EXPORT_COLUMNS]
    for row in normalized:
        table_data.append([row[col][:120] for col in EXPORT_COLUMNS])

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buffer.getvalue()


def export_rows(
    rows: list[dict[str, Any]],
    fmt: ExportFormat,
    *,
    title: str = "export",
) -> tuple[bytes, str, str]:
    """Return (content_bytes, media_type, file_extension)."""
    if fmt == "csv":
        return export_rows_to_csv(rows, title=title), "text/csv", "csv"
    if fmt == "excel":
        return (
            export_rows_to_excel(rows, title=title),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xlsx",
        )
    if fmt == "pdf":
        return export_rows_to_pdf(rows, title=title), "application/pdf", "pdf"
    raise ValueError(f"Unsupported export format: {fmt}")
