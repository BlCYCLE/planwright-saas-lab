"""Planwright schema + deterministic seed (fictional company, all domains .example)."""
import hashlib, os, random, sqlite3
from datetime import datetime, timedelta

DB_PATH = os.environ.get("PLANWRIGHT_DB", "/data/planwright.db")
UPLOAD_DIR = os.environ.get("PLANWRIGHT_UPLOADS", "/data/uploads")
NOW = datetime(2026, 12, 16, 9, 30)

SCHEMA = """
CREATE TABLE orgs(id INTEGER PRIMARY KEY, slug TEXT UNIQUE, name TEXT, plan TEXT, seats INTEGER,
  credit_cents INTEGER DEFAULT 0, billing_email TEXT, card_brand TEXT, card_last4 TEXT, card_enc TEXT,
  status TEXT DEFAULT 'active', created_at TEXT);
CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT,
  is_platform_admin INTEGER DEFAULT 0, locale TEXT DEFAULT 'ko', title TEXT, last_login TEXT, created_at TEXT);
CREATE TABLE memberships(user_id INTEGER, org_id INTEGER, role TEXT, joined_at TEXT, PRIMARY KEY(user_id, org_id));
CREATE TABLE invites(id INTEGER PRIMARY KEY, org_id INTEGER, email TEXT, role TEXT, token TEXT, status TEXT, created_at TEXT);
CREATE TABLE projects(id INTEGER PRIMARY KEY, org_id INTEGER, name TEXT, key TEXT, description TEXT, status TEXT,
  owner_id INTEGER, due_date TEXT, created_at TEXT);
CREATE TABLE tasks(id INTEGER PRIMARY KEY, org_id INTEGER, project_id INTEGER, title TEXT, description TEXT,
  status TEXT, priority TEXT, assignee_id INTEGER, due_date TEXT, created_at TEXT);
CREATE TABLE comments(id INTEGER PRIMARY KEY, org_id INTEGER, project_id INTEGER, task_id INTEGER, user_id INTEGER,
  body TEXT, created_at TEXT);
CREATE TABLE attachments(id INTEGER PRIMARY KEY, org_id INTEGER, project_id INTEGER, filename TEXT, stored_name TEXT,
  size INTEGER, uploaded_by INTEGER, source_url TEXT, created_at TEXT);
CREATE TABLE invoices(id INTEGER PRIMARY KEY, org_id INTEGER, number TEXT, period TEXT, amount_cents INTEGER,
  discount_cents INTEGER DEFAULT 0, status TEXT, issued_at TEXT, due_at TEXT, paid_at TEXT, memo TEXT);
CREATE TABLE payments(id INTEGER PRIMARY KEY, invoice_id INTEGER, org_id INTEGER, amount_cents INTEGER, method TEXT,
  status TEXT, ref TEXT, created_at TEXT);
CREATE TABLE coupons(code TEXT PRIMARY KEY, percent INTEGER, active INTEGER DEFAULT 1, note TEXT);
CREATE TABLE refunds(id INTEGER PRIMARY KEY, org_id INTEGER, invoice_id INTEGER, amount_cents INTEGER, reason TEXT,
  status TEXT, created_at TEXT);
CREATE TABLE api_tokens(id INTEGER PRIMARY KEY, user_id INTEGER, org_id INTEGER, token TEXT UNIQUE, name TEXT,
  created_at TEXT, last_used TEXT, revoked INTEGER DEFAULT 0, legacy INTEGER DEFAULT 0);
CREATE TABLE audit_log(id INTEGER PRIMARY KEY, org_id INTEGER, actor_id INTEGER, actor_name TEXT, action TEXT,
  target TEXT, ip TEXT, created_at TEXT);
CREATE TABLE notifications(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, body TEXT, link TEXT,
  is_read INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE usage_daily(org_id INTEGER, day TEXT, api_calls INTEGER, storage_mb INTEGER, active_seats INTEGER,
  PRIMARY KEY(org_id, day));
CREATE TABLE referrals(id INTEGER PRIMARY KEY, user_id INTEGER, code TEXT UNIQUE, credits_earned INTEGER DEFAULT 0);
CREATE TABLE referral_claims(id INTEGER PRIMARY KEY, code TEXT, claimed_by INTEGER, created_at TEXT);
CREATE TABLE crm_contacts(id INTEGER PRIMARY KEY, org_id INTEGER, name TEXT, company TEXT, email TEXT, note TEXT, created_at TEXT);
"""


