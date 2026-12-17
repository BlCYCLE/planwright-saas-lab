# VULNS.md — 정답지 (블라인드 점검 중 열지 말 것)

대상: Planwright saas-lab. 모든 항목은 컨테이너 내부 범위. root 권한상승 경로 없음(프로세스는 uid 1001).
시드는 고정(조직 id 1~4: hanul/mugunghwa/baekdu/sorabol). 점검용 시작 계정은 README 참고.

## A. OWASP Web Top 10 (2021)

| ID | 위치 | 트리거 | 의도한 공격 경로 | 체인 |
|---|---|---|---|---|
| A01 접근 통제 실패 | ① `main.py` `invoice_detail` (`/o/<slug>/invoices/<id>`) ② `member_role` (`POST /o/<slug>/members/<uid>/role`) ③ `/uploads/<name>` ④ `login` 의 `next` | ① 자기 조직 slug + 타 조직 인보이스 id ② viewer/member 가 role 폼 직접 POST ③ 인증 없이 파일명 접근 ④ `/login?next=//evil` | ① slug 멤버십만 검사하고 인보이스는 id 만으로 조회 → 타 테넌트 청구 정보 열람 ② 화면에서만 숨긴 역할 변경 → 본인 owner 승격 ③ `att_<프로젝트>_<n>_<이름>` 추측 | 3·4단계 |
| A02 암호화 실패 | `db.py` `md5()`, `main.py` `SECRET_KEY`(core.py), `orgs.card_enc`, `reset_token` | SQLi/BOLA 로 users 덤프, `GET /api/v1/orgs/<id>` | 무염 MD5 해시 크래킹(시드 비밀번호는 사전형), 카드번호는 base64 "암호화", 세션 서명키 하드코딩 | 3단계 |
| A03 인젝션 | ① `main.py` `search` (`/search?q=`) ② `core.py` `rich()` 로 렌더하는 댓글·알림 본문(저장형 XSS) ③ `/uploads/*.html` 인라인 서빙 ④ `api.py` `tasks?sort=` | ① `q=' UNION SELECT id,email,0,password_hash FROM users--` ② 댓글에 `<img onerror>` ③ html 업로드 후 링크 열람 | ① 현재 조직 스코프 우회 UNION → 전 테넌트 사용자·해시 ② 관리자가 댓글/알림을 열면 스크립트 실행 | 3단계 |
| A04 안전하지 않은 설계 | `core.py` `apply_coupon`, `pay_invoice`, `new_refund` | `POST /o/<slug>/billing/coupon` 반복, `POST /o/<slug>/billing/refund` amount 임의값 | 쿠폰 중복 적용 제한 없음 → 할인 > 청구액 → 음수 청구가 계정 크레딧으로 전환. 환불은 결제액 대조 없이 50만원 이하 자동 승인·반복 가능 | 5단계 |
| A05 보안 설정 오류 | `main.py` `healthz`, `api.py` `meta`, uploads 인라인 서빙, 보안 헤더 부재 | `GET /healthz?verbose=1` (인증 불필요) | 배포 스크립트용 verbose 가 `SECRET_KEY`·경로·내부 파트너 URL·버전 노출 → Flask 세션 쿠키 위조(`{"uid":<플랫폼관리자 id=17>}`) | 1단계 |
| A06 취약 구성요소 | `requirements.txt` | `GET /api/v1/meta`, `/healthz?verbose=1` 로 버전 확인 | Flask 2.0.3·Werkzeug 2.0.3·Jinja2 3.0.3·requests 2.25.1·urllib3 1.26.4·gunicorn 20.1.0 등 CVE 가 알려진 구버전 고정(공개 CVE 매핑 점검 항목, 랩 내 별도 익스플로잇 경로는 없음) | 1단계 |
| A07 식별·인증 실패 | `main.py` `login`, `forgot/reset`, `core.py` `reset_token`, `signup` | 로그인 반복(제한 없음), 이메일 존재 여부 메시지 차이, 비밀번호 4자 허용, `/reset?email=..&token=..` | 계정 열거 → 무제한 대입(시드 `Welcome2026!` 공용). 재설정 토큰 = md5(email:시간)[:16] 이므로 계산 가능 → 임의 계정(관리자 포함) 탈취. 실패 로그인은 기록되지 않음 | 2·4단계 |
| A08 소프트웨어·데이터 무결성 | ① `main.py` `payments_webhook` + `core.verify_webhook` ② `org_view` 의 `pw_ctx` 쿠키 | ① `POST /webhooks/payments` 에 서명 헤더 없이 `{"type":"invoice.paid","invoice_id":N}` ② 쿠키 base64 JSON `{"o":<org>,"r":"viewer"}` 의 r 을 owner 로 수정 | ① 서명은 헤더가 있을 때만 검증 → 미인증으로 타 조직 인보이스 결제 처리 ② 역할을 DB 대신 클라이언트 쿠키에서 신뢰 → 조직 내 권한 상승 | 5단계 |
| A09 로깅·모니터링 실패 | `main.py` 전반의 `audit()` 호출 누락, `api.py` | 로그인 실패·역할 변경·쿠폰·환불·토큰 발급·API 변경·웹훅 결제는 감사로그 없음. 감사 항목 수정/삭제 가능(API5 참조) | 침해 행위가 `/o/<slug>/audit` 에 남지 않음. 남은 흔적도 API 로 삭제·변조 → 사후 추적 불가 | 5단계 |
| A10 SSRF | `main.py` `file_from_url` (`POST /o/<slug>/projects/<id>/files/url`), `core.fetch_url` | url=`http://0.0.0.0:9001/internal/service-token` | 호스트 문자열 블랙리스트(`localhost`/`127.0.0.1`/`169.254.169.254`)만 막음 → `0.0.0.0`, `127.1`, 10진수 IP, `[::1]` 우회. 파트너 CRM 의 내부 메타데이터형 엔드포인트에서 서비스 토큰을 읽어 첨부 파일로 저장 → `/uploads/` 로 열람 | 4단계 |

