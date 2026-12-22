"""Unit tests independent of database (hashing, access rules)."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.core.config import settings
from app.core.security import hash_refresh_token
from app.api.shipment_access import user_can_view_shipment
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User, UserRole


def test_hash_refresh_token_stable():
    t = "test.jwt.token"
    a = hash_refresh_token(t)
    b = hash_refresh_token(t)
    assert a == b
    assert len(a) == 64
    assert a != t


def test_hash_refresh_token_sensitive_to_secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "aaaa")
    h1 = hash_refresh_token("x")
    monkeypatch.setattr(settings, "SECRET_KEY", "bbbb")
    h2 = hash_refresh_token("x")
    assert h1 != h2


def test_user_can_view_shipment_driver():
    tid = uuid4()
    uid = uuid4()
    u = User(
        email="d@x.com",
        hashed_password="x",
        full_name="D",
        role=UserRole.DRIVER,
        tenant_id=tid,
    )
    u.id = uid
    s = Shipment(
        tenant_id=tid,
        tracking_number="T-1",
        status=ShipmentStatus.CREATED,
        origin={"lat": 0, "lng": 0, "address": "a"},
        destination={"lat": 1, "lng": 1, "address": "b"},
        estimated_delivery=datetime.now(timezone.utc),
        weight_kg=1.0,
        description="x",
        package_type="box",
        base_price=0.0,
        total_price=0.0,
        driver_id=uid,
        customer_id=uuid4(),
    )
    assert user_can_view_shipment(u, s) is True
    s.driver_id = uuid4()
    assert user_can_view_shipment(u, s) is False


def test_user_can_view_shipment_wrong_tenant():
    u = User(
        email="a@x.com",
        hashed_password="x",
        full_name="A",
        role=UserRole.ADMIN,
        tenant_id=uuid4(),
    )
    u.id = uuid4()
    s = Shipment(
        tenant_id=uuid4(),
        tracking_number="T-2",
        status=ShipmentStatus.CREATED,
        origin={"lat": 0, "lng": 0, "address": "a"},
        destination={"lat": 1, "lng": 1, "address": "b"},
        estimated_delivery=datetime.now(timezone.utc),
        weight_kg=1.0,
        description="x",
        package_type="box",
        base_price=0.0,
        total_price=0.0,
        customer_id=uuid4(),
    )
    assert user_can_view_shipment(u, s) is False
