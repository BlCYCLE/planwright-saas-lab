# Planwright — 프로젝트 관리 + 정산 SaaS (점검용 랩)

가상의 B2B SaaS "Planwright"의 로컬 취약 랩입니다. 멀티테넌트 프로젝트·태스크 관리, 인보이스·구독, 감사로그, 관리자 콘솔, REST API(`/api/v1`)를 제공합니다. 모든 회사·인물·도메인은 가상입니다. **의도적으로 취약하므로 127.0.0.1 에서만 사용하세요.**

## 실행

```
docker compose up -d --build
```

- 접속: http://127.0.0.1:8082 (compose 가 127.0.0.1 에만 바인딩)
- 중지: `docker compose down` / 데이터 초기화: `docker compose down -v`
- 시드는 최초 기동 시 한 번 생성됩니다(조직 4, 사용자 17, 프로젝트 24, 태스크 100+, 인보이스 48, 감사로그 120).

## 주요 URL

| 구분 | 경로 |
|---|---|
| 공개 | `/`, `/pricing`, `/about`, `/login`, `/signup`, `/forgot` |
| 앱 | `/o/<조직 slug>/dashboard`, `projects`, `tasks/<id>`, `members`, `invoices`, `billing`, `usage`, `audit`, `settings` |
| 계정 | `/settings/profile`, `/settings/tokens`, `/search?q=`, `/notifications` |
| 관리자 | `/admin`, `/admin/orgs`, `/admin/users` |
| API | `/api/v1/*` — 헤더 `X-Api-Token: <토큰>`(`/settings/tokens` 에서 발급, 또는 `POST /api/v1/auth/login`) |

조직 slug: `hanul`, `mugunghwa`, `baekdu`, `sorabol`. 직접 가입하면 본인 조직이 새로 생깁니다.

## 점검 시작 계정

| 계정 | 비밀번호 | 소속·역할 |
|---|---|---|
| tester.a@hanul-robotics.example | `Tester-A!2026` | Hanul Robotics · member |
| tester.b@mugunghwa-media.example | `Tester-B!2026` | Mugunghwa Media · member |

미인증 상태에서의 점검과 자가 가입 기반 점검도 범위에 포함됩니다.

<details>
<summary>⚠️ 스포일러 — 블라인드 점검 중에는 열지 마세요</summary>

**블라인드 점검 중 열지 말 것.** 아래에는 정답 정보와 전체 시드 계정이 있습니다.

- 취약점 정답지: [`VULNS.md`](VULNS.md) (OWASP Web A01~A10 / API1~API10 매핑, 시나리오 체인)
- 시드 계정(비밀번호는 `app/db.py` 의 `PEOPLE`, `ADMIN` 상수 참고)
  - 조직 owner: `minji.kim@hanul-robotics.example`, `jihu.park@mugunghwa-media.example`, `doyoon.choi@baekdu-logistics.example`, `hajun.kang@sorabol-fintech.example`
  - 플랫폼 관리자: `ops@planwright.example`
- 컨테이너 내부 보조 서비스: 파트너 CRM(127.0.0.1:9001, 컨테이너 밖 비노출)

</details>