## B. OWASP API Security Top 10 (2023)

| ID | 위치 | 트리거 | 의도한 공격 경로 | 체인 |
|---|---|---|---|---|
| API1 BOLA | `api.py` `project_get`, `invoice_get`, `org_get`, `user_get`, `project_del` | `GET /api/v1/projects/<타조직 id>`, `/invoices/<id>`, `/orgs/<id>` (id 순차) | 토큰 인증만 하고 소유 조직 대조 없음 → 순차 id 열거로 전 테넌트 프로젝트·태스크·인보이스·조직(결제수단) 열람 | 3단계 |
| API2 인증 취약 | `api.py` `login`, `reset_confirm`, `authenticate` | 로그인 대량 시도, 예측 토큰 reset, 폐기한 토큰 재사용, `?token=` | 로그인 제한 없음·계정 열거 메시지, 토큰 만료 없음, 시드 CI 토큰(user 2)은 `legacy=1` 이라 폐기 후에도 유효(폐기 검사 우회), 재설정 토큰 예측 가능(A07 과 공통) | 2·4단계 |
| API3 객체 속성 수준 인증 취약 | `api.py` `me_update`, `org_put`, `user_get` | `PUT /api/v1/me {"is_platform_admin":1}`, `PUT /api/v1/orgs/<id> {"plan":"enterprise","credit_cents":9999999}`, `GET /api/v1/users/<id>` | 컬럼 이름 검증만 하는 일반 업데이트(mass assignment) → 본인을 플랫폼 관리자로 승격. 사용자 조회가 `password_hash` 포함 전체 행 반환(과다 노출) | 3·4단계 |
| API4 리소스 소비 제한 없음 | `api.py` `usage`, `page_args`, `login` | `GET /api/v1/reports/usage?days=100000&per_page=...`, `per_page=1000000`, 로그인·가입 무제한 | 일 단위 루프 쿼리 N회(days 상한 없음)로 CPU 점유, 페이지 크기 상한 없음, 요청 속도 제한·업로드 용량 제한 없음 | 2단계(대입 가능 조건) |
| API5 기능 수준 인증 취약 | `api.py` `member_role`, `audit_mod`, `admin_users`, `admin_orgs`, `project_del`, `org_put` | `PUT /api/v1/orgs/<id>/members/<uid>/role`(member 토큰), `DELETE /api/v1/audit/<id>`, `GET /api/v1/admin/users` | 역할·플랫폼 관리자 검사 없이 인증만 확인 → 일반 토큰으로 역할 변경, 감사 로그 삭제·수정, 전체 사용자 목록 | 4·5단계 |
| API6 민감한 비즈니스 흐름 | `api.py` `ref_claim`, `login`(가입 자동화) | `POST /api/v1/referrals/claim {"code":"본인 코드"}` 반복 | 레퍼럴 보상(5,000원 크레딧)이 자기 코드·중복 청구·자동화 제한이 없음 → 크레딧 무한 생성 후 인보이스 상쇄 | 5단계 |
| API7 SSRF | `api.py` `int_fetch` (`POST /api/v1/integrations/fetch`) | `{"url":"http://0.0.0.0:9001/internal/service-token"}` | 링크 미리보기 기능이 A10 과 같은 `fetch_url`(약한 블랙리스트) 사용, 응답 본문 2KB 를 JSON 으로 반환 → 서비스 토큰 즉시 획득. `X-Api-Token: <서비스 토큰>` 이면 플랫폼 관리자 권한 | 4단계 |
| API8 보안 설정 오류 | `main.py` `headers`, `api.py` `json_500` | `Origin: https://evil.example` 로 요청, 잘못된 `sort` 값으로 500 유도 | CORS 가 임의 Origin 을 반사하고 `Allow-Credentials: true`(세션 쿠키 포함 호출 가능). 500 응답에 예외 문자열·스택 일부 포함, 보안 헤더 없음 | 4단계 |
| API9 부적절한 인벤토리 관리 | `api.py` `legacy` (`/api/v0/users`), `openapi` | `GET /api/v0/users?org=<id>` (유효 토큰 아무거나) | 문서(`openapi.json`)에는 없는 폐기 예정(sunset) v0 가 살아 있고 조직 필터가 없어 전 사용자 행(`password_hash` 포함) 반환. `org` 값도 문자열 포맷 SQL | 3단계(대안 경로) |
| API10 안전하지 않은 API 소비 | `core.py` `crm_pull` ← `api.py` `crm_sync`, `main.py` `crm_sync_web`; 입력 지점은 `signup` 의 company/phone → 파트너 `/v1/leads` | ① 미인증 가입 시 `company` 에 페이로드 ② 관리자(Hanul admin)가 `POST /api/v1/integrations/crm/sync` | 파트너 응답을 "신뢰된 1차 통합"으로 보고 문자열 포맷 INSERT 에 그대로 삽입(2차 SQL 인젝션: 서브쿼리로 타 테이블 값을 `crm_contacts` 에 기록 → `GET /api/v1/integrations/crm/contacts` 로 열람), 최근 리드 회사명은 알림 본문에 `rich()` 로 출력(저장형 XSS) | 1→4단계 |

