# 사내 장비 원격 제어 웹 시스템 — 스타터 킷

회사 직원이 웹으로 접속해 원격 서비스 장비에 명령을 내리는 시스템의 초기 골격입니다.
장비 쪽 명령 수신 서버는 별도 개발(이번 스코프 밖)이며, 이 저장소는 **웹 프론트/백엔드**만 담당합니다.

## 기술 스택

- 프론트엔드: Next.js(App Router) + TypeScript + Tailwind CSS + shadcn/ui
- 백엔드: Python FastAPI(async)
- DB: PostgreSQL + SQLAlchemy 2.0(async) + Alembic
- 리버스프록시: Caddy (자동 HTTPS)
- 인증: 비밀번호(Argon2id) + 자체 TOTP(Google Authenticator 호환) + 서버 세션(Postgres)
- 장비 통신: httpx + tenacity(제한적 재시도) + 장비별 Bearer API Key

## 아키텍처

```
브라우저 --HTTPS--> [포트포워딩] --> Caddy(호스트에 유일하게 노출, 자동 TLS)
                                       ├─ /api/* → backend(FastAPI, internal network only)
                                       └─ 그 외  → frontend(Next.js, internal network only)
backend --internal--> Postgres (호스트 포트 노출 없음)
backend --REST/HTTPS(Bearer API Key)--> 장비 서버 (스코프 밖)
```

Caddy 컨테이너만 호스트에 포트를 노출합니다. backend/frontend/db는 Docker internal 네트워크
안에서만 통신합니다.

## 로컬 실행

1. 환경 변수 파일 준비

   ```bash
   cp .env.example .env
   ```

   `.env`에서 `APP_ENCRYPTION_KEY`를 생성해 채웁니다.

   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

   로컬 개발 시 `DOMAIN=localhost`로 두면 Caddy가 자체 서명 인증서로 자동 HTTPS를 처리합니다.

2. 컨테이너 기동 (로컬 개발용 override 포함)

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.override.yml up --build
   ```

3. DB 마이그레이션

   ```bash
   docker compose exec backend alembic upgrade head
   ```

4. 최초 관리자 계정 생성

   ```bash
   docker compose exec backend python -m app.cli.create_admin
   ```

   출력된 아이디/임시 비밀번호를 안전하게 보관하세요(콘솔 출력은 재확인이 불가능합니다).

## 로그인 플로우 테스트

1. `https://localhost` 접속 (자체 서명 인증서 경고는 로컬 개발 환경에서 정상입니다)
2. 위에서 생성한 아이디/임시 비밀번호로 로그인 → `/setup-account`로 자동 이동
3. 새 비밀번호 설정(12자 이상) → TOTP QR 코드 표시 → Google Authenticator로 스캔
4. 앱에 표시된 6자리 코드 입력 → 백업 코드 목록 표시(1회만 노출, 안전하게 보관) → `/devices`로 이동
5. 로그아웃 후 재로그인 → 이번에는 비밀번호 확인 후 `/login/totp`에서 TOTP 코드 입력 단계로 전환되는지 확인

### 실패 시나리오 확인

- 잘못된 비밀번호 5회 연속 입력 → 계정 잠금(15분) 메시지 확인
- DB의 `audit_logs` 테이블에서 로그인 시도/장비 명령 기록 확인:

  ```bash
  docker compose exec db psql -U app -d app -c "select action_type, result_status, actor_username_snapshot, created_at from audit_logs order by created_at desc limit 20;"
  ```

### 네트워크 노출 확인

```bash
docker compose ps
```

`caddy`만 호스트 포트(80/443)에 매핑되어 있고 `backend`/`frontend`/`db`는 포트 매핑이 없는지 확인합니다.

```bash
curl -I https://localhost --insecure
```

`Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options` 등 보안 헤더가
응답에 포함되는지 확인합니다.

## 계정/장비 관리

