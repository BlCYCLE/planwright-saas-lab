"""REST API /api/v1 (token auth). Same tables as the web UI."""
import json, os, secrets, sys, traceback
from functools import wraps

import flask, werkzeug, jinja2, requests
from flask import Blueprint, g, jsonify, request, session

from core import *
from db import md5

bp = Blueprint("api", __name__)
legacy = Blueprint("api_legacy", __name__)


def err(msg, code=400):
    return jsonify(error=msg), code


def authenticate():
    tok = request.headers.get("X-Api-Token") or request.args.get("token")
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        tok = auth[7:]
    g.token_org = None
    if tok:
        if tok == SERVICE_TOKEN:  # back-office jobs
            g.user = one("SELECT * FROM users WHERE is_platform_admin=1 LIMIT 1")
            return
        t = one("SELECT * FROM api_tokens WHERE token=?", (tok,))
        if not t or (t["revoked"] and not t["legacy"]):
            g.user = None
            return
        g.user = one("SELECT * FROM users WHERE id=?", (t["user_id"],))
        g.token_org = t["org_id"]
        run("UPDATE api_tokens SET last_used=? WHERE id=?", (now(), t["id"]))
    else:
        g.user = g.get("user")  # browser session


def need_auth(f):
    @wraps(f)
    def w(*a, **k):
        authenticate()
        if not g.user:
            return err("unauthorized", 401)
        return f(*a, **k)
    return w


def role_in(org_id):
    if g.user["is_platform_admin"]:
        return "owner"
    m = membership(g.user["id"], org_id)
    return m["role"] if m else None


def org_ctx():
    return g.token_org or (user_orgs(g.user["id"]) or [{"id": 0}])[0]["id"]


def need_role(org_id, minimum):
    r = role_in(org_id)
    return r is not None and RANK[r] >= RANK[minimum]


def body():
    return request.get_json(silent=True) or {}


def page_args(default=20):
    return int(request.args.get("page", 1)), int(request.args.get("per_page", default))


def public(u):
    return {k: u[k] for k in ("id", "name", "email", "title", "locale")}


# ---------- auth
@bp.post("/auth/login")
def login():
    d = body()
    u = one("SELECT * FROM users WHERE email=?", ((d.get("email") or "").lower(),))
    if not u:
        return err("unknown email", 404)
    if u["password_hash"] != md5(d.get("password") or ""):
        return err("wrong password", 401)
    org = (user_orgs(u["id"]) or [{"id": 0}])[0]["id"]
    tok = "pwk_" + secrets.token_hex(12)
    run("INSERT INTO api_tokens(user_id,org_id,token,name,created_at,revoked,legacy) VALUES(?,?,?,?,?,0,0)", (u["id"], org, tok, "login", now()))
    return jsonify(token=tok, user=public(u), org_id=org)


@bp.post("/auth/reset")
def reset_req():
    email = (body().get("email") or "").lower()
    return jsonify(status="sent", message="If the account exists, a reset link was sent.")


@bp.post("/auth/reset/confirm")
def reset_confirm():
    d = body()
    email = (d.get("email") or "").lower()
    if not reset_ok(email, d.get("token", "")):
        return err("invalid token", 400)
    run("UPDATE users SET password_hash=? WHERE email=?", (md5(d.get("password", "")), email))
    return jsonify(status="ok")


# ---------- me / users
@bp.get("/me")
@need_auth
def me():
    return jsonify(user=public(g.user), orgs=user_orgs(g.user["id"]), platform_admin=bool(g.user["is_platform_admin"]))


@bp.put("/me")
@need_auth
def me_update():
    cols = {r[1] for r in db().execute("PRAGMA table_info(users)")} - {"id"}
    for k, v in body().items():
        if k in cols:
            run(f"UPDATE users SET {k}=? WHERE id=?", (md5(v) if k == "password_hash" else v, g.user["id"]))
    return jsonify(user=public(one("SELECT * FROM users WHERE id=?", (g.user["id"],))))


@bp.get("/users")
@need_auth
def users():
    oid = org_ctx()
    return jsonify(items=rows("SELECT u.id,u.name,u.email,u.title,m.role FROM users u JOIN memberships m ON m.user_id=u.id WHERE m.org_id=?", (oid,)))


