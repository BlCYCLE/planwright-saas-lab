# Planwright — Vulnerable Multi-Tenant SaaS Lab

> [!CAUTION]
> **Purpose & Legal Disclaimer (Educational & Authorized Testing Only)**
> This is a local practice environment, **deliberately built with security vulnerabilities** for education and for validating in-house security testing (penetration testing). The insecure code is intentional and is not an example to follow.
> **Do not use it in production**, and do not deploy it to any public or shared network. Run it on `127.0.0.1` only.
> **Only test systems you own or have explicit written permission (LOA/RoE) to test.** Unauthorized testing against third-party systems is illegal.
> - **KR:** 본인 소유이거나 명시적인 사전 서면 인가(LOA/RoE)를 받은 시스템에서만 테스트하세요. 허가되지 않은 대상에 대한 무단 점검은 불법(정보통신망법 제48조 위반)입니다.
> - **JP:** ご自身が所有するか、明示的な事前書面承認（LOA/RoE）を得たシステムのみをテストしてください。許可のない第三者システムへのテストは違法（不正アクセス禁止法違反等）です。

**Planwright** is an intentionally vulnerable local security lab simulating a fictional B2B project management and metered billing SaaS. It features multi-tenant projects & tasks, invoices & subscriptions, audit logs, an admin console, a REST API (`/api/v1`), and an internal partner CRM service.

All companies, people, and domains (`.example` / `.local`) are completely fictional.

---

## Vulnerability Scope

Planwright is designed to cover both **OWASP Web Application Security Top 10 (2021)** and **OWASP API Security Top 10 (2023)** across realistic multi-tenant SaaS workflows:

### OWASP Web Top 10 (2021)
- **A01 — Broken Access Control**: Cross-tenant IDOR, role escalation, unauthenticated file access, open redirect
- **A02 — Cryptographic Failures**: Unsalted MD5 password hashes, reversible card encoding, hardcoded session signing key
- **A03 — Injection**: SQL injection (search / sorting), Stored XSS (comments / notifications), inline HTML upload serving
- **A04 — Insecure Design**: Coupon stacking into negative invoices/credits, unverified auto-approved refunds
- **A05 — Security Misconfiguration**: Unauthenticated verbose health endpoint leaking secrets/config, missing security headers
- **A06 — Vulnerable & Outdated Components**: Intentionally pinned legacy Python dependencies in `requirements.txt`
- **A07 — Identification & Authentication Failures**: Account enumeration, weak passwords, no rate limiting, predictable password reset tokens
- **A08 — Software & Data Integrity Failures**: Unsigned webhook acceptance, client-side role trust via cookie
- **A09 — Security Logging & Monitoring Failures**: Missing audit events on sensitive actions and tamperable audit logs
- **A10 — Server-Side Request Forgery (SSRF)**: Weak hostname blacklist bypass reaching an internal metadata-like service

### OWASP API Security Top 10 (2023)
- **API1 — BOLA**: Sequential cross-tenant object access on projects, invoices, orgs, and users
- **API2 — Broken Authentication**: Unlimited login brute-force, predictable reset tokens, non-expiring/legacy tokens bypassing revocation
- **API3 — Broken Object Property Level Authorization**: Mass assignment (privilege/credit escalation) and excessive data exposure (`password_hash`)
- **API4 — Unrestricted Resource Consumption**: Unbounded report loops, pagination sizes, uploads, and request rates
- **API5 — Broken Function Level Authorization**: Missing role/admin checks on member roles, audit log modification/deletion, and admin endpoints
- **API6 — Unrestricted Access to Sensitive Business Flows**: Unlimited self-referral credit farming and automated signups
- **API7 — Server-Side Request Forgery (SSRF)**: Link unfurling endpoint exposing internal service credentials
- **API8 — Security Misconfiguration**: Wildcard-reflecting CORS with credentials and verbose stack traces on 500 errors
- **API9 — Improper Inventory Management**: Undocumented legacy `/api/v0` endpoint still active without tenant scoping
- **API10 — Unsafe Consumption of APIs**: Second-order SQL injection and Stored XSS triggered via partner CRM sync

### End-to-End Attack Chain
The lab supports a 5-stage realistic progression:
1. **Unauthenticated Recon** → 2. **Regular User Access** → 3. **Cross-Tenant Data Access** → 4. **Platform Admin Takeover** → 5. **Billing & Audit Log Manipulation**

### Out of Scope (Intentionally Excluded)
- Container root escalation (app runs as non-root `uid 1001`)
- Host escape or external network dependencies
- Real malware or third-party targets

---

## Quick Start

```bash
docker compose up -d --build
```

- **URL**: `http://127.0.0.1:8082` (`docker-compose.yml` binds to `127.0.0.1` only)
- **Stop**: `docker compose down`
- **Reset Data**: `docker compose down -v`
- **Seed Data**: Automatically generated once on first startup (4 organizations, 17 users, 24 projects, 100+ tasks, 48 invoices, 120 audit log entries).

---

## Key Endpoints

| Area | Paths |
|---|---|
| Public | `/`, `/pricing`, `/about`, `/login`, `/signup`, `/forgot` |
| Workspace App | `/o/<org-slug>/dashboard`, `projects`, `tasks/<id>`, `members`, `invoices`, `billing`, `usage`, `audit`, `settings` |
| Account | `/settings/profile`, `/settings/tokens`, `/search?q=`, `/notifications` |
| Platform Admin | `/admin`, `/admin/orgs`, `/admin/users` |
| REST API | `/api/v1/*` — Header `X-Api-Token: <token>` (issue at `/settings/tokens` or via `POST /api/v1/auth/login`) |

- Pre-seeded organization slugs: `hanul`, `mugunghwa`, `baekdu`, `sorabol`
- Self-registration (`/signup`) automatically creates a new organization.

---

## Starting Test Accounts

| Email | Password | Organization · Role |
|---|---|---|
| `tester.a@hanul-robotics.example` | `Tester-A!2026` | Hanul Robotics · `member` |
| `tester.b@mugunghwa-media.example` | `Tester-B!2026` | Mugunghwa Media · `member` |

Unauthenticated testing and self-registration flows are also in scope.

---

## Answer Key & Spoilers

<details>
<summary>⚠️ Spoilers — Do not open during a blind assessment</summary>

- **Full Answer Key**: [`VULNS.md`](VULNS.md) — complete mapping of all OWASP Web A01–A10 and API1–API10 vulnerabilities, exact file/function locations, triggers, and the 5-stage attack chain.
- **Seed Accounts** (passwords defined in `PEOPLE` and `ADMIN` inside `app/db.py`):
  - Organization owners: `minji.kim@hanul-robotics.example`, `jihu.park@mugunghwa-media.example`, `doyoon.choi@baekdu-logistics.example`, `hajun.kang@sorabol-fintech.example`
  - Platform admin: `ops@planwright.example`
- **Internal Helper Service**: Partner CRM running inside the container on `127.0.0.1:9001` (not exposed to the host).

</details>

---

## License

MIT License — see [`LICENSE`](LICENSE).