- 신규 직원 계정 발급, 계정 잠금 해제, TOTP 리셋, 세션 강제 revoke는 관리자 계정으로 로그인 후
  `/admin/users` 화면 및 `POST /api/admin/users/{id}/unlock`, `/reset-totp`, `/revoke-sessions` API로 수행합니다.
- 장비 등록과 직원별 접근 권한(`device_access`)은 현재 DB에 직접 seed하는 것을 전제로 합니다.
  운영 단계에서 관리자 UI로 확장할 수 있도록 `Device`/`DeviceAccess` 모델과 RBAC 의존성
  (`app/api/deps.py`)이 이미 분리되어 있습니다.

## 보안 체크리스트

- [x] 회원가입 없음 — 관리자 CLI/API로만 계정 발급
- [x] 비밀번호 Argon2id 해시, 최초 로그인 시 강제 변경
- [x] TOTP(Google Authenticator) 필수, 시크릿은 Fernet 암호화 저장, 백업 코드 제공
- [x] 세션은 서버 측 Postgres 테이블 관리 (SHA-256 해시 저장, 즉시 revoke 가능)
- [x] 쿠키 `HttpOnly; Secure; SameSite=Strict`
- [x] Double-submit CSRF 토큰(상태 변경 요청)
- [x] 로그인/TOTP 검증 rate limit + 계정 잠금
- [x] 모든 로그인 시도·장비 명령이 `audit_logs`에 기록(행위자/대상장비/명령/결과/IP)
- [x] RBAC(admin/operator) + 장비별 ACL
- [x] 장비 서버 호출은 HTTPS + Bearer API Key(암호화 저장), 제한적 재시도(비멱등 명령 보호)
- [x] backend/db/frontend는 호스트에 직접 노출되지 않음, Caddy만 인터넷과 접점
- [x] HSTS/CSP/X-Frame-Options 등 보안 헤더 전역 적용

## Phase 2 권장 옵션 (선택)

현재 배포 방식(사내 서버 포트포워딩 + 리버스프록시)의 리스크를 낮추는 추가 보완책입니다.
필수는 아니지만 운영 전 검토를 권장합니다.

- **Cloudflare 프록시**: 도메인을 Cloudflare로 프록시하면 origin IP가 숨겨지고 무료 WAF/DDoS
  방어 혜택을 받습니다. 방화벽 인바운드를 Cloudflare IP 대역만 허용하도록 제한하면 효과가 큽니다.
- **Caddy DNS-01 챌린지**: Cloudflare API 토큰으로 DNS-01 인증서 발급을 사용하면 80번 포트를
  아예 열지 않고도(443만 포워딩) 인증서 발급/갱신이 가능합니다.
- **지역(Geo) 차단**: 해외 접속이 필요 없다면 Cloudflare에서 국가 단위 접근 제한을 추가합니다.
- **Cloudflare Access(Zero Trust)**: 앱 TOTP와 별개로 프록시 단에서 한 번 더 인증 계층을 추가할
  수 있습니다(도입 비용 있음).
- **Cloudflare Tunnel**: 인바운드 포트를 아예 열지 않는 대안입니다. 방화벽 정책 변경이 가능하다면
  포트포워딩보다 근본적으로 안전합니다.
- 호스트 OS 자동 보안 업데이트, Docker 베이스 이미지 정기 갱신, `db_data` 정기 백업(pg_dump).

## 저장소 구조

```
mission10/
├── frontend/            Next.js App Router
├── backend/
│   ├── app/
│   │   ├── core/         보안 유틸(해시/세션토큰/암복호화), 미들웨어, rate limit
│   │   ├── models/        SQLAlchemy 모델(User/Session/Device/DeviceAccess/AuditLog)
│   │   ├── api/           라우터(auth/devices/admin_users) + RBAC 의존성
│   │   ├── services/      TOTP, 장비 통신 클라이언트, 감사로그
│   │   └── cli/            최초 관리자 부트스트랩
│   └── alembic/            DB 마이그레이션
├── infra/caddy/Caddyfile
├── docker-compose.yml
└── docker-compose.override.yml   (로컬 전용)
```
