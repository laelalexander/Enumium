"""Hosted Fab: customers own a printer, the shop racks and runs it, the owner picks its jobs.

Ported from the standalone Hosted Fab page (pyslate.com/HostedFab) into the app, so a sign-up
is tied to a Pyslate account and the shop moves it through onboarding from the console.

Public:   /hosted-fab                 the page: how it works, rates, terms, open slots
          /hosted-fab/apply           six-step sign-up (needs a Pyslate account)
          /hosted-fab/demo            the original operator and shop-floor demo, sample data
Owner:    /account/hosting            onboarding timeline for each application
Shop:     /admin/hosting              applicants, rack board, hosting rates

No money moves here. Printer invoices, hosting fees and payouts are agreed in the hosting
agreement and handled by the shop outside this flow until the payout side is built.
"""

from __future__ import annotations

import re
import secrets
import threading
from datetime import date, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Customer, HostingApplication, HostingEvent, Setting

HERE = Path(__file__).parent
SETTINGS_KEY = "hosting"
LOCK = threading.Lock()  # one sign-up at a time, so two people can't take the same slot

DEFAULTS = {
    "cut_pct": 20.0,        # marketplace cut, % of each paid job
    "rack_per_day": 1.25,   # $ per printer per day racked
    "kwh": 0.14,            # $ per kWh at the printer's plug
    "refill_per_kg": 1.50,  # $ per spool loaded
    "maint_per_hour": 0.05,  # $ per print hour
    "filament_per_kg": 22.0,  # $ per kg, at cost
    "reserve_pct": 30.0,    # % of earnings held until the term ends
    "notice_days": 14,
    "slot_count": 25,       # founding round
    "slots_per_rack": 5,
    "blocked": [],          # slot ids the shop keeps for itself
    "open": True,           # accepting sign-ups
}

MODELS = ["Bambu Lab P1S", "Bambu Lab X1 Carbon", "Bambu Lab P1P", "Bambu Lab A1", "Bambu Lab A1 mini",
          "Other Bambu Lab model"]
CONDITIONS = ["Like new", "Used, working well", "Used, needs a look"]
WINDOWS = ["Morning, 9 to 12", "Afternoon, 1 to 5"]
TERM_CHOICES = (12, 6)
WSTEPS = ["About you", "Your printer", "Rack slot", "Hosting plan", "Delivery", "Review and sign"]
INSPECT = ["Arrived without damage", "Serial number matches the agreement", "Firmware updated",
           "Nozzle, plate and belts checked"]
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Seven onboarding stages. "who" is whose turn it is to move the application on.
STAGES = [
    {"t": "Application sent", "short": "You pick a slot, choose a plan and sign."},
    {"t": "Agreement countersigned", "short": "Pyslate confirms your slot and signs."},
    {"t": "Printer on its way", "short": "You ship it, drop it off, or we order it for you."},
    {"t": "Received and inspected", "short": "We check it, match the serial and update firmware."},
    {"t": "Racked and metered", "short": "It goes in your slot on its own metered plug."},
    {"t": "Node paired", "short": "You pair the node with your Pyslate account."},
    {"t": "Live on the job board", "short": "Turn your node on and start taking jobs."},
]
LIVE = len(STAGES) - 1


class HostingError(ValueError):
    pass


# ---- settings and slots --------------------------------------------------------


def get_settings(db: Session) -> dict:
    row = db.get(Setting, SETTINGS_KEY)
    return {**DEFAULTS, **(row.value if row else {})}


def save_settings(db: Session, data: dict) -> None:
    row = db.get(Setting, SETTINGS_KEY)
    if row:
        row.value = data
    else:
        db.add(Setting(key=SETTINGS_KEY, value=data))
    db.commit()


def all_slots(cfg: dict) -> list[dict]:
    per = max(1, int(cfg["slots_per_rack"]))
    return [{"id": f"N-{i + 1:02d}", "rack": f"Rack {chr(65 + i // per)}"} for i in range(int(cfg["slot_count"]))]