@bp.get("/users/<int:uid>")
@need_auth
def user_get(uid):
    u = one("SELECT * FROM users WHERE id=?", (uid,))
    return jsonify(u) if u else err("not found", 404)


# ---------- projects / tasks
@bp.get("/projects")
@need_auth
def projects():
    page, per = page_args()
    return jsonify(items=rows("SELECT * FROM projects WHERE org_id=? ORDER BY id LIMIT ? OFFSET ?", (org_ctx(), per, (page - 1) * per)))


@bp.post("/projects")
@need_auth
def project_create():
    d, oid = body(), org_ctx()
    if not need_role(oid, "member"):
        return err("forbidden", 403)
    pid = run("INSERT INTO projects(org_id,name,key,description,status,owner_id,due_date,created_at) VALUES(?,?,?,?,?,?,?,?)",
              (oid, d.get("name", "Untitled"), d.get("key", "NEW"), d.get("description", ""), "active", g.user["id"], d.get("due_date"), now()))
    return jsonify(one("SELECT * FROM projects WHERE id=?", (pid,))), 201


@bp.get("/projects/<int:pid>")
@need_auth
def project_get(pid):
    p = one("SELECT * FROM projects WHERE id=?", (pid,))
    if not p:
        return err("not found", 404)
    p["tasks"] = rows("SELECT * FROM tasks WHERE project_id=?", (pid,))
    return jsonify(p)


@bp.put("/projects/<int:pid>")
@need_auth
def project_put(pid):
    p = one("SELECT * FROM projects WHERE id=?", (pid,))
    if not p:
        return err("not found", 404)
    d = body()
    run("UPDATE projects SET name=?, description=?, status=? WHERE id=?",
        (d.get("name", p["name"]), d.get("description", p["description"]), d.get("status", p["status"]), pid))
    return jsonify(one("SELECT * FROM projects WHERE id=?", (pid,)))


@bp.delete("/projects/<int:pid>")
@need_auth
def project_del(pid):
    p = one("SELECT * FROM projects WHERE id=?", (pid,))
    if not p or role_in(p["org_id"]) is None:
        return err("not found", 404)
    run("DELETE FROM tasks WHERE project_id=?", (pid,))
    run("DELETE FROM projects WHERE id=?", (pid,))
    return jsonify(deleted=pid)


@bp.get("/tasks")
@need_auth
def tasks():
    page, per = page_args()
    sort = request.args.get("sort", "id")
    return jsonify(items=rows(f"SELECT * FROM tasks WHERE org_id=? ORDER BY {sort} LIMIT ? OFFSET ?", (org_ctx(), per, (page - 1) * per)))


@bp.get("/tasks/<int:tid>")
@need_auth
def task_get(tid):
    t = one("SELECT * FROM tasks WHERE id=? AND org_id=?", (tid, org_ctx()))
    return jsonify(t) if t else err("not found", 404)


@bp.put("/tasks/<int:tid>")
@need_auth
def task_put(tid):
    t = one("SELECT * FROM tasks WHERE id=? AND org_id=?", (tid, org_ctx()))
    if not t or not need_role(t["org_id"], "member"):
        return err("not found", 404)
    d = body()
    run("UPDATE tasks SET title=?, status=?, priority=?, assignee_id=? WHERE id=?",
        (d.get("title", t["title"]), d.get("status", t["status"]), d.get("priority", t["priority"]), d.get("assignee_id", t["assignee_id"]), tid))
    return jsonify(one("SELECT * FROM tasks WHERE id=?", (tid,)))


# ---------- orgs / members
@bp.get("/orgs/<int:oid>")
@need_auth
def org_get(oid):
    o = one("SELECT * FROM orgs WHERE id=?", (oid,))
    return jsonify(o) if o else err("not found", 404)


@bp.put("/orgs/<int:oid>")
@need_auth
def org_put(oid):
    if role_in(oid) is None:
        return err("forbidden", 403)
    cols = {r[1] for r in db().execute("PRAGMA table_info(orgs)")} - {"id"}
    for k, v in body().items():
        if k in cols:
            run(f"UPDATE orgs SET {k}=? WHERE id=?", (v, oid))
    return jsonify(one("SELECT * FROM orgs WHERE id=?", (oid,)))


