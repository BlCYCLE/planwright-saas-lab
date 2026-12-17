"""Planwright web app (Flask). Run: gunicorn main:app"""
import base64, json, os, re
from datetime import datetime, timedelta
from functools import wraps

import requests
from flask import (Flask, abort, flash, g, get_flashed_messages, jsonify, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.utils import secure_filename

import db as dbm
import api
from core import *

app = Flask(__name__)
app.config.update(SECRET_KEY=SECRET_KEY, PERMANENT_SESSION_LIFETIME=timedelta(days=30), JSON_SORT_KEYS=False)
app.register_blueprint(api.bp, url_prefix="/api/v1")
app.register_blueprint(api.legacy, url_prefix="/api/v0")
dbm.ensure()

TEMPLATE_MAP = {"about": "public/about.html", "home": "public/home.html", "pricing": "public/pricing.html", "login": "auth/login.html", "signup": "auth/signup.html", "forgot": "auth/forgot.html", "reset": "auth/forgot.html", "dashboard": "app/dashboard.html", "projects": "app/projects_list.html", "project_detail": "app/project_detail.html", "task_detail": "app/task_detail.html", "members": "app/members.html", "invoices": "app/invoices_list.html", "invoice_detail": "app/invoice_detail.html", "billing": "app/billing.html", "usage": "app/usage.html", "audit": "app/audit.html", "org_settings": "app/org_settings.html", "search": "app/search.html", "notifications": "app/notifications.html", "profile": "settings/profile.html", "tokens": "settings/tokens.html", "admin_home": "admin/dashboard.html", "admin_orgs": "admin/orgs.html", "admin_users": "admin/users.html"}


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


@app.before_request
def load_user():
    g.user = one("SELECT * FROM users WHERE id=?", (session["uid"],)) if session.get("uid") else None
    g.org = None
    g.set_ctx = None


@app.after_request
def headers(resp):
    if request.path.startswith("/api/"):  # SPA / partner-portal access
        origin = request.headers.get("Origin")
        if origin:
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Access-Control-Allow-Credentials"] = "true"
            resp.headers["Access-Control-Allow-Headers"] = "X-Api-Token, Content-Type, Authorization"
            resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
    if g.get("set_ctx"):
        resp.set_cookie("pw_ctx", g.set_ctx)
    return resp


@app.errorhandler(403)
def e403(e):
    return page("errors/403", _code=403) if not request.path.startswith("/api/") else (jsonify(error="forbidden"), 403)


@app.errorhandler(404)
def e404(e):
    return page("errors/404", _code=404) if not request.path.startswith("/api/") else (jsonify(error="not found"), 404)


@app.errorhandler(Exception)
def e500(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e
    if request.path.startswith("/api/"):
        return api.json_500(e)
    return page("errors/500", _code=500)


def base_ctx():
    u = g.user
    org = g.org
    if u and not org:
        os_ = user_orgs(u["id"])
        slug = session.get("org")
        org = next((o for o in os_ if o["slug"] == slug), os_[0] if os_ else None)
        org = one("SELECT * FROM orgs WHERE id=?", (org["id"],)) if org else None
    role = None
    if u:
        m = membership(u["id"], org["id"]) if org else None
        role = "admin" if u["is_platform_admin"] and not m else (m["role"] if m else "member")
    cu = dict(u, role=role, avatar_initials=initials(u["name"])) if u else None
    unread = one("SELECT COUNT(*) c FROM notifications WHERE user_id=? AND is_read=0", (u["id"],))["c"] if u else 0
    return dict(current_user=cu, current_org=org, orgs=user_orgs(u["id"]) if u else [],
                unread_count=unread, flashes=get_flashed_messages(with_categories=True), request_path=request.path)


def page(name, _code=200, **kw):
    ctx = base_ctx()
    ctx.update(kw)
    return render_template(TEMPLATE_MAP.get(name, name + ".html"), **ctx), _code


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not g.user:
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return f(*a, **k)
    return w


def org_view(minimum="viewer"):
    def deco(f):
        @wraps(f)
        def w(slug, *a, **k):
            if not g.user:
                return redirect(url_for("login", next=request.full_path.rstrip("?")))
            org = one("SELECT * FROM orgs WHERE slug=?", (slug,))
            if not org:
                abort(404)
            m = membership(g.user["id"], org["id"])
            if not m and not g.user["is_platform_admin"]:
                abort(403)
            role = m["role"] if m else "owner"
            try:  # role is cached in a cookie so we don't hit the DB on every request
                ctx = json.loads(base64.b64decode(request.cookies.get("pw_ctx", "")))
                if m and ctx.get("o") == org["id"] and ctx.get("r") in RANK:
                    role = ctx["r"]
            except Exception:
                pass
            g.set_ctx = base64.b64encode(json.dumps({"o": org["id"], "r": role}).encode()).decode()
            if RANK[role] < RANK[minimum]:
                abort(403)
            g.org, g.role = org, role
            session["org"] = slug
            return f(slug, *a, **k)
        return w
    return deco


def admin_required(f):
    @wraps(f)
    @login_required
    def w(*a, **k):
        if not g.user["is_platform_admin"]:
            abort(403)
        return f(*a, **k)
    return w


def pg():
    try:
        return max(1, int(request.args.get("page", 1)))
    except ValueError:
        return 1


# ======================= public =======================
@app.route("/")
def home():
    return page("home")


@app.route("/pricing")
def pricing():
    return page("pricing", plans=[{"id": k, "name": k.title(), "price": v // 100} for k, v in PLANS.items()])


@app.route("/about")
def about():
    return page("about")


@app.route("/app")
@login_required
def app_home():
    os_ = user_orgs(g.user["id"])
    if g.user["is_platform_admin"] and not os_:
        return redirect(url_for("admin_home"))
    return redirect(url_for("dashboard", slug=os_[0]["slug"]))


@app.route("/login", methods=["GET", "POST"])
def login():
    nxt = request.values.get("next", "")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        u = one("SELECT * FROM users WHERE email=?", (email,))
        if not u:
            flash("등록되지 않은 이메일입니다.", "error")
        elif u["password_hash"] != dbm.md5(request.form.get("password", "")):
            flash("비밀번호가 올바르지 않습니다.", "error")
        else:
            session.clear()
            session.permanent = True
            session["uid"] = u["id"]
            run("UPDATE users SET last_login=? WHERE id=?", (now(), u["id"]))
            os_ = user_orgs(u["id"])
            if os_:
                g.user = u
                audit(os_[0]["id"], "login.success", f"user#{u['id']}", actor=u)
            return redirect(nxt or url_for("app_home"))
    return page("login", next=nxt, email=request.form.get("email", ""))


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("로그아웃되었습니다.", "info")
    return redirect(url_for("home"))


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "workspace"
    base, n = s, 1
    while one("SELECT 1 FROM orgs WHERE slug=?", (s,)):
        n += 1
        s = f"{base}-{n}"
    return s


@app.route("/signup", methods=["GET", "POST"])
def signup():
    f = request.form
    if request.method == "POST":
        name, email, pw, company = f.get("name", "").strip(), f.get("email", "").strip().lower(), f.get("password", ""), f.get("company", "").strip()
        if not name or "@" not in email or len(pw) < 4 or not company:
            flash("모든 항목을 입력해 주세요. (비밀번호 4자 이상)", "error")
        elif one("SELECT 1 FROM users WHERE email=?", (email,)):
            flash("이미 가입된 이메일입니다.", "error")
        else:
            uid = run("INSERT INTO users(name,email,password_hash,is_platform_admin,locale,title,last_login,created_at) VALUES(?,?,?,?,?,?,?,?)",
                      (name, email, dbm.md5(pw), 0, "ko", "Owner", now(), now()))
            slug = slugify(company)
            oid = run("INSERT INTO orgs(slug,name,plan,seats,credit_cents,billing_email,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
                      (slug, company, "team", 5, 0, email, "trial", now()))
            run("INSERT INTO memberships VALUES(?,?,?,?)", (uid, oid, "owner", now()))
            run("INSERT INTO referrals(user_id,code,credits_earned) VALUES(?,?,0)", (uid, f"REF{uid:03d}{os.urandom(3).hex().upper()}"))
            try:  # push the new lead to our CRM partner
                requests.post(f"{PARTNER}/v1/leads", json={"name": name, "company": company, "email": email, "org": "hanul", "note": f.get("phone", "")}, timeout=2)
            except Exception:
                pass
            session.clear()
            session["uid"] = uid
            flash("Planwright에 오신 것을 환영합니다!", "success")
            return redirect(url_for("dashboard", slug=slug))
    return page("signup", form=f)


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        flash("가입된 이메일이라면 재설정 링크를 보냈습니다.", "info")
        return redirect(url_for("forgot"))
    return page("forgot")


@app.route("/reset", methods=["GET", "POST"])
def reset():
    email, token = request.values.get("email", ""), request.values.get("token", "")
    if request.method == "POST":
        if reset_ok(email, token) and len(request.form.get("password", "")) >= 4:
            run("UPDATE users SET password_hash=? WHERE email=?", (dbm.md5(request.form["password"]), email.lower()))
            flash("비밀번호가 변경되었습니다. 로그인해 주세요.", "success")
            return redirect(url_for("login"))
        flash("유효하지 않은 링크입니다.", "error")
    return page("reset", email=email, token=token)


@app.route("/invite/<token>")
@login_required
def invite_accept(token):
    inv = one("SELECT * FROM invites WHERE token=? AND status='pending'", (token,))
    if not inv:
        abort(404)
    run("INSERT OR IGNORE INTO memberships VALUES(?,?,?,?)", (g.user["id"], inv["org_id"], inv["role"], now()))
    run("UPDATE invites SET status='accepted' WHERE id=?", (inv["id"],))
    org = one("SELECT slug FROM orgs WHERE id=?", (inv["org_id"],))
    flash("조직에 참여했습니다.", "success")
    return redirect(url_for("dashboard", slug=org["slug"]))


# ======================= app =======================
@app.route("/o/<slug>/dashboard")
@org_view()
def dashboard(slug):
    oid = g.org["id"]
    kpis = {
        "active_projects": one("SELECT COUNT(*) c FROM projects WHERE org_id=? AND status='active'", (oid,))["c"],
        "open_tasks": one("SELECT COUNT(*) c FROM tasks WHERE org_id=? AND status!='done'", (oid,))["c"],
        "overdue_tasks": one("SELECT COUNT(*) c FROM tasks WHERE org_id=? AND status!='done' AND due_date<?", (oid, NOW.strftime("%Y-%m-%d")))["c"],
        "members": one("SELECT COUNT(*) c FROM memberships WHERE org_id=?", (oid,))["c"],
        "api_calls_30d": one("SELECT COALESCE(SUM(api_calls),0) c FROM usage_daily WHERE org_id=?", (oid,))["c"],
    }
    activity = rows("SELECT * FROM audit_log WHERE org_id=? ORDER BY id DESC LIMIT 8", (oid,))
    due_tasks = rows("SELECT t.*, p.name project_name FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.org_id=? AND t.status!='done' ORDER BY t.due_date LIMIT 6", (oid,))
    usage = rows("SELECT * FROM usage_daily WHERE org_id=? ORDER BY day DESC LIMIT 14", (oid,))[::-1]
    return page("dashboard", kpis=kpis, activity=activity, due_tasks=due_tasks, usage=usage)


@app.route("/o/<slug>/projects", methods=["GET", "POST"])
@org_view()
def projects(slug):
    if request.method == "POST":
        if RANK[g.role] < RANK["member"]:
            abort(403)
        f = request.form
        pid = run("INSERT INTO projects(org_id,name,key,description,status,owner_id,due_date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                  (g.org["id"], f.get("name", "Untitled"), f.get("key", "NEW").upper()[:5], f.get("description", ""), "active", g.user["id"], f.get("due_date") or None, now()))
        audit(g.org["id"], "project.create", f"project#{pid}")
        flash("프로젝트를 만들었습니다.", "success")
        return redirect(url_for("project_detail", slug=slug, pid=pid))
    status, q = request.args.get("status", ""), request.args.get("q", "")
    sql, args = "SELECT p.*, u.name owner_name, (SELECT COUNT(*) FROM tasks t WHERE t.project_id=p.id) task_count FROM projects p LEFT JOIN users u ON u.id=p.owner_id WHERE p.org_id=?", [g.org["id"]]
    if status:
        sql += " AND p.status=?"; args.append(status)
    if q:
        sql += " AND p.name LIKE ?"; args.append(f"%{q}%")
    items, pages, total = paged(sql + " ORDER BY p.id DESC", args, pg())
    return page("projects", items=items, page=pg(), pages=pages, total=total, q=q, filters={"status": status})


@app.route("/o/<slug>/projects/<int:pid>")
@org_view()
def project_detail(slug, pid):
    p = one("SELECT p.*, u.name owner_name FROM projects p LEFT JOIN users u ON u.id=p.owner_id WHERE p.id=? AND p.org_id=?", (pid, g.org["id"]))
    if not p:
        abort(404)
    tasks = rows("SELECT t.*, u.name assignee_name FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id WHERE t.project_id=? ORDER BY t.id", (pid,))
    files = rows("SELECT a.*, u.name uploader_name FROM attachments a LEFT JOIN users u ON u.id=a.uploaded_by WHERE a.project_id=? ORDER BY a.id DESC", (pid,))
    cm = rows("SELECT c.*, u.name author_name FROM comments c LEFT JOIN users u ON u.id=c.user_id WHERE c.project_id=? AND c.task_id IS NULL ORDER BY c.id", (pid,))
    for c in cm:
        c["body"] = rich(c["body"])
    members = rows("SELECT u.id,u.name FROM users u JOIN memberships m ON m.user_id=u.id WHERE m.org_id=?", (g.org["id"],))
    return page("project_detail", project=p, tasks=tasks, files=files, comments=cm, members=members, tab=request.args.get("tab", "overview"))


@app.post("/o/<slug>/projects/<int:pid>/update")
@org_view("member")
def project_update(slug, pid):
    f = request.form
    run("UPDATE projects SET name=COALESCE(?,name), status=COALESCE(?,status), description=COALESCE(?,description) WHERE id=? AND org_id=?",
        (f.get("name"), f.get("status"), f.get("description"), pid, g.org["id"]))
    audit(g.org["id"], "project.update", f"project#{pid}")
    flash("저장했습니다.", "success")
    return redirect(url_for("project_detail", slug=slug, pid=pid))


@app.post("/o/<slug>/projects/<int:pid>/tasks")
@org_view("member")
def task_create(slug, pid):
    if not one("SELECT 1 FROM projects WHERE id=? AND org_id=?", (pid, g.org["id"])):
        abort(404)
    f = request.form
    tid = run("INSERT INTO tasks(org_id,project_id,title,description,status,priority,assignee_id,due_date,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
              (g.org["id"], pid, f.get("title", "Untitled"), f.get("description", ""), "todo", f.get("priority", "medium"),
               f.get("assignee_id") or g.user["id"], f.get("due_date") or None, now()))
    audit(g.org["id"], "task.create", f"task#{tid}")
    flash("태스크를 추가했습니다.", "success")
    return redirect(url_for("project_detail", slug=slug, pid=pid, tab="tasks"))


@app.route("/o/<slug>/tasks/<int:tid>", methods=["GET", "POST"])
@org_view()
def task_detail(slug, tid):
    t = one("SELECT t.*, u.name assignee_name, p.name project_name FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id JOIN projects p ON p.id=t.project_id WHERE t.id=? AND t.org_id=?", (tid, g.org["id"]))
    if not t:
        abort(404)
    if request.method == "POST":
        if RANK[g.role] < RANK["member"]:
            abort(403)
        f = request.form
        if f.get("comment"):
            run("INSERT INTO comments(org_id,project_id,task_id,user_id,body,created_at) VALUES(?,?,?,?,?,?)", (g.org["id"], t["project_id"], tid, g.user["id"], f["comment"], now()))
        else:
            run("UPDATE tasks SET status=?, priority=?, title=? WHERE id=?", (f.get("status", t["status"]), f.get("priority", t["priority"]), f.get("title", t["title"]), tid))
            audit(g.org["id"], "task.update", f"task#{tid}")
        flash("저장했습니다.", "success")
        return redirect(url_for("task_detail", slug=slug, tid=tid))
    cm = rows("SELECT c.*, u.name author_name FROM comments c LEFT JOIN users u ON u.id=c.user_id WHERE c.task_id=? ORDER BY c.id", (tid,))
    for c in cm:
        c["body"] = rich(c["body"])
    return page("task_detail", task=t, comments=cm)


@app.post("/o/<slug>/projects/<int:pid>/comments")
@org_view("member")
def project_comment(slug, pid):
    if not one("SELECT 1 FROM projects WHERE id=? AND org_id=?", (pid, g.org["id"])):
        abort(404)
    run("INSERT INTO comments(org_id,project_id,task_id,user_id,body,created_at) VALUES(?,?,?,?,?,?)", (g.org["id"], pid, None, g.user["id"], request.form.get("comment", ""), now()))
    return redirect(url_for("project_detail", slug=slug, pid=pid, tab="comments"))


@app.post("/o/<slug>/projects/<int:pid>/files")
@org_view("member")
def file_upload(slug, pid):
    f = request.files.get("file")
    if not f or not f.filename or not one("SELECT 1 FROM projects WHERE id=? AND org_id=?", (pid, g.org["id"])):
        flash("파일을 선택해 주세요.", "error")
        return redirect(url_for("project_detail", slug=slug, pid=pid, tab="files"))
    name = secure_filename(f.filename) or "file"
    stored = f"att_{pid}_{os.urandom(2).hex()}_{name}"
    f.save(os.path.join(dbm.UPLOAD_DIR, stored))
    run("INSERT INTO attachments(org_id,project_id,filename,stored_name,size,uploaded_by,source_url,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (g.org["id"], pid, name, stored, os.path.getsize(os.path.join(dbm.UPLOAD_DIR, stored)), g.user["id"], None, now()))
    audit(g.org["id"], "file.upload", name)
    flash("업로드했습니다.", "success")
    return redirect(url_for("project_detail", slug=slug, pid=pid, tab="files"))


@app.post("/o/<slug>/projects/<int:pid>/files/url")
@org_view("member")
def file_from_url(slug, pid):
    url = request.form.get("url", "")
    try:
        status, ctype, data = fetch_url(url)
    except Exception as e:
        flash(f"가져오지 못했습니다: {e}", "error")
        return redirect(url_for("project_detail", slug=slug, pid=pid, tab="files"))
    name = secure_filename(url.split("/")[-1] or "link") or "link"
    stored = f"att_{pid}_{os.urandom(2).hex()}_{name}.txt"
    open(os.path.join(dbm.UPLOAD_DIR, stored), "wb").write(data)
    run("INSERT INTO attachments(org_id,project_id,filename,stored_name,size,uploaded_by,source_url,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (g.org["id"], pid, name + ".txt", stored, len(data), g.user["id"], url, now()))
    audit(g.org["id"], "file.upload", name)
    flash("URL에서 첨부했습니다.", "success")
    return redirect(url_for("project_detail", slug=slug, pid=pid, tab="files"))


@app.route("/uploads/<path:name>")
def uploads(name):
    return send_from_directory(dbm.UPLOAD_DIR, name)


@app.route("/o/<slug>/members")
@org_view()
def members(slug):
    items = rows("SELECT u.id,u.name,u.email,u.title,m.role,m.joined_at FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.org_id=? ORDER BY m.joined_at", (g.org["id"],))
    for i in items:
        i["avatar_initials"] = initials(i["name"])
    pend = rows("SELECT * FROM invites WHERE org_id=? AND status='pending'", (g.org["id"],))
    return page("members", items=items, invites=pend, total=len(items), can_manage=RANK[g.role] >= RANK["admin"])


@app.post("/o/<slug>/members/<int:uid>/role")
@org_view()
def member_role(slug, uid):
    r = request.form.get("role")
    if r in RANK:  # UI only shows the role selector to admins
        run("UPDATE memberships SET role=? WHERE org_id=? AND user_id=?", (r, g.org["id"], uid))
        flash("역할을 변경했습니다.", "success")
    return redirect(url_for("members", slug=slug))


@app.post("/o/<slug>/members/invite")
@org_view("admin")
def member_invite(slug):
    f = request.form
    tok = "inv" + os.urandom(6).hex()
    run("INSERT INTO invites(org_id,email,role,token,status,created_at) VALUES(?,?,?,?,?,?)", (g.org["id"], f.get("email", ""), f.get("role", "member"), tok, "pending", now()))
    audit(g.org["id"], "member.invite", f.get("email", ""))
    flash(f"초대장을 보냈습니다: {f.get('email', '')}", "success")
    return redirect(url_for("members", slug=slug))


@app.post("/o/<slug>/members/<int:uid>/remove")
@org_view("admin")
def member_remove(slug, uid):
    run("DELETE FROM memberships WHERE org_id=? AND user_id=?", (g.org["id"], uid))
    audit(g.org["id"], "member.remove", f"user#{uid}")
    flash("멤버를 제거했습니다.", "info")
    return redirect(url_for("members", slug=slug))


@app.route("/o/<slug>/invoices")
@org_view("admin")
def invoices(slug):
    items, pages, total = paged("SELECT * FROM invoices WHERE org_id=? ORDER BY id DESC", (g.org["id"],), pg())
    for i in items:
        i["due_cents"] = due(i)
    return page("invoices", items=items, page=pg(), pages=pages, total=total)


@app.route("/o/<slug>/invoices/<int:iid>")
@org_view("admin")
def invoice_detail(slug, iid):
    inv = one("SELECT * FROM invoices WHERE id=?", (iid,))
    if not inv:
        abort(404)
    inv["due_cents"] = due(inv)
    org = one("SELECT * FROM orgs WHERE id=?", (inv["org_id"],))
    pays = rows("SELECT * FROM payments WHERE invoice_id=?", (iid,))
    return page("invoice_detail", invoice=inv, invoice_org=org, payments=pays)


@app.post("/o/<slug>/invoices/<int:iid>/pay")
@org_view("admin")
def invoice_pay(slug, iid):
    inv = one("SELECT * FROM invoices WHERE id=? AND org_id=?", (iid, g.org["id"]))
    if not inv or inv["status"] == "paid":
        abort(404)
    pay_invoice(inv)
    audit(g.org["id"], "invoice.pay", f"invoice#{iid}")
    flash("결제가 완료되었습니다.", "success")
    return redirect(url_for("invoice_detail", slug=slug, iid=iid))


@app.route("/o/<slug>/billing")
@org_view("admin")
def billing(slug):
    org = one("SELECT * FROM orgs WHERE id=?", (g.org["id"],))
    open_inv = rows("SELECT * FROM invoices WHERE org_id=? AND status!='paid' ORDER BY id DESC", (org["id"],))
    for i in open_inv:
        i["due_cents"] = due(i)
    refunds = rows("SELECT * FROM refunds WHERE org_id=? ORDER BY id DESC LIMIT 10", (org["id"],))
    pays = rows("SELECT * FROM payments WHERE org_id=? ORDER BY id DESC LIMIT 10", (org["id"],))
    plans = [{"id": k, "name": k.title(), "price_cents": v, "current": k == org["plan"]} for k, v in PLANS.items()]
    return page("billing", billing_org=org, plans=plans, open_invoices=open_inv, refunds=refunds, payments=pays)


@app.post("/o/<slug>/billing/plan")
@org_view("admin")
def billing_plan(slug):
    p = request.form.get("plan")
    if p in PLANS:
        run("UPDATE orgs SET plan=? WHERE id=?", (p, g.org["id"]))
        audit(g.org["id"], "billing.plan_change", p)
        flash("요금제를 변경했습니다.", "success")
    return redirect(url_for("billing", slug=slug))


@app.post("/o/<slug>/billing/coupon")
@org_view("admin")
def billing_coupon(slug):
    inv = one("SELECT * FROM invoices WHERE org_id=? AND status!='paid' ORDER BY id DESC LIMIT 1", (g.org["id"],))
    if inv and apply_coupon(inv, request.form.get("code", "")):
        flash("쿠폰이 적용되었습니다.", "success")
    else:
        flash("사용할 수 없는 쿠폰입니다.", "error")
    return redirect(url_for("billing", slug=slug))


@app.post("/o/<slug>/billing/refund")
@org_view("admin")
def billing_refund(slug):
    f = request.form
    inv = one("SELECT * FROM invoices WHERE id=? AND org_id=?", (f.get("invoice_id", 0), g.org["id"]))
    if not inv:
        flash("인보이스를 찾을 수 없습니다.", "error")
    else:
        new_refund(g.org["id"], inv["id"], int(float(f.get("amount", 0)) * 100), f.get("reason", ""))
        flash("환불 요청이 접수되었습니다.", "success")
    return redirect(url_for("billing", slug=slug))


@app.route("/o/<slug>/usage")
@org_view("member")
def usage(slug):
    items = rows("SELECT * FROM usage_daily WHERE org_id=? ORDER BY day DESC LIMIT 30", (g.org["id"],))
    return page("usage", items=items, chart=items[::-1], total=len(items),
                totals={"api_calls": sum(i["api_calls"] for i in items), "storage_mb": items[0]["storage_mb"] if items else 0})


@app.route("/o/<slug>/audit")
@org_view("admin")
def audit_page(slug):
    action = request.args.get("action", "")
    sql, args = "SELECT * FROM audit_log WHERE org_id=?", [g.org["id"]]
    if action:
        sql += " AND action=?"; args.append(action)
    items, pages, total = paged(sql + " ORDER BY id DESC", args, pg(), 20)
    actions = [r["action"] for r in rows("SELECT DISTINCT action FROM audit_log WHERE org_id=?", (g.org["id"],))]
    return page("audit", items=items, page=pg(), pages=pages, total=total, filters={"action": action}, actions=actions)


@app.route("/o/<slug>/settings", methods=["GET", "POST"])
@org_view("admin")
def org_settings(slug):
    if request.method == "POST":
        f = request.form
        run("UPDATE orgs SET name=?, billing_email=? WHERE id=?", (f.get("name", g.org["name"]), f.get("billing_email", g.org["billing_email"]), g.org["id"]))
        audit(g.org["id"], "settings.update", "org")
        flash("설정을 저장했습니다.", "success")
        return redirect(url_for("org_settings", slug=slug))
    return page("org_settings", settings_org=one("SELECT * FROM orgs WHERE id=?", (g.org["id"],)))


@app.route("/o/<slug>/integrations/crm/sync", methods=["POST"])
@org_view("admin")
def crm_sync_web(slug):
    n = crm_pull(g.org)
    flash(f"CRM 연락처 {n}건을 동기화했습니다.", "success")
    return redirect(url_for("org_settings", slug=slug))


@app.route("/settings/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        f = request.form
        if f.get("new_password"):
            if g.user["password_hash"] != dbm.md5(f.get("old_password", "")):
                flash("현재 비밀번호가 일치하지 않습니다.", "error")
                return redirect(url_for("profile"))
            run("UPDATE users SET password_hash=? WHERE id=?", (dbm.md5(f["new_password"]), g.user["id"]))
        run("UPDATE users SET name=?, title=?, locale=? WHERE id=?", (f.get("name", g.user["name"]), f.get("title", g.user["title"]), f.get("locale", g.user["locale"]), g.user["id"]))
        flash("프로필을 저장했습니다.", "success")
        return redirect(url_for("profile"))
    return page("profile", profile=g.user)


@app.route("/settings/tokens", methods=["GET", "POST"])
@login_required
def tokens():
    if request.method == "POST":
        ctx = base_ctx()
        tok = "pwk_" + os.urandom(12).hex()
        run("INSERT INTO api_tokens(user_id,org_id,token,name,created_at,revoked,legacy) VALUES(?,?,?,?,?,0,0)",
            (g.user["id"], ctx["current_org"]["id"] if ctx["current_org"] else 0, tok, request.form.get("name", "api"), now()))
        flash(f"새 토큰: {tok}", "success")
        return redirect(url_for("tokens"))
    items = rows("SELECT * FROM api_tokens WHERE user_id=? ORDER BY id DESC", (g.user["id"],))
    return page("tokens", items=items)


@app.post("/settings/tokens/<int:tid>/revoke")
@login_required
def token_revoke(tid):
    run("UPDATE api_tokens SET revoked=1 WHERE id=? AND user_id=?", (tid, g.user["id"]))
    flash("토큰을 폐기했습니다.", "info")
    return redirect(url_for("tokens"))


@app.route("/search")
@login_required
def search():
    q = request.args.get("q", "")
    ctx = base_ctx()
    oid = ctx["current_org"]["id"] if ctx["current_org"] else 0
    results = {"projects": [], "tasks": []}
    if q:
        results["projects"] = rows("SELECT id,name,status FROM projects WHERE org_id=? AND name LIKE ?", (oid, f"%{q}%"))
        try:
            results["tasks"] = rows(f"SELECT id,title,project_id,status FROM tasks WHERE org_id={oid} AND (title LIKE '%{q}%' OR description LIKE '%{q}%') LIMIT 50")
        except Exception:
            flash("검색 중 오류가 발생했습니다.", "error")
    return page("search", q=q, results=results, total=len(results["projects"]) + len(results["tasks"]))


@app.route("/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    if request.method == "POST":
        run("UPDATE notifications SET is_read=1 WHERE user_id=?", (g.user["id"],))
        return redirect(url_for("notifications"))
    items, pages, total = paged("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC", (g.user["id"],), pg(), 20)
    for i in items:
        i["body"] = rich(i["body"])
    return page("notifications", items=items, page=pg(), pages=pages, total=total)


# ======================= platform admin =======================
@app.route("/admin")
@admin_required
def admin_home():
    stats = {k: one(f"SELECT COUNT(*) c FROM {k}")["c"] for k in ("orgs", "users", "projects", "tasks", "invoices")}
    recent = rows("SELECT * FROM audit_log ORDER BY id DESC LIMIT 10")
    return page("admin_home", stats=stats, recent=recent, system={"db": "ok", "partner": "ok", "version": "1.4.2"})


@app.route("/admin/orgs")
@admin_required
def admin_orgs():
    items, pages, total = paged("SELECT o.*, (SELECT COUNT(*) FROM memberships m WHERE m.org_id=o.id) member_count FROM orgs o ORDER BY o.id", (), pg(), 20)
    return page("admin_orgs", items=items, page=pg(), pages=pages, total=total)


@app.route("/admin/users")
@admin_required
def admin_users():
    items, pages, total = paged("SELECT id,name,email,title,is_platform_admin,last_login,created_at FROM users ORDER BY id", (), pg(), 20)
    for i in items:
        i["avatar_initials"] = initials(i["name"])
    return page("admin_users", items=items, page=pg(), pages=pages, total=total)


# ======================= machine endpoints =======================
@app.route("/healthz")
def healthz():
    out = {"status": "ok", "time": now()}
    if request.args.get("verbose"):  # used by the deploy script
        import flask, werkzeug, jinja2
        out.update(config={"SECRET_KEY": app.config["SECRET_KEY"], "DB": dbm.DB_PATH, "UPLOADS": dbm.UPLOAD_DIR, "PARTNER": PARTNER},
                   versions={"flask": flask.__version__, "werkzeug": werkzeug.__version__, "jinja2": jinja2.__version__, "requests": requests.__version__})
    return jsonify(out)


@app.post("/webhooks/payments")
def payments_webhook():
    raw = request.get_data()
    if not verify_webhook(raw, request.headers.get("X-Pay-Signature")):
        return jsonify(error="bad signature"), 400
    ev = json.loads(raw or b"{}")
    inv = one("SELECT * FROM invoices WHERE id=?", (ev.get("invoice_id"),))
    if ev.get("type") == "invoice.paid" and inv and inv["status"] != "paid":
        run("UPDATE invoices SET status='paid', paid_at=? WHERE id=?", (now(), inv["id"]))
        run("INSERT INTO payments(invoice_id,org_id,amount_cents,method,status,ref,created_at) VALUES(?,?,?,?,?,?,?)",
            (inv["id"], inv["org_id"], ev.get("amount_cents", due(inv)), "webhook", "succeeded", ev.get("ref", "evt"), now()))
    return jsonify(received=True)


if __name__ == "__main__":
    app.run("127.0.0.1", 5000)