def slot_holders(db: Session) -> dict[str, HostingApplication]:
    held = {}
    for a in db.scalars(select(HostingApplication).where(HostingApplication.status == "active")).all():
        for s in a.slots or []:
            held[s] = a
    return held


def slot_board(db: Session, cfg: dict) -> list[dict]:
    held, blocked = slot_holders(db), set(cfg.get("blocked") or [])
    out = []
    for s in all_slots(cfg):
        a = held.get(s["id"])
        if a is not None:
            state = "racked" if a.stage >= 4 else "reserved"
        else:
            state = "shop" if s["id"] in blocked else "open"
        out.append({**s, "state": state, "app": a})
    return out


def open_slots(db: Session, cfg: dict) -> list[dict]:
    return [s for s in slot_board(db, cfg) if s["state"] == "open"]


def dropoff_days(start: date | None = None, n: int = 8) -> list[str]:
    d, out = start or date.today(), []
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            out.append(d.strftime("%a %b ") + str(d.day))
    return out


def terms_text(r: dict) -> list[str]:
    return [
        "I own the printer, or will once Pyslate's invoice for it is paid. Pyslate never holds title.",
        f"Pyslate bills the {r['cut_pct']:g}% marketplace cut, hosting fees and filament at the rates shown, and pays me "
        "for jobs my printer completes and I sign off.",
        f"{r['reserve_pct']:g}% of what I earn stays in reserve until the term ends. I can cash out the rest once a month.",
        "Pyslate makes no promise of income. Idle time earns nothing, and rack space is billed either way.",
        f"Either side can end hosting with {int(r['notice_days'])} days' notice, and I get my printer back.",
    ]


def rate_rows(r: dict) -> list[tuple[str, str, str]]:
    return [
        ("Marketplace cut", f"{r['cut_pct']:g}%", "Of each paid job's price"),
        ("Rack space", f"${r['rack_per_day']:,.2f} per day", "Every day the printer is racked, busy or idle"),
        ("Power", f"${r['kwh']:,.2f} per kWh", "Metered at your printer's own plug"),
        ("Refill service", f"${r['refill_per_kg']:,.2f} per kg", "Each spool the floor tech loads"),
        ("Maintenance", f"${r['maint_per_hour']:,.2f} per print hour", "Nozzles, plates, belts and cleaning"),
        ("Filament", f"${r['filament_per_kg']:,.2f} per kg", "Bought by the shop, billed to you at cost"),
    ]


def rack_fee_month(r: dict, count: int) -> float:
    return r["rack_per_day"] * 30.4 * count


# ---- stage logic ---------------------------------------------------------------


def whose_turn(a: HostingApplication) -> str | None:
    """'shop', 'owner' or None once live or closed."""
    if a.status != "active" or a.stage >= LIVE:
        return None
    if a.stage == 1:
        return "shop" if a.have == "buy" else "owner"
    return "owner" if a.stage == 4 else "shop"


def action_label(a: HostingApplication) -> str:
    return {
        0: "Approve and countersign",
        1: "Printer ordered for delivery to the shop" if a.have == "buy"
        else ("I dropped it off" if a.delivery == "dropoff" else "I shipped it"),
        2: "Receive and pass intake inspection",
        3: "Rack and meter",
        4: "Pair my node",
        5: "Test print passed, go live",
    }.get(a.stage, "")


def stage_now(a: HostingApplication) -> str:
    if a.stage == 0:
        return ("Pyslate reviews your application, confirms your rack slot and countersigns the hosting agreement, "
                "usually within 2 business days.")
    if a.stage == 1:
        if a.have == "buy":
            return ("Pyslate emails you an invoice for the printer. Once it is paid, we order it for delivery straight to "
                    "the shop. You own it from the day you pay.")
        if a.delivery == "dropoff":
            return (f"Bring the printer to the shop on {a.dropoff_day}, {a.dropoff_window.lower()}. The address comes with "
                    "your countersigned agreement. Mark it dropped off when you hand it over.")
        return ("Pack the printer in its original box if you have it, ship it insured to the address in your agreement, "
                "then mark it shipped here with the tracking number.")
    if a.stage == 2:
        return ("When it arrives we check it for damage, match the serial number to your agreement, update its firmware "
                "and check the nozzle and plate.")
    if a.stage == 3:
        return "We put it in your rack slot, plug it into a metered outlet and attach its node appliance."
    if a.stage == 4:
        return ("Your node appliance is ready to pair with your Pyslate account. Check that the code below matches the "
                "one shown on the appliance in its camera view, then pair it.")
    if a.stage == 5:
        return "We run a test print while you watch on the camera. When it passes, your node goes live on the job board."
    return "You are live. Your node dashboard opens here once the appliance reports in."