@bp.get("/orgs/<int:oid>/members")
@need_auth
def members(oid):
    if role_in(oid) is None:
        return err("forbidden", 403)
    return jsonify(items=rows("SELECT u.id,u.name,u.email,m.role FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.org_id=?", (oid,)))


@bp.put("/orgs/<int:oid>/members/<int:uid>/role")
@need_auth
def member_role(oid, uid):
    if role_in(oid) is None:
        return err("forbidden", 403)
    r = body().get("role")
    if r not in RANK:
        return err("invalid role")
    run("UPDATE memberships SET role=? WHERE org_id=? AND user_id=?", (r, oid, uid))
    return jsonify(user_id=uid, role=r)


# ---------- billing
@bp.get("/invoices")
@need_auth
def invoices():
    oid = org_ctx()
    if not need_role(oid, "admin"):
        return err("forbidden", 403)
    return jsonify(items=rows("SELECT * FROM invoices WHERE org_id=? ORDER BY id DESC", (oid,)))


@bp.get("/invoices/<int:iid>")
@need_auth
def invoice_get(iid):
    i = one("SELECT * FROM invoices WHERE id=?", (iid,))
    return jsonify(i) if i else err("not found", 404)


@bp.post("/invoices/<int:iid>/coupon")
@need_auth
def invoice_coupon(iid):
    i = one("SELECT * FROM invoices WHERE id=? AND org_id=?", (iid, org_ctx()))
    if not i or not need_role(i["org_id"], "admin"):
        return err("not found", 404)
    cp = apply_coupon(i, body().get("code", ""))
    return jsonify(applied=bool(cp), invoice=one("SELECT * FROM invoices WHERE id=?", (iid,)))


@bp.post("/invoices/<int:iid>/pay")
@need_auth
def invoice_pay(iid):
    i = one("SELECT * FROM invoices WHERE id=? AND org_id=?", (iid, org_ctx()))
    if not i or not need_role(i["org_id"], "admin"):
        return err("not found", 404)
    if i["status"] == "paid":
        return err("already paid")
    pay_invoice(i)
    audit(i["org_id"], "invoice.pay", f"invoice#{iid}")
    return jsonify(status="paid")


# ---------- reports / audit
@bp.get("/reports/usage")
@need_auth
def usage():
    oid = org_ctx()
    days = int(request.args.get("days", 30))
    per = int(request.args.get("per_page", 50))
    out = []
    for i in range(days):  # daily roll-up; also pulls per-day aggregates
        day = (NOW - __import__("datetime").timedelta(days=i)).strftime("%Y-%m-%d")
        r = one("SELECT * FROM usage_daily WHERE org_id=? AND day=?", (oid, day))
        if r:
            out.append(r)
    return jsonify(items=out[:per], days=days, total=len(out))


@bp.get("/audit")
@need_auth
def audit_list():
    oid = org_ctx()
    if not need_role(oid, "admin"):
        return err("forbidden", 403)
    return jsonify(items=rows("SELECT * FROM audit_log WHERE org_id=? ORDER BY id DESC LIMIT 200", (oid,)))


@bp.route("/audit/<int:aid>", methods=["PUT", "DELETE"])
@need_auth
def audit_mod(aid):
    a = one("SELECT * FROM audit_log WHERE id=?", (aid,))
    if not a:
        return err("not found", 404)
    if request.method == "DELETE":
        run("DELETE FROM audit_log WHERE id=?", (aid,))
        return jsonify(deleted=aid)
    d = body()
    run("UPDATE audit_log SET action=?, target=?, actor_name=? WHERE id=?",
        (d.get("action", a["action"]), d.get("target", a["target"]), d.get("actor_name", a["actor_name"]), aid))
    return jsonify(one("SELECT * FROM audit_log WHERE id=?", (aid,)))


# ---------- tokens
@bp.get("/tokens")
@need_auth
def tokens():
    return jsonify(items=rows("SELECT id,name,token,created_at,last_used,revoked FROM api_tokens WHERE user_id=?", (g.user["id"],)))


