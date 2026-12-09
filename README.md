# TokenFest

**A centralized LLM API gateway | CS5010 · Fall 2026 · Group 4**

TokenFest is a self-hosted gateway for LLM APIs, built for small teams that share one company account at OpenAI, Anthropic or DeepSeek. Today the whole team usually shares one API key, so nobody knows who spent what until the bill comes, and one runaway script can use up the month's budget. With TokenFest, each member gets their own TokenFest key, and apps and AI tools only change their base URL. The gateway forwards each request to the right provider, switches to a backup provider when one fails, records the tokens and cost of every request, enforces a monthly budget and rate limit per key, and alerts the team before a budget runs out. Admins see where the money goes on a dashboard; members see their own usage.

## Team

| Member | GitHub Username | Role |
|---|---|---|
| Phoebe L | [@llzppzl](https://github.com/llzppzl) | Gateway core (proxy, routing, providers), project setup, integration |
| Xiaohan Wang | [@vickyzz0512](https://github.com/vickyzz0512) | Backend services (keys, auth, limits, usage, alerts, stats, export) and backend unit tests |
| Mingzhu Wan | [@Mingzhu666](https://github.com/Mingzhu666) | Frontend dashboard, Docker deployment, frontend tests |

## Repository Structure

The layout follows the architecture in our Phase 1 SRS ([docs/SRS.docx](docs/SRS.docx), [docs/architecture.md](docs/architecture.md)): a Spring Boot gateway, a React dashboard and a PostgreSQL database. The backend is split by feature, and inside each feature into controller (HTTP), service (business logic) and repository (data access) classes.

```

TokenFest-team/
  backend/                           Spring Boot 4 gateway (Java 21, Maven)
    src/main/java/com/tokenfest/gateway/
      proxy/        OpenAI/Anthropic endpoints, routing, fallback, upstream client, SSE streaming
      provider/     provider management API and cached provider catalog
      keys/         member API keys (create, check, regenerate)
      auth/         JWT login, security rules, login throttling
      limits/       monthly budget and rate limit checks
      usage/        token and cost calculation, background usage writer
      alerts/       budget alerts by webhook and email
      stats/        dashboard numbers and request log
      export/       CSV export
      settings/     settings stored in the database
      user/         API for team members (own data only)
      maintenance/  nightly cleanup of old request logs
      crypto/       AES-GCM encryption of provider keys
      domain/       JPA entities
      repository/   Spring Data repositories
      config/, web/ app settings, shared error handling
    src/main/resources/
      application*.yml               settings (default, H2, Docker profiles)
      db/migration/                  Flyway database schema
    src/test/java/                   JUnit 5 unit and integration tests
  frontend/                          React + TypeScript dashboard (Vite, Tailwind CSS)
    src/pages/                       Login, Overview, Requests, Providers, Keys, Settings, member dashboard
    src/components/                  layout, charts, export button, UI components
    src/api.ts, src/types.ts         API client and shared types
    src/                             Vitest utility and page tests
  docs/                              SRS, architecture, API, database, deployment, user guide, wireframes
  screenshots/                       Screenshots of the TokenFest web interface
    login.png                        Login page
    overview.png                     Admin dashboard overview
    requests.png                     API request monitoring
    providers.png                    Provider management
    keys.png                         API key management
    settings.png                     Application settings
    demo-first-request.png           First successful gateway request
    demo-overview.png                Dashboard with 21 successful requests and usage statistics
    demo-requests.png                Request logs with tokens, costs, latency and status
    demo-providers.png               Configured local mock LLM provider
    demo-keys.png                    Team member API key with budget and rate limit
  scripts/mock_llm.py                Local demo provider
  .github/workflows/ci.yml           Backend and frontend CI
  docker-compose.yml                 full stack: PostgreSQL + backend + dashboard (nginx)
```

## Setup and Run

### Local development (recommended for the demo)

Prerequisites: Git, JDK 21, Node.js 24.15+ within the 24.x series, npm, Python 3, OpenSSL and curl. Maven is supplied by the wrapper. Initial dependency installation requires internet access. Commands below use a macOS/Linux shell. No paid provider key or Docker is required for this demo.

```bash
git clone https://github.com/llzppzl/TokenFest-team.git
cd TokenFest-team
```

**Terminal 1 — backend** (from repository root):

```bash
mkdir -p "$HOME/.tokenfest-demo"
if [ ! -s "$HOME/.tokenfest-demo/encryption.key" ]; then
  (umask 077; openssl rand -base64 32 > "$HOME/.tokenfest-demo/encryption.key")
fi
export TOKENFEST_ENCRYPTION_KEY="$(cat "$HOME/.tokenfest-demo/encryption.key")"
export TOKENFEST_ADMIN_USERNAME=admin
export TOKENFEST_ADMIN_PASSWORD=TokenFestLocalDemo2026
cd backend
chmod +x mvnw
./mvnw spring-boot:run -Dspring-boot.run.profiles=h2
```

Wait for startup. H2 data persists under `backend/data/`. The password is for local demonstration only and initializes the first admin account; existing accounts retain their password. Keep the encryption key between runs. Do not expose this setup publicly.

**Terminal 2 — frontend** (open a new terminal in the repository root):

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173 and log in as `admin` with the password above. The backend health endpoint is http://localhost:8080/actuator/health.

**Terminal 3 — mock provider** (from repository root):

```bash
python3 scripts/mock_llm.py
```

This mock returns deterministic non-streaming chat completions and model listings only. It does not call a real LLM.

### Demonstrate the primary use case

1. In **Providers**, add an enabled OpenAI-compatible provider named `qa-mock` with base URL `http://127.0.0.1:8001/v1`, API key `mock-demo-key`, priority `1`, and model `gpt-4o`. Set input/output prices to 2.50/10.00 USD per million tokens. Save and test the connection.
2. In **Keys**, create an enabled key named `Demo Developer`, monthly budget `0.01` USD, rate limit `5` requests/minute. Copy the generated key (shown once).
3. In a fourth terminal, enter the key when prompted, then send six requests using the commands below. Use a fresh key and do not send other requests first.

```bash
read -rs TOKENFEST_KEY
# Paste the generated key and press Enter.
for i in 1 2 3 4 5 6; do
  echo "Request $i"
  curl -sS --max-time 10 -w '\nHTTP %{http_code}\n' \
    http://localhost:8080/v1/chat/completions \
    -H "Authorization: Bearer $TOKENFEST_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"model":"gpt-4o","messages":[{"role":"user","content":"Hello, TokenFest!"}]}'
done
```

Expected: five HTTP 200 responses and one HTTP 429 if all requests occur within the rate-limit window. Each successful mock request reports 100 input and 20 output tokens, costing $0.00045 at the configured prices. Refresh **Overview** and **Requests** after usage recording completes. Open a private browser window and log in as a team member using the same key to view personal usage and export CSV. Disable the demo key after use.

For real providers, configure your own credentials and model prices instead; never commit keys. OpenAI-compatible base URLs include `/v1`; Anthropic base URLs omit `/v1`.

### Docker Compose (alternative deployment)

From repository root, with Docker running:

```bash
cp .env.example .env
```

Edit `.env` to set `TOKENFEST_ENCRYPTION_KEY` (generate with `openssl rand -base64 32`), `TOKENFEST_ADMIN_PASSWORD`, and a database password. Then:

```bash
docker compose up -d --build
docker compose logs -f backend
```

Open http://localhost:8080. Stop with `docker compose down`. The local mock instructions above apply to the non-Docker setup; a container cannot reach the host mock through its own loopback address. See [deployment guide](docs/deployment.md) for configuration, SMTP, HTTPS and backups. Docker deployment was not revalidated during final QA.

## Architecture and Design Patterns

![System architecture](docs/architecture.png)

The React dashboard calls `/api`; SDKs call `/v1`. The gateway checks credentials and limits, selects a matching provider, forwards requests and records usage for reporting and alerts. PostgreSQL is the primary database; H2 is available for local development. See [architecture](docs/architecture.md) and [API documentation](docs/api.md).

| Pattern / principle | Implementation | Rationale |
|---|---|---|
| Proxy (gateway pattern) | `proxy/ProxyController`, `ProxyService`, `UpstreamClient` | Centralizes access control, forwarding and usage accounting without exposing upstream credentials. |
| Repository pattern | `repository/ApiKeyRepository`, `ProviderRepository`, `RequestLogRepository` | Separates persistence from business logic through Spring Data JPA. |
| Dependency injection | Constructor-injected collaborators in `ProxyService` and `ProviderRouter` | Makes dependencies explicit and supports isolated testing. |
| Separation of concerns / SRP | `ProviderRouter`, `LimitChecker`, `CostCalculator`, `AlertNotifier` | Keeps routing, limits, pricing and notification responsibilities separate. |
| Component-based design | `frontend/src/pages`, `frontend/src/components` | Separates dashboard workflows and reusable UI elements. |
| Resilience / fallback | `ProviderHealth`, `ProviderRouter`, `ProxyService` | Tries eligible backup providers and deprioritizes unhealthy ones; not a full distributed circuit breaker. |

## Scope and Design Changes Since Phase 1

The Phase 1 SRS defines eleven functional requirements. The core scope remains intact; the following are implementation refinements and validation gaps rather than claims that new requirements were removed.

| Original plan | Final outcome | Rationale / trade-off |
|---|---|---|
| PostgreSQL primary database | PostgreSQL retained; H2 local profile added | Easier local setup without Docker; H2 does not replace PostgreSQL validation. |
| Model routing and automatic fallback | Same-format, model-aware priority routing with health cooldown | Preserves API compatibility and reduces repeated delays from failing providers. |
| Provider integration and billing validation | Mock-based validation; live provider trial and billing comparison not completed | Reproducible, cost-free tests; actual provider behavior and billing accuracy remain unverified. |
| User acceptance and performance testing | Internal workflow validation and load tests; external UAT deferred | Final QA focused on repeatable core workflows; external feedback and stable performance still need validation. |
| Local or cloud deployment | Local self-hosted demonstration; Docker configuration retained | No public hosting required for the core workflow. |

The reasons above describe engineering trade-offs evident from the implementation; the team should confirm historical decision rationale. Format conversion, Gemini/Bedrock, multiple gateway instances, payments and mobile apps were already out of scope in the SRS.

## Final Functional Requirements

| Functional Requirement (from Phase 1) | Status | Notes |
|---|---|---|
| FR1: Admin login to the dashboard | Complete | JWT login; 10 attempts per minute per address |
| FR2: Add and manage providers | Complete | API key (encrypted), base URL, models and prices; connection test |
| FR3: Create and manage member API keys with budget and rate limit | Complete | Key shown once, only a SHA-256 hash is stored; regenerate and disable |
| FR4: Forward OpenAI- and Anthropic-format requests, including streaming | Complete | `/v1/chat/completions`, `/v1/responses`, `/v1/embeddings`, `/v1/models`, `/v1/messages` |
| FR5: Fall back to another provider when one fails | Complete | On 408, 429, 5xx, timeouts and connection errors; after three consecutive failures, providers move to the end of the routing order for 30 s |
| FR6: Block requests over the rate limit or budget | Complete | Returns 429; budget is checked before forwarding (concurrent requests may overshoot) |
| FR7: Record tokens, cost and latency for each request | Complete | Includes Anthropic prompt-cache prices; streams that end early are estimated |
| FR8: Alerts at 50%, 80% and 100% of a budget | Complete | Webhook (Slack) and email; each alert is sent once per key and month |
| FR9: Usage charts and request log on the dashboard | Complete | Cost by key, model or provider; request log with bodies |
| FR10: Members see only their own usage | Complete | Member dashboard; members log in with their TokenFest key |
| FR11: Export monthly usage as CSV | Complete | Admin and member export |

**Primary workflow:** an admin logs in, adds a provider with its models and prices, and creates a key for a team member. The member points the OpenAI SDK (or Claude Code) at `http://localhost:8080/v1` with that key and sends a chat request. The gateway checks the key, budget and rate limit, forwards the request to the provider, returns the answer, and the request appears in the dashboard's request log with its tokens and cost. The local demo uses H2 and a mock provider. Complete means implemented, not independently validated against every live provider.

## Testing and Quality Assurance

Final Phase 4 QA reported 55 documented cases (52 passed, 3 failed), including functional and non-functional checks. Separately, 163 automated tests were reported: 130 backend (128 passed, 2 skipped locally), 17 frontend and 16 SDK end-to-end checks. Backend line/branch coverage was 93.7%/77.5%. These are reported QA results, not a fresh run of this checkout. SDK/load-test harnesses are not included in this repository snapshot.

### Run repository tests

From the repository root, run each command in its own shell or subshell:

```bash
(cd backend && ./mvnw -B verify)
(cd frontend && npm ci && npm run lint && npm test && npm run build)
```

Docker is needed for the PostgreSQL Testcontainers tests. Without Docker those tests may be skipped. JaCoCo reports are under `backend/target/site/jacoco/`; the Maven build enforces 70% line coverage. The CI workflow additionally checks that the PostgreSQL tests were not skipped.

### Continuous integration

[GitHub Actions CI](.github/workflows/ci.yml) runs on pushes and pull requests targeting `main`. Backend: Java 21, Maven verify, PostgreSQL test checks and coverage artifact. Frontend: Node 24, npm ci, lint, Vitest and production build. PR #66 fixes shared repository-test state; the team reported both CI jobs passing after the fix.

### Performance and limitations

The reported best load-test run at 50 concurrent users achieved 18 ms p95 gateway overhead, but another run reached 59 ms; the SRS target of under 50 ms is not consistently established. The initial run also encountered shared-key concurrency limits. Real-provider billing accuracy, real SMTP delivery and external UAT remain unverified.

- Rate limits, spending and provider health use single-instance in-memory state.
- Concurrent requests may exceed the budget slightly because checks occur before forwarding.
- A stream cannot fail over after a partial response has already been delivered.
- Some rejected requests lack complete model metadata; pricing is configured manually.
- Request/response body logging is enabled by default; disable with `TOKENFEST_LOG_BODIES=false` for sensitive workloads.

Future work: repeat load tests in an isolated environment, validate real providers and billing, conduct external UAT, and consider distributed limits and atomic budget enforcement.

## Team Contributions by Phase

| Member | Phase 2 — implementation | Phase 3 — feature completion and tests | Phase 4/5 — QA and delivery |
|---|---|---|---|
| Phoebe L (@llzppzl) | Gateway proxy, routing, providers, encryption, project setup and integration | Shared integration test setup; both API formats; streaming, fallback, resilience, SSE, encryption and provider/config/info tests; coverage setup | Shared test table list for PR #66; SDK and performance QA contributions reported by team |
| Xiaohan Wang (@vickyzz0512) | Backend services, database schema and initial unit tests | Auth/security, keys, limits, alerts, email, stats, CSV, member API, settings, cleanup, repository and integration tests; JaCoCo 70% gate | Repository test isolation fix in PR #66; backend QA |
| Mingzhu Wan (@Mingzhu666) | React dashboard, API integration, Docker/nginx, user/deployment guides, wireframes and initial Vitest tests | Frontend test environment, login/key/provider/chart tests, Modal ref fix, GitHub Actions CI; backend PR integration | Verified CI and merged PR #66; local end-to-end demo setup and backup video preparation |

Phase 3 entries are based on the November 18–19 commit history; final QA and demo activities include work outside Git.

## Screenshots and Documentation

![Login](screenshots/login.png)

![Dashboard](screenshots/demo-overview.png)

[Provider configuration](screenshots/demo-providers.png) · [API keys](screenshots/demo-keys.png) · [Request log](screenshots/demo-requests.png) · [First request](screenshots/demo-first-request.png)

[Phase 1 SRS](docs/SRS.docx) · [Architecture](docs/architecture.md) · [API](docs/api.md) · [Database](docs/database.md) · [Deployment](docs/deployment.md) · [User guide](docs/user-guide.md) · [Wireframes](docs/wireframes.md)

## Final Demo and Release

The final demonstration is local and uses the mock provider. The backup recording and presentation are submitted with the course materials. See the [repository releases](https://github.com/llzppzl/TokenFest-team/releases) for the final tagged version once published.