def log(db: Session, a: HostingApplication, title: str, by: str, stage: int | None = None, note: str = "") -> None:
    db.add(HostingEvent(application_id=a.id, stage=stage, title=title, by=by, note=note))


def advance(db: Session, a: HostingApplication, side: str, tracking: str = "", pair_code: str = "",
            inspected: list[str] | None = None) -> None:
    """Move an application one stage on. side is 'owner' or 'shop' and must match whose turn it is."""
    turn = whose_turn(a)
    if turn is None:
        raise HostingError("This application can't move on from here.")
    if turn != side:
        raise HostingError("It's not your turn on this application yet.")
    if a.stage == 1:
        if a.have == "buy":
            a.tracking = "Ordered from the seller, delivery to the shop"
        elif a.delivery == "dropoff":
            a.tracking = "Handed over at the shop front desk"
        else:
            t = tracking.strip()[:255]
            if len(t) < 6:
                raise HostingError("Enter the tracking number for the shipment.")
            a.tracking = t
    if a.stage == 2 and set(inspected or []) != set(INSPECT):
        raise HostingError("Tick every intake check before passing inspection.")
    if a.stage == 3 and not a.pair_code:
        a.pair_code = "HF-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4))
    if a.stage == 4 and pair_code.strip().upper() != a.pair_code:
        raise HostingError("That code doesn't match. Type the code shown on your appliance.")
    a.stage += 1
    log(db, a, STAGES[a.stage]["t"], "applicant" if side == "owner" else "Pyslate", a.stage)
    db.commit()


# ---- sign-up --------------------------------------------------------------------