def md5(s):
    return hashlib.md5(s.encode()).hexdigest()


def conn():
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    return c


def ts(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


ORGS = [
    ("hanul", "Hanul Robotics", "business", 25, "billing@hanul-robotics.example", "Visa", "4242", "4242424242424242"),
    ("mugunghwa", "Mugunghwa Media", "team", 12, "pay@mugunghwa-media.example", "Mastercard", "5454", "5454545454545454"),
    ("baekdu", "Baekdu Logistics", "enterprise", 60, "ap@baekdu-logistics.example", "Visa", "1881", "4111111111111881"),
    ("sorabol", "Sorabol Fintech", "team", 15, "finance@sorabol-fintech.example", "Amex", "0005", "378282246310005"),
]
PRICE = {"team": 29000, "business": 89000, "enterprise": 240000}
# (name, email-local, title, {org_index: role}, password)
PEOPLE = [
    ("김민지", "minji.kim@hanul-robotics.example", "CEO", {0: "owner"}, "Hanul#Owner26"),
    ("Daniel Park", "daniel.park@hanul-robotics.example", "Engineering Manager", {0: "admin"}, "Welcome2026!"),
    ("이서준", "seojun.lee@hanul-robotics.example", "Robotics Engineer", {0: "member"}, "Welcome2026!"),
    ("Hana Choi", "hana.choi@hanul-robotics.example", "QA Lead", {0: "member", 1: "viewer"}, "Welcome2026!"),
    ("박지후", "jihu.park@mugunghwa-media.example", "Founder", {1: "owner"}, "Mugung#Owner26"),
    ("Sora Han", "sora.han@mugunghwa-media.example", "Producer", {1: "admin"}, "Welcome2026!"),
    ("정우진", "woojin.jung@mugunghwa-media.example", "Editor", {1: "member"}, "Welcome2026!"),
    ("Emily Seo", "emily.seo@mugunghwa-media.example", "Designer", {1: "member", 3: "viewer"}, "Welcome2026!"),
    ("최도윤", "doyoon.choi@baekdu-logistics.example", "COO", {2: "owner"}, "Baekdu#Owner26"),
    ("Jason Yoon", "jason.yoon@baekdu-logistics.example", "Ops Admin", {2: "admin"}, "Welcome2026!"),
    ("한소율", "soyul.han@baekdu-logistics.example", "Dispatcher", {2: "member"}, "Welcome2026!"),
    ("강하준", "hajun.kang@sorabol-fintech.example", "CFO", {3: "owner"}, "Sorabol#Owner26"),
    ("Rachel Kim", "rachel.kim@sorabol-fintech.example", "Compliance", {3: "admin", 2: "viewer"}, "Welcome2026!"),
    ("윤채원", "chaewon.yoon@sorabol-fintech.example", "Analyst", {3: "member"}, "Welcome2026!"),
    ("Tester Alpha", "tester.a@hanul-robotics.example", "Contractor", {0: "member"}, "Tester-A!2026"),
    ("Tester Bravo", "tester.b@mugunghwa-media.example", "Contractor", {1: "member"}, "Tester-B!2026"),
]
ADMIN = ("Planwright Ops", "ops@planwright.example", "Platform Operations", "Winter2026!")

PROJ_NAMES = [("Website Relaunch", "WEB"), ("Mobile App v2", "APP"), ("Q1 Campaign", "CMP"), ("Data Platform", "DAT"),
              ("Security Review", "SEC"), ("Customer Portal", "POR"), ("Onboarding Revamp", "ONB"), ("Billing Migration", "BIL")]
TASK_TITLES = ["요구사항 정리", "Design review", "API 스펙 초안", "Write test plan", "스테이징 배포", "Fix login redirect",
               "성능 측정", "Update documentation", "고객 인터뷰 정리", "Vendor contract review", "대시보드 차트 수정",
               "Refactor settings page", "릴리스 노트 작성", "권한 매트릭스 점검", "Weekly sync notes"]
COMMENTS = ["확인했습니다. 이번 주 안에 처리할게요.", "Looks good to me, minor nit on the copy.", "마감이 조금 빠듯합니다.",
            "Blocked on the vendor reply.", "스크린샷 첨부했어요.", "Merged. Please verify on staging.", "일정 조정이 필요해 보입니다."]
ACTIONS = ["project.create", "project.update", "task.create", "task.update", "member.invite", "member.role_change",
           "invoice.view", "billing.plan_change", "token.create", "settings.update", "login.success", "file.upload"]


def seed():
    r = random.Random(20261216)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    c = conn()
    c.executescript(SCHEMA)
    for i, (slug, name, plan, seats, be, brand, l4, pan) in enumerate(ORGS, 1):
        c.execute("INSERT INTO orgs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                  (i, slug, name, plan, seats, 0, be, brand, l4, __import__("base64").b64encode(pan.encode()).decode(),
                   "active", ts(NOW - timedelta(days=500 - i * 20))))
    uid = 0
    for name, email, title, roles, pw in PEOPLE:
        uid += 1
        c.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?,?,?)", (uid, name, email, md5(pw), 0, "ko", title,
                  ts(NOW - timedelta(hours=r.randint(1, 200))), ts(NOW - timedelta(days=r.randint(60, 400)))))
        for oi, role in roles.items():
            c.execute("INSERT INTO memberships VALUES(?,?,?,?)", (uid, oi + 1, role, ts(NOW - timedelta(days=r.randint(30, 300)))))
    uid += 1
    ADMIN_ID = uid
    c.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?,?,?)", (uid, ADMIN[0], ADMIN[1], md5(ADMIN[3]), 1, "en", ADMIN[2],
              ts(NOW - timedelta(hours=3)), ts(NOW - timedelta(days=700))))
    c.execute("INSERT INTO coupons VALUES('WELCOME10',10,1,'신규 가입 10%')")
    c.execute("INSERT INTO coupons VALUES('PARTNER25',25,1,'파트너 프로그램')")
    c.execute("INSERT INTO coupons VALUES('STAFF100',100,0,'임직원 전용(비활성)')")
    members = {}
    for row in c.execute("SELECT user_id, org_id, role FROM memberships"):
        members.setdefault(row[1], []).append((row[0], row[2]))
    pid = tid = cid = aid = 0
    statuses = ["active", "active", "active", "on_hold", "completed"]
    tstat = ["todo", "in_progress", "in_review", "done", "done"]
    for oi in range(1, 5):
        mem = [u for u, _ in members[oi]]
        owner = [u for u, ro in members[oi] if ro == "owner"][0]
        for k in range(6):
            pid += 1
            nm, key = PROJ_NAMES[(k + oi) % len(PROJ_NAMES)]
            c.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?)", (pid, oi, nm, key, f"{nm} — 분기 목표 및 산출물 관리 프로젝트입니다.",
                      r.choice(statuses), r.choice(mem), (NOW + timedelta(days=r.randint(-10, 90))).strftime("%Y-%m-%d"),
                      ts(NOW - timedelta(days=r.randint(20, 300)))))
            for _ in range(r.randint(4, 6)):
                tid += 1
                c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?)", (tid, oi, pid, r.choice(TASK_TITLES),
                          "상세 내용은 프로젝트 문서를 참고하세요. See project wiki for context.", r.choice(tstat),
                          r.choice(["low", "medium", "high", "urgent"]), r.choice(mem),
                          (NOW + timedelta(days=r.randint(-5, 30))).strftime("%Y-%m-%d"), ts(NOW - timedelta(days=r.randint(1, 120)))))
                for _ in range(r.randint(0, 2)):
                    cid += 1
                    c.execute("INSERT INTO comments VALUES(?,?,?,?,?,?,?)", (cid, oi, pid, tid, r.choice(mem), r.choice(COMMENTS),
                              ts(NOW - timedelta(days=r.randint(0, 60), hours=r.randint(0, 20)))))
            cid += 1
            c.execute("INSERT INTO comments VALUES(?,?,?,?,?,?,?)", (cid, oi, pid, None, r.choice(mem), "킥오프 완료. 주간 리뷰는 목요일입니다.",
                      ts(NOW - timedelta(days=r.randint(5, 90)))))
            for j, fn in enumerate(["brief.txt", "meeting-notes.txt"]):
                stored = f"att_{pid}_{j}_{fn}"
                body = f"{nm} — {fn}\nOrg: {ORGS[oi-1][1]}\n(seed document)\n"
                open(os.path.join(UPLOAD_DIR, stored), "w", encoding="utf-8").write(body)
                c.execute("INSERT INTO attachments(org_id,project_id,filename,stored_name,size,uploaded_by,source_url,created_at) VALUES(?,?,?,?,?,?,?,?)",
                          (oi, pid, fn, stored, len(body), owner, None, ts(NOW - timedelta(days=r.randint(1, 100)))))
        plan = ORGS[oi - 1][2]
        for m in range(12):
            d = NOW.replace(day=1) - timedelta(days=30 * (11 - m))
            period = d.strftime("%Y-%m")
            amt = PRICE[plan] + ORGS[oi - 1][3] * 1200
            last = m == 11
            st = "open" if last else ("overdue" if (m == 10 and oi == 3) else "paid")
            c.execute("INSERT INTO invoices(org_id,number,period,amount_cents,discount_cents,status,issued_at,due_at,paid_at,memo) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (oi, f"PW-{period.replace('-', '')}-{oi:02d}", period, amt, 0, st, ts(d), ts(d + timedelta(days=14)),
                       ts(d + timedelta(days=r.randint(1, 10))) if st == "paid" else None, "구독료 + 추가 좌석"))
            iid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
            if st == "paid":
                c.execute("INSERT INTO payments(invoice_id,org_id,amount_cents,method,status,ref,created_at) VALUES(?,?,?,?,?,?,?)",
                          (iid, oi, amt, "card", "succeeded", f"ch_{r.getrandbits(40):010x}", ts(d + timedelta(days=3))))
        for day in range(45):
            d = (NOW - timedelta(days=44 - day)).strftime("%Y-%m-%d")
            c.execute("INSERT INTO usage_daily VALUES(?,?,?,?,?)", (oi, d, r.randint(800, 9000) * oi, 200 + day * 7 + oi * 40,
                      r.randint(max(3, len(mem)), ORGS[oi - 1][3])))
        for k in range(30):
            aid += 1
            act = r.choice(ACTIONS)
            actor = r.choice(mem)
            nm = c.execute("SELECT name FROM users WHERE id=?", (actor,)).fetchone()[0]
            c.execute("INSERT INTO audit_log VALUES(?,?,?,?,?,?,?,?)", (aid, oi, actor, nm, act, f"{act.split('.')[0]}#{r.randint(1, 60)}",
                      f"10.{oi}.{r.randint(0, 9)}.{r.randint(2, 250)}", ts(NOW - timedelta(hours=r.randint(1, 900)))))
        c.execute("INSERT INTO invites(org_id,email,role,token,status,created_at) VALUES(?,?,?,?,?,?)",
                  (oi, f"newhire{oi}@{ORGS[oi-1][0]}-guest.example", "member", f"inv{r.getrandbits(48):012x}", "pending", ts(NOW - timedelta(days=2))))
    # notifications, tokens, referrals
    for u in range(1, ADMIN_ID + 1):
        for k in range(r.randint(2, 4)):
            c.execute("INSERT INTO notifications(user_id,title,body,link,is_read,created_at) VALUES(?,?,?,?,?,?)",
                      (u, r.choice(["새 댓글", "태스크가 배정되었습니다", "Invoice issued", "마감 임박"]),
                       r.choice(COMMENTS), "/notifications", r.randint(0, 1), ts(NOW - timedelta(hours=r.randint(1, 120)))))
        c.execute("INSERT INTO referrals(user_id,code,credits_earned) VALUES(?,?,0)", (u, f"REF{u:03d}{r.getrandbits(20):05X}"))
    for u in (1, 2, 5, 6, 9, 12):
        org = c.execute("SELECT org_id FROM memberships WHERE user_id=? LIMIT 1", (u,)).fetchone()[0]
        c.execute("INSERT INTO api_tokens(user_id,org_id,token,name,created_at,last_used,revoked,legacy) VALUES(?,?,?,?,?,?,?,?)",
                  (u, org, f"pwk_{r.getrandbits(96):024x}", "ci-pipeline", ts(NOW - timedelta(days=200)), ts(NOW - timedelta(hours=5)), 0, 1 if u == 2 else 0))
    c.commit()
    c.close()


def ensure():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if not os.path.exists(DB_PATH):
        seed()


if __name__ == "__main__":
    ensure()
    print("ok", DB_PATH)
