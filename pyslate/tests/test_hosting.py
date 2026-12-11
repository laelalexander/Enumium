"""Hosted Fab: sign-up, slots, onboarding stages and the shop console."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from pyslate import hosting
from pyslate.app import create_app
from pyslate.config import Settings
from pyslate.models import HostingApplication


@pytest.fixture
def app(tmp_path):
    cfg = Settings(data_dir=tmp_path / "data", admin_token="shop-secret", secret_key="k" * 32)
    cfg.stripe_secret_key = None
    return create_app(cfg)


def owner(app, email="ana@example.com"):
    c = TestClient(app)
    r = c.post("/account/signup", data={"email": email, "password": "long-enough-pw", "name": "Ana Owner"},
               follow_redirects=False)
    assert r.status_code == 303
    return c


def shop(app):
    c = TestClient(app)
    c.post("/admin/login", data={"token": "shop-secret"})
    return c


def form(**over):
    d = {"name": "Ana Owner", "email": "ana@example.com", "have": "own", "model": "Bambu Lab P1S", "count": "1",
         "slots": ["N-03"], "term": "12", "delivery": "ship", "agree": ["0", "1", "2", "3", "4"],
         "signature": "ana owner"}
    d.update(over)
    return d


def test_page_and_old_url(app):
    c = TestClient(app)
    r = c.get("/hosted-fab")
    assert r.status_code == 200 and "Own the printer" in r.text and "25" in r.text
    r = c.get("/HostedFab", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/hosted-fab"
    assert "sample data" in c.get("/hosted-fab/demo").text


def test_apply_needs_account(app):
    r = TestClient(app).get("/hosted-fab/apply", follow_redirects=False)
    assert r.status_code == 303 and "/account/login" in r.headers["location"]


def test_full_journey(app):
    c, s = owner(app), shop(app)
    assert "Step 1 of 6" in c.get("/hosted-fab/apply").text
    r = c.post("/hosted-fab/apply", data=form(), follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/account/hosting/101?sent=1"
    page = c.get("/account/hosting/101?sent=1").text
    assert "A-101 is in" in page and "With Pyslate" in page

    # the slot is now taken for everyone else
    other = owner(app, "bo@example.com")
    r = other.post("/hosted-fab/apply", data=form(name="Bo", email="bo@example.com", signature="Bo"))
    assert r.status_code == 400 and "just taken" in r.text

    # owner can't skip the shop's turn
    assert c.post("/account/hosting/101/advance").status_code == 400
    assert s.post("/admin/hosting/101/advance", follow_redirects=False).status_code == 303  # countersign
    # owner ships it: tracking needed
    assert "tracking number" in c.post("/account/hosting/101/advance").text
    assert c.post("/account/hosting/101/advance", data={"tracking": "1Z999AA10123456784"},
                  follow_redirects=False).status_code == 303
    # inspection needs every box
    assert s.post("/admin/hosting/101/advance", data={"inspect": hosting.INSPECT[:2]}).status_code == 400
    s.post("/admin/hosting/101/advance", data={"inspect": hosting.INSPECT})
    s.post("/admin/hosting/101/advance")  # rack and meter
    with app.state.session_factory() as db:
        a = db.scalar(select(HostingApplication).where(HostingApplication.number == 101))
        assert a.stage == 4 and a.pair_code.startswith("HF-")
        code = a.pair_code
    assert c.post("/account/hosting/101/advance", data={"pair_code": "HF-NOPE"}).status_code == 400
    c.post("/account/hosting/101/advance", data={"pair_code": code.lower()})
    s.post("/admin/hosting/101/advance")  # test print, go live
    assert "Live" in c.get("/account/hosting/101").text
    board = s.get("/admin/hosting").text
    assert "Racked, Ana Owner" in board
    # someone else can't see it
    assert other.get("/account/hosting/101").status_code == 404


def test_validation(app):
    c = owner(app)
    assert "Tick each term" in c.post("/hosted-fab/apply", data=form(agree=["0", "1"])).text
    assert "exactly as entered" in c.post("/hosted-fab/apply", data=form(signature="Someone")).text
    assert "Pick 2 slots" in c.post("/hosted-fab/apply", data=form(count="2")).text
    assert "how the printer gets" in c.post("/hosted-fab/apply", data=form(have="buy", delivery="ship")).text
    r = c.post("/hosted-fab/apply", data=form(have="buy", delivery="direct", serial="X"), follow_redirects=False)
    assert r.status_code == 303


def test_withdraw_and_decline_release_slots(app):
    c, s = owner(app), shop(app)
    c.post("/hosted-fab/apply", data=form())
    c.post("/account/hosting/101/withdraw")
    c.post("/hosted-fab/apply", data=form())  # N-03 is free again
    s.post("/admin/hosting/102/decline", data={"reason": "test"})
    with app.state.session_factory() as db:
        assert [a.status for a in db.scalars(select(HostingApplication).order_by(HostingApplication.number))] == \
            ["withdrawn", "declined"]
        assert len(hosting.open_slots(db, hosting.get_settings(db))) == 25


def test_settings_and_closed(app):
    c, s = owner(app), shop(app)
    s.post("/admin/hosting/settings", data={"cut_pct": "15", "rack_per_day": "1", "kwh": "0.2", "refill_per_kg": "1",
                                            "maint_per_hour": "0", "filament_per_kg": "20", "reserve_pct": "25",
                                            "notice_days": "30", "slot_count": "10", "slots_per_rack": "5",
                                            "blocked": "n-01, N-99"})
    page = TestClient(app).get("/hosted-fab").text
    assert "15%" in page and "30 days" in page
    with app.state.session_factory() as db:
        r = hosting.get_settings(db)
        assert r["blocked"] == ["N-01"] and not r["open"] and len(hosting.all_slots(r)) == 10
    assert "closed" in c.post("/hosted-fab/apply", data=form()).text
    assert s.get("/admin/hosting/101").status_code == 404