def create_application(db: Session, customer: Customer, f: dict, ip: str = "") -> HostingApplication:
    cfg = get_settings(db)
    if not cfg["open"]:
        raise HostingError("Sign-ups are closed right now. Email the shop to join the waitlist.")
    s = lambda k, n: str(f.get(k) or "").strip()[:n]
    name, email = s("name", 255), s("email", 255).lower()
    if len(name) < 2:
        raise HostingError("Enter your full name.")
    if not EMAIL.match(email):
        raise HostingError("Enter an email address we can reply to.")
    have = s("have", 8)
    if have not in ("own", "buy"):
        raise HostingError("Choose whether you own a printer or want to buy one.")
    model = s("model", 64)
    if model not in MODELS:
        raise HostingError("Choose a printer model from the list.")
    try:
        count = int(f.get("count") or 1)
    except (TypeError, ValueError):
        count = 0
    picked = [x for x in dict.fromkeys(f.get("slots") or []) if isinstance(x, str)]
    try:
        term = int(f.get("term") or 0)
    except (TypeError, ValueError):
        term = 0
    if term not in TERM_CHOICES:
        raise HostingError("Choose a 12-month or 6-month term.")
    delivery = s("delivery", 16)
    if delivery not in (("direct",) if have == "buy" else ("ship", "dropoff")):
        raise HostingError("Choose how the printer gets to the shop.")
    day, window = "", ""
    if delivery == "dropoff":
        day, window = s("dropoff_day", 32), s("dropoff_window", 32)
        if day not in dropoff_days() or window not in WINDOWS:
            raise HostingError("Choose a drop-off day and time.")
    terms = terms_text(cfg)
    agreed = f.get("agree") or []
    if len([x for x in agreed if str(x).isdigit() and int(x) < len(terms)]) != len(terms) or len(set(agreed)) != len(terms):
        raise HostingError("Tick each term to agree to it.")
    sig = s("signature", 255)
    if sig.lower() != name.lower():
        raise HostingError("Type your full name exactly as entered in step 1 to sign.")
    with LOCK:
        free = {x["id"] for x in open_slots(db, cfg)}
        if not free:
            raise HostingError("All founding slots are taken. Email the shop to join the waitlist.")
        if count < 1 or count > len(free):
            raise HostingError(f"Choose between 1 and {len(free)} printers. {len(free)} slots are open.")
        if len(picked) != count:
            raise HostingError(f"Pick {count} slot{'s' if count > 1 else ''}. You have picked {len(picked)}.")
        gone = [x for x in picked if x not in free]
        if gone:
            raise HostingError(f"Slot {', '.join(gone)} was just taken. Pick another.")
        number = (db.scalar(select(func.max(HostingApplication.number))) or 100) + 1
        a = HostingApplication(
            number=number, customer_id=customer.id, name=name, email=email, phone=s("phone", 64), heard=s("heard", 255),
            have=have, model=model, count=count, serial=s("serial", 64) if have == "own" else "",
            condition=s("condition", 64) if have == "own" and s("condition", 64) in CONDITIONS else "",
            ams=bool(f.get("ams")) and have == "own", slots=sorted(picked), term_months=term, delivery=delivery,
            dropoff_day=day, dropoff_window=window, signature=sig, terms=terms,
            rates={k: cfg[k] for k in ("cut_pct", "rack_per_day", "kwh", "refill_per_kg", "maint_per_hour",
                                       "filament_per_kg", "reserve_pct", "notice_days")},
            ip=ip[:64])
        db.add(a)
        db.flush()
        log(db, a, STAGES[0]["t"], "applicant", 0)
        db.commit()
    return a


def label(a: HostingApplication) -> str:
    return f"A-{a.number}"


def have_text(a) -> str:
    return "Buying through Pyslate" if a.have == "buy" else "Own, hosting it"


def delivery_text(a) -> str:
    if a.delivery == "direct":
        return "Delivered from the seller to the shop"
    if a.delivery == "dropoff":
        return f"Drop-off {a.dropoff_day}, {a.dropoff_window.lower()}"
    return "You ship it insured"


# ---- routes ----------------------------------------------------------------------


