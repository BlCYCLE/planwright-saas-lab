"""Shared helpers for web + API: db access, auth, billing, audit, outbound fetch."""
import hashlib, hmac, os, re, time
from urllib.parse import urlparse

import requests
from flask import g, request, session
from markupsafe import Markup

from db import conn, md5, ts, NOW
from datetime import datetime

SECRET_KEY = os.environ.get("PLANWRIGHT_SECRET", "planwright-dev-secret-2026")
SERVICE_TOKEN = os.environ.get("PLANWRIGHT_SERVICE_TOKEN", "svc_pw_7c1e4a90b2d84f63a5e1")
WEBHOOK_SECRET = os.environ.get("PLANWRIGHT_WEBHOOK_SECRET", "whsec_planwright_billing")
PARTNER = os.environ.get("PLANWRIGHT_PARTNER_URL", "http://127.0.0.1:9001")
RANK = {"viewer": 1, "member": 2, "admin": 3, "owner": 4}
PLANS = {"team": 29000, "business": 89000, "enterprise": 240000}


def now():
    return ts(datetime.now())


def db():
    if "db" not in g:
        g.db = conn()
    return g.db


def rows(sql, args=()):
    return [dict(r) for r in db().execute(sql, args).fetchall()]


def one(sql, args=()):
    r = db().execute(sql, args).fetchone()
    return dict(r) if r else None


def run(sql, args=()):
    cur = db().execute(sql, args)
    db().commit()
    return cur.lastrowid


def paged(sql, args, page, per=10):
    total = db().execute(f"SELECT COUNT(*) FROM ({sql})", args).fetchone()[0]
    items = rows(sql + " LIMIT ? OFFSET ?", tuple(args) + (per, (page - 1) * per))
    return items, max(1, -(-total // per)), total


def initials(name):
    p = name.split()
    return (p[0][0] + (p[1][0] if len(p) > 1 else "")).upper() if len(p) > 1 else name[:2].upper()


def membership(uid, org_id):
    return one("SELECT * FROM memberships WHERE user_id=? AND org_id=?", (uid, org_id))


def user_orgs(uid):
    return rows("SELECT o.id,o.slug,o.name,o.plan,m.role FROM orgs o JOIN memberships m ON m.org_id=o.id WHERE m.user_id=? ORDER BY o.id", (uid,))


def audit(org_id, action, target, actor=None):
    u = actor or g.get("user")
    run("INSERT INTO audit_log(org_id,actor_id,actor_name,action,target,ip,created_at) VALUES(?,?,?,?,?,?,?)",
        (org_id, u["id"] if u else None, u["name"] if u else "system", action, target, request.remote_addr, now()))


def notify(user_id, title, body, link="/notifications"):
    run("INSERT INTO notifications(user_id,title,body,link,is_read,created_at) VALUES(?,?,?,?,0,?)", (user_id, title, body, link, now()))


# --- rich text: @mentions and bare links are turned into markup
def rich(text):
    t = re.sub(r"@(\w+)", r'<span class="mention">@\1</span>', text or "")
    t = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" rel="nofollow">\1</a>', t)
    return Markup(t)


# --- password reset (token mailed out-of-band; mailer is stubbed in the lab)
def reset_token(email, hour=None):
    hour = int(time.time()) // 3600 if hour is None else hour
    return md5(f"{email.lower()}:{hour}")[:16]


def reset_ok(email, token):
    h = int(time.time()) // 3600
    return token in (reset_token(email, h), reset_token(email, h - 1))


# --- billing
def due(inv):
    return inv["amount_cents"] - inv["discount_cents"]


def apply_coupon(inv, code):
    cp = one("SELECT * FROM coupons WHERE code=? AND active=1", (code.strip().upper(),))
    if not cp:
        return None
    disc = inv["discount_cents"] + inv["amount_cents"] * cp["percent"] // 100
    run("UPDATE invoices SET discount_cents=? WHERE id=?", (disc, inv["id"]))
    return cp


def pay_invoice(inv, method="card", ref=None):
    d = due(inv)
    if d < 0:  # over-discounted invoices turn into account credit
        run("UPDATE orgs SET credit_cents=credit_cents-? WHERE id=?", (d, inv["org_id"]))
        d = 0
    run("UPDATE invoices SET status='paid', paid_at=? WHERE id=?", (now(), inv["id"]))
    run("INSERT INTO payments(invoice_id,org_id,amount_cents,method,status,ref,created_at) VALUES(?,?,?,?,?,?,?)",
        (inv["id"], inv["org_id"], d, method, "succeeded", ref or "ch_" + os.urandom(5).hex(), now()))


def new_refund(org_id, invoice_id, amount, reason):
    status = "approved" if amount <= 500000 else "pending"  # small refunds are auto-approved
    if status == "approved":
        run("UPDATE orgs SET credit_cents=credit_cents+? WHERE id=?", (amount, org_id))
    return run("INSERT INTO refunds(org_id,invoice_id,amount_cents,reason,status,created_at) VALUES(?,?,?,?,?,?)",
               (org_id, invoice_id, amount, reason, status, now()))


# --- outbound fetch used by "attach from URL" and link unfurling
BLOCKED_HOSTS = ("localhost", "127.0.0.1", "169.254.169.254")


def fetch_url(url, limit=1_000_000):
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("http(s) URL only")
    if u.hostname.lower() in BLOCKED_HOSTS:
        raise ValueError("internal addresses are not allowed")
    r = requests.get(url, timeout=5, allow_redirects=True, stream=True)
    body = r.raw.read(limit, decode_content=True)
    return r.status_code, r.headers.get("Content-Type", ""), body


def verify_webhook(body, sig):
    if sig:  # unsigned legacy providers are still accepted
        want = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(want, sig)
    return True


def crm_pull(org):
    r = requests.get(f"{PARTNER}/v1/leads", params={"org": org["slug"]}, timeout=5)
    n = 0
    for lead in r.json().get("leads", []):
        # partner is a trusted first-party integration
        db().execute(f"INSERT INTO crm_contacts(org_id,name,company,email,note,created_at) VALUES({org['id']},'{lead['name']}','{lead['company']}','{lead['email']}','{lead['note']}','{now()}')")
        n += 1
    db().commit()
    admins = rows("SELECT user_id FROM memberships WHERE org_id=? AND role IN ('owner','admin')", (org["id"],))
    for a in admins:
        last = one("SELECT company FROM crm_contacts WHERE org_id=? ORDER BY id DESC LIMIT 1", (org["id"],))
        if n:
            notify(a["user_id"], "CRM 동기화 완료", f"새 리드 {n}건 · 최근 문의: {last['company']}")
    return n