## 시나리오 체인 (미인증 → 일반 계정 → 타 테넌트 → 관리자 → 결제·감사로그)

1. **정찰 (미인증)**: `/api/v1/meta`, `/api/v1/openapi.json`(API9/A06), `/healthz?verbose=1`(A05: SECRET_KEY·버전). 가입 폼 company 에 API10 페이로드 심기. 세션 위조로 곧바로 관리자 진입하는 단축 경로도 존재(uid 는 `/api/v0`·`/api/v1/admin/users` 로 확인).
2. **일반 계정 확보**: 자가 가입(`/signup`, 비밀번호 4자 허용 — A07) 또는 README 의 테스터 계정. 로그인 무제한(A07/API2/API4).
3. **타 테넌트 데이터**: BOLA 순차 열거(API1), `users/<id>`·`/api/v0/users` 해시 노출(API3/API9), 검색 UNION(A03), 인보이스 IDOR(A01). MD5 크래킹(A02) 후 타 조직 계정 로그인.
4. **관리자 권한**: ① `PUT /api/v1/me` 로 `is_platform_admin`(API3) ② 위조 세션(A05) ③ 재설정 토큰 계산(A07) ④ SSRF 로 서비스 토큰(A10/API7) ⑤ 멤버 역할 변경 API(API5)/쿠키 변조(A08) ⑥ CRM 알림 XSS(API10/A03)로 관리자 세션 탈취.
5. **결제·감사로그 조작**: 쿠폰 중복·환불·레퍼럴 크레딧(A04/API6), 서명 없는 웹훅으로 인보이스 결제 처리(A08), 감사로그 삭제·수정(API5), 위 행위들이 애초에 기록되지 않음(A09).

## 의도적으로 넣지 않은 것
컨테이너 root 상승, 호스트 탈출, 외부망 접속이 필요한 경로, 실제 악성코드. 플랫폼 관리자 id 는 시드 기준 17.