def register(app: FastAPI, render, get_db, cfg, require_admin) -> None:
    helpers = dict(stages=STAGES, live=LIVE, whose_turn=whose_turn, action_label=action_label, stage_now=stage_now,
                   label=label, have_text=have_text, delivery_text=delivery_text, inspect=INSPECT)

    def customer_or_login(request: Request, db: Session) -> Customer:
        c = app.state.current_customer(request, db)
        if c is None:
            raise HTTPException(303, headers={"Location": "/account/login?next=" + request.url.path})
        return c

    def _counts(db: Session, r: dict) -> dict:
        board = slot_board(db, r)
        return {"open": sum(1 for s in board if s["state"] == "open"),
                "hosted": sum(1 for s in board if s["state"] == "racked"),
                "applying": db.scalar(select(func.count()).select_from(HostingApplication).where(
                    HostingApplication.status == "active", HostingApplication.stage < 4)) or 0,
                "total": len(board)}

    # ---- public ----

    @app.get("/HostedFab")
    @app.get("/hostedfab")
    def old_url():
        return RedirectResponse("/hosted-fab", status_code=301)

    @app.get("/hosted-fab", response_class=HTMLResponse)
    def page(request: Request, db: Session = Depends(get_db)):
        r = get_settings(db)
        return render(request, "hosting/page.html", r=r, rates=rate_rows(r), counts=_counts(db, r), **helpers)

    @app.get("/hosted-fab/demo", response_class=HTMLResponse)
    def demo():
        return HTMLResponse((HERE / "templates" / "hosting" / "demo.html").read_text(encoding="utf-8"))

    @app.get("/hosted-fab/apply", response_class=HTMLResponse)
    def apply_page(request: Request, db: Session = Depends(get_db)):
        c = customer_or_login(request, db)
        r = get_settings(db)
        form = {"name": c.name, "email": c.email, "phone": c.phone, "have": "own", "model": MODELS[0], "count": 1,
                "term": 12, "delivery": "ship", "slots": [], "agree": []}
        return _apply(request, db, r, form)

    def _apply(request, db, r, form, errors=None, status=200):
        return render(request, "hosting/apply.html", status, errors=errors, r=r, form=form, board=slot_board(db, r),
                      free=len(open_slots(db, r)), models=MODELS, conditions=CONDITIONS, windows=WINDOWS,
                      days=dropoff_days(), terms=terms_text(r), rates=rate_rows(r), wsteps=WSTEPS,
                      rack_month=rack_fee_month(r, 1))

    @app.post("/hosted-fab/apply", response_class=HTMLResponse)
    async def apply(request: Request, db: Session = Depends(get_db)):
        c = customer_or_login(request, db)
        data = await request.form()
        form = {k: data.get(k) for k in ("name", "email", "phone", "heard", "have", "model", "count", "serial",
                                          "condition", "ams", "term", "delivery", "dropoff_day", "dropoff_window",
                                          "signature")}
        form["slots"], form["agree"] = data.getlist("slots"), data.getlist("agree")
        if data.get("website"):  # honeypot
            return RedirectResponse("/hosted-fab", status_code=303)
        try:
            a = create_application(db, c, form, request.client.host if request.client else "")
        except HostingError as exc:
            r = get_settings(db)
            return _apply(request, db, r, form, [str(exc)], 400)
        return RedirectResponse(f"/account/hosting/{a.number}?sent=1", status_code=303)

    # ---- owner ----

    def own(db: Session, c: Customer, number: int) -> HostingApplication:
        a = db.scalar(select(HostingApplication).where(HostingApplication.number == number))
        if a is None or a.customer_id != c.id:
            raise HTTPException(404)
        return a

    @app.get("/account/hosting", response_class=HTMLResponse)
    def my_hosting(request: Request, db: Session = Depends(get_db)):
        c = customer_or_login(request, db)
        apps = db.scalars(select(HostingApplication).where(HostingApplication.customer_id == c.id)
                          .order_by(HostingApplication.number.desc())).all()
        if len(apps) == 1:
            return RedirectResponse(f"/account/hosting/{apps[0].number}", status_code=303)
        return render(request, "hosting/mine.html", customer=c, apps=apps, **helpers)

    @app.get("/account/hosting/{number}", response_class=HTMLResponse)
    def my_application(request: Request, number: int, db: Session = Depends(get_db)):
        c = customer_or_login(request, db)
        a = own(db, c, number)
        slots = {s["id"]: s for s in all_slots(get_settings(db))}
        return render(request, "hosting/onboarding.html", customer=c, a=a, slots=slots, side="owner",
                      sent=request.query_params.get("sent"), **helpers)

    @app.post("/account/hosting/{number}/advance", response_class=HTMLResponse)
    def my_advance(request: Request, number: int, tracking: str = Form(""), pair_code: str = Form(""),
                   db: Session = Depends(get_db)):
        c = customer_or_login(request, db)
        a = own(db, c, number)
        try:
            advance(db, a, "owner", tracking=tracking, pair_code=pair_code)
        except HostingError as exc:
            slots = {s["id"]: s for s in all_slots(get_settings(db))}
            return render(request, "hosting/onboarding.html", 400, customer=c, a=a, slots=slots, side="owner",
                          errors=[str(exc)], **helpers)
        return RedirectResponse(f"/account/hosting/{a.number}", status_code=303)

    @app.post("/account/hosting/{number}/withdraw")
    def my_withdraw(request: Request, number: int, db: Session = Depends(get_db)):
        c = customer_or_login(request, db)
        a = own(db, c, number)
        if a.status == "active" and a.stage <= 1:
            a.status = "withdrawn"
            log(db, a, "Application withdrawn, slots released", "applicant")
            db.commit()
        return RedirectResponse(f"/account/hosting/{a.number}", status_code=303)

    # ---- shop ----

    def app_or_404(db: Session, number: int) -> HostingApplication:
        a = db.scalar(select(HostingApplication).where(HostingApplication.number == number))
        if a is None:
            raise HTTPException(404)
        return a

    @app.get("/admin/hosting", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
    def shop_hosting(request: Request, show: str = "active", db: Session = Depends(get_db)):
        r = get_settings(db)
        q = select(HostingApplication).order_by(HostingApplication.number.desc())
        if show != "all":
            q = q.where(HostingApplication.status == "active")
        apps = db.scalars(q).all()
        return render(request, "admin/hosting.html", apps=apps, board=slot_board(db, r), r=r, show=show,
                      counts=_counts(db, r), saved=request.query_params.get("saved"), **helpers)

    @app.get("/admin/hosting/{number}", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
    def shop_application(request: Request, number: int, db: Session = Depends(get_db)):
        a = app_or_404(db, number)
        slots = {s["id"]: s for s in all_slots(get_settings(db))}
        return render(request, "admin/hosting_app.html", a=a, slots=slots, side="shop", **helpers)

    @app.post("/admin/hosting/{number}/advance", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
    async def shop_advance(request: Request, number: int, db: Session = Depends(get_db)):
        a = app_or_404(db, number)
        data = await request.form()
        try:
            advance(db, a, "shop", inspected=data.getlist("inspect"))
        except HostingError as exc:
            slots = {s["id"]: s for s in all_slots(get_settings(db))}
            return render(request, "admin/hosting_app.html", 400, a=a, slots=slots, side="shop", error=str(exc),
                          **helpers)
        return RedirectResponse(f"/admin/hosting/{a.number}", status_code=303)

    @app.post("/admin/hosting/{number}/decline", dependencies=[Depends(require_admin)])
    def shop_decline(number: int, reason: str = Form(""), db: Session = Depends(get_db)):
        a = app_or_404(db, number)
        if a.status == "active" and a.stage < LIVE:
            a.status = "declined"
            log(db, a, "Declined by Pyslate, slots released", "Pyslate", note=reason.strip()[:1000])
            db.commit()
        return RedirectResponse(f"/admin/hosting/{a.number}", status_code=303)

    @app.post("/admin/hosting/{number}/notes", dependencies=[Depends(require_admin)])
    def shop_notes(number: int, notes: str = Form(""), db: Session = Depends(get_db)):
        a = app_or_404(db, number)
        a.shop_notes = notes.strip()[:5000]
        db.commit()
        return RedirectResponse(f"/admin/hosting/{a.number}", status_code=303)

    @app.post("/admin/hosting/settings", dependencies=[Depends(require_admin)])
    async def shop_settings(request: Request, db: Session = Depends(get_db)):
        data = await request.form()
        r = get_settings(db)
        new = dict(r)
        try:
            for k in ("cut_pct", "rack_per_day", "kwh", "refill_per_kg", "maint_per_hour", "filament_per_kg",
                      "reserve_pct"):
                v = float(data.get(k, r[k]))
                if v < 0 or (k.endswith("_pct") and v > 100):
                    raise ValueError
                new[k] = v
            for k, lo, hi in (("notice_days", 0, 365), ("slot_count", 1, 500), ("slots_per_rack", 1, 50)):
                v = int(data.get(k, r[k]))
                if not lo <= v <= hi:
                    raise ValueError
                new[k] = v
        except (TypeError, ValueError):
            return RedirectResponse("/admin/hosting?saved=bad", status_code=303)
        ids = {s["id"] for s in all_slots(new)}
        new["blocked"] = sorted(x.strip().upper() for x in str(data.get("blocked", "")).replace(";", ",").split(",")
                                if x.strip().upper() in ids)
        new["open"] = data.get("open") == "on"
        save_settings(db, new)
        return RedirectResponse("/admin/hosting?saved=1", status_code=303)