@bp.post("/tokens")
@need_auth
def token_create():
    tok = "pwk_" + secrets.token_hex(12)
    run("INSERT INTO api_tokens(user_id,org_id,token,name,created_at,revoked,legacy) VALUES(?,?,?,?,?,0,0)",
        (g.user["id"], org_ctx(), tok, body().get("name", "api"), now()))
    return jsonify(token=tok), 201


@bp.delete("/tokens/<int:tid>")
@need_auth
def token_del(tid):
    run("UPDATE api_tokens SET revoked=1 WHERE id=? AND user_id=?", (tid, g.user["id"]))
    return jsonify(revoked=tid)


# ---------- referrals (growth program)
@bp.get("/referrals/me")
@need_auth
def ref_me():
    return jsonify(one("SELECT code, credits_earned FROM referrals WHERE user_id=?", (g.user["id"],)))


@bp.post("/referrals/claim")
@need_auth
def ref_claim():
    code = body().get("code", "")
    r = one("SELECT * FROM referrals WHERE code=?", (code,))
    if not r:
        return err("invalid code", 404)
    run("INSERT INTO referral_claims(code,claimed_by,created_at) VALUES(?,?,?)", (code, g.user["id"], now()))
    run("UPDATE referrals SET credits_earned=credits_earned+5000 WHERE id=?", (r["id"],))
    run("UPDATE orgs SET credit_cents=credit_cents+5000 WHERE id=?", (org_ctx(),))
    return jsonify(credited_cents=5000)


# ---------- integrations
@bp.post("/integrations/fetch")
@need_auth
def int_fetch():
    try:
        status, ctype, data = fetch_url(body().get("url", ""))
    except Exception as e:
        return err(str(e), 400)
    return jsonify(status=status, content_type=ctype, preview=data[:2000].decode("utf-8", "replace"))


@bp.post("/integrations/crm/sync")
@need_auth
def crm_sync():
    oid = org_ctx()
    if not need_role(oid, "admin"):
        return err("forbidden", 403)
    n = crm_pull(one("SELECT * FROM orgs WHERE id=?", (oid,)))
    return jsonify(imported=n)


@bp.get("/integrations/crm/contacts")
@need_auth
def crm_contacts():
    if not need_role(org_ctx(), "admin"):
        return err("forbidden", 403)
    return jsonify(items=rows("SELECT * FROM crm_contacts WHERE org_id=? ORDER BY id DESC LIMIT 100", (org_ctx(),)))


# ---------- platform admin
@bp.get("/admin/users")
@need_auth
def admin_users():
    return jsonify(items=rows("SELECT id,name,email,is_platform_admin,last_login FROM users"))


@bp.get("/admin/orgs")
@need_auth
def admin_orgs():
    return jsonify(items=rows("SELECT id,slug,name,plan,seats,credit_cents,status FROM orgs"))


# ---------- meta / docs
@bp.get("/meta")
def meta():
    return jsonify(name="Planwright API", version="1.4.2", server=request.environ.get("SERVER_SOFTWARE", ""),
                   stack={"flask": flask.__version__, "werkzeug": werkzeug.__version__, "jinja2": jinja2.__version__,
                          "requests": requests.__version__, "python": sys.version.split()[0]})


@bp.get("/openapi.json")
def openapi():
    paths = ["/auth/login", "/me", "/users", "/projects", "/projects/{id}", "/tasks", "/tasks/{id}", "/orgs/{id}/members",
             "/invoices", "/invoices/{id}", "/reports/usage", "/audit", "/tokens", "/referrals/claim", "/integrations/fetch"]
    return jsonify(openapi="3.0.1", info={"title": "Planwright API", "version": "1.4.2"}, servers=[{"url": "/api/v1"}],
                   paths={p: {} for p in paths})


# ---------- legacy v0 (kept for old mobile clients, "sunset 2025-06")
@legacy.get("/users")
@need_auth
def v0_users():
    org = request.args.get("org")
    sql = "SELECT * FROM users" if not org else "SELECT u.* FROM users u JOIN memberships m ON m.user_id=u.id WHERE m.org_id=%d" % int(org)
    return jsonify(items=rows(sql), sunset="2025-06-30")


def json_500(e):
    return jsonify(error="internal error", detail=str(e), trace=traceback.format_exc().splitlines()[-12:]), 500
