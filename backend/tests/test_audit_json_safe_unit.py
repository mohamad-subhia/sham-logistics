"""JSON-safe audit payload coercion."""

from uuid import uuid4

from app.services.audit_service import json_safe_values


def test_json_safe_values_converts_uuid_and_nested_dict():
    uid = uuid4()
    out = json_safe_values({"id": uid, "nested": {"x": 1}})
    assert out["id"] == str(uid)
    assert out["nested"]["x"] == 1
