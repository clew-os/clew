<!--
SPDX-FileCopyrightText: The Clew Authors
SPDX-License-Identifier: Apache-2.0
-->

# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

Fixes and additions after the v1.0.3 submission, found by walking the whole demo in the app.

### Fixed
- Numbers read the Vietnamese way: "10,4 kg" and "82 °C" instead of "10.400 kg" and "82.0 °C"
  (which read as thousands). The Mẫu 2 PDF says "Bữa trưa" and counts a broth in kg.
- A truck can no longer carry more portions than the batch has left (`P3_PORTIONS_EXCEEDED`); the
  add form shows and pre-fills what is left.
- Only intermediates (e.g. the broth) can go into another batch (`P2_INPUT_NOT_INTERMEDIATE`);
  before, 5000 kg could be taken from a batch of rice.
- Mẫu 3 with "Đúng thực đơn" or "Cảm quan đạt" unticked no longer counts as done
  (`P3_FORM3_FAILED`); the latest check decides and can be recorded again.
- A delivery that fails the sensory check is refused (`P1_SENSORY_FAILED`).
- Receipt, lot and complaint codes use Vietnam time instead of UTC.
- Held trucks no longer offer "Thêm mẻ lên xe" or "Ghi Mẫu 3", which the server always refused.
- Finishing a batch needs more than 0 portions or kg. Starting a batch, creating a truck and storing
  a sample now say which code was created.
- Trace: the portions count, now "suất đã rời bếp", counts only trucks that left (it counted held ones too), disposed
  trucks are no longer counted as held, and statuses are in Vietnamese.
- Customer portal: a held truck reads "Không giao - đang giữ tại bếp" and a disposed one
  "Không giao - đã hủy tại bếp" on every page, so nobody waits for food that will not come.
- The same complaints can no longer end up in two incidents (`COMPLAINT_NOT_OPEN`).
- Complaint photos are shown (incident page, complaint list, portal); before they were stored but
  never displayed.
- Dates in Vietnamese text use DD/MM/YYYY; "Soạn lại bản nháp" asks before replacing an edited draft.

### Added
- Cooking: "Gỡ" removes a wrong input line from a batch that is still cooking (not when anything
  upstream is locked), and "Hủy mẻ (bắt đầu nhầm)" cancels a batch with no inputs. Both audited.
  New API: `DELETE /batches/{id}/inputs/{input_id}`, `POST /batches/{id}/cancel`.
- Incidents: open one from a single complaint ("Mở sự cố" on the complaint row), attach new
  complaints to an open incident instead of opening another (`POST /incidents/{id}/complaints`),
  and see suspect batches from the incident's own complaints at any time
  (`GET /incidents/{id}/suspects`), not only within the 48 h cluster window.
- Locking suspects asks for confirmation and says that locks lift only by a two-person close.
- The approver can reject a close request with a note ("Từ chối").
- Local AI, always a draft a person checks, and everything works without the model:
  - "AI điền sẵn": paste a school's message (Zalo, phone notes) to pre-fill the complaint form;
    every value is checked against real delivery points, dates and meals, the original text is kept
    as the description (`POST /complaints/parse-text`, `AI_UNAVAILABLE` without the model);
  - "Lời nhắn gửi từng khách hàng": one message per notified delivery point, written from that
    customer's own notice: which meals, dishes and portions, delivered (the kitchen will recall them)
    or held at the kitchen (not delivered), and what to do in each case, worded for pupils or workers.
    QA drafts (one point or all, two at a time), then reads, edits and approves each message (no bulk
    approval); the customer sees the approved text under its own notice as "Lời nhắn từ bếp"
    (migrations 0008, 0009). The model's text is used only if each meal has its own part, opened by
    "<meal> ngày <date>", with every "<n> suất <dish>" of that meal and the right action (recalled or
    held, not both), and no other count, code or number in words; names of the customer and dishes
    do not count as number words. Text naming another customer (whole words, in any case; a longer
    name that contains this customer's own still counts) is refused. QA approves the exact text on
    screen (`409` if it was re-drafted meanwhile), and the audit chain keeps each approved text. Each
    text is tied to the notice content it was written for: when a further lock changes a notice, the
    old text leaves the portal by itself; an edit begun before the change is refused (`409`), one
    begun after it is current at once;
  - "Tóm tắt ca": the day's figures from the database for the director, plus "Việc còn mở" (open
    items right now): open incidents and where each is stuck, notices not yet acknowledged, held
    trucks not yet disposed, open cold-chain alerts, complaints not yet in an incident
    (`GET /reports/open-items`). No model here: a paragraph could only restate the table.
  In the API, at most two of these model calls run at once (a busy model counts as absent), and no
  request holds a database connection while it waits for the model. The report draft keeps its own
  call in the worker, outside that limit.
  The API service now also reaches Ollama (`LLM_*` settings in compose).

### Changed
- An incident can only be closed after its report is approved (`P5_REPORT_NOT_APPROVED`); the close
  card sits below the report card, and the report states the time it describes. The approval is
  withdrawn when more suspects are locked, more complaints are attached or the close is rejected,
  so QA can act on the approver's note and the closed incident matches its report.
- Mẫu 3 is recorded under the same lock as dispatch, and refused on held trucks and trucks that left.
- Attaching a complaint needs an incident picked from the list; there is no default any more.
- Customers' complaint photos, which may show children, are visible inside the company only to
  `cskh`, `qa` and `approver`; the kitchen, drivers, procurement and the director see the complaint
  without them.
- `make demo-preflight` keeps the laptop awake for 3 hours (it stopped when the script ended).

## [1.0.3] - 2026-12-06

Clearer wording in the web app, setup steps for Windows, and fixes found by walking a whole
kitchen day in the app: a lot or a broth batch can no longer give more than is left of it, and a
batch put on a truck by mistake can be taken off again.

### Fixed
- Customer portal: a held shipment now reads "Tạm giữ tại bếp - chưa giao" instead of "Giữ lại -
  chưa sử dụng", which read as if the school had the food. The acknowledge button says "Xác nhận
  đã đọc thông báo" instead of "Đã nhận", which read as "food received".
- Incidents: the cluster suggestion says it waits for QA ("Gợi ý - chờ QA xác nhận"); a destroyed
  shipment reads "Đã hủy tại bếp" instead of "Đã giữ lại - đã hủy"; the lock result leads with
  the outcome ("Đã khóa xong (… ms)"); "Đã leo thang giám đốc" is now "Đã báo lên giám đốc".
- Report draft badges match v1.0.2: "AI viết phần tóm tắt và gợi ý - QA phải đọc lại", and
  "Bản nháp từ dữ liệu (không dùng AI)" instead of "Bản nháp mẫu", since "mẫu" already means the
  forms and the retained samples.
- Goods receipt (Nhận hàng): after a successful receipt the result (receipt code, new lots,
  warnings) now replaces the form, and "Nhận lô hàng khác" brings back an empty form. Before, the
  form was cleared silently while the result appeared at the top of the page, out of view.
- Cooking (Chế biến): a batch input can no longer take more from a lot than is left of it
  (received minus what other inputs already used). The API answers `P2_LOT_QTY_EXCEEDED` and the
  red banner shows received, used, left and asked, in kilograms. Before, 10 kg could be taken
  from a 6 kg lot.
- Intermediates (a dish with no serving size, e.g. the broth): the web app counts them in kg
  instead of "suất" when starting, finishing and using a batch. Inputs cannot take more broth than
  is left of the batch (`P2_INTERMEDIATE_QTY_EXCEEDED`), and a broth batch can no longer be put on
  a truck (`P3_DISH_NOT_IN_MENU` when it is added, not only at dispatch).
- Dispatch: the "Thêm mẻ lên xe" list leaves out batches already on that truck. Adding one twice
  used to end in a vague "Không thực hiện được".

### Changed
- One name for a held shipment across the app: "Đang bị giữ".
- "Upstream" is no longer translated as "phía trước"; texts say which ingredients were used.
- Blocking messages name the kitchen step next to the rule ("P3 · Xuất xe" instead of "P3").
- Complaints past their answer deadline show "Quá hạn phản hồi" instead of "Quá hạn SLA"; a
  retained sample shows "Thời gian lưu còn lại" and "Được hủy từ" instead of "Hạn hủy sớm nhất".
- Demo seed: lots hold 30 % more than the seeded batches use (was 10 %), so the walkthrough can
  still cook extra batches under the new lot limit; the broth batch also makes 30 % more than the
  seeded dishes use. Run `make demo-reset` to get the new amounts.

### Added
- Setup steps for Windows (WSL 2 with Docker Desktop) in both READMEs and the deployment guide.
- Dispatch: "Gỡ khỏi xe" takes a batch put on a truck by mistake off again (chef), and
  "Xóa chuyến" deletes an empty truck created by mistake (chef, driver). Both only while the truck
  has not left and is not held: held food is never released. The batch's Mẫu 3 for that truck is
  dropped with it, and both actions are in the audit log. New API: `DELETE /shipments/{id}/items/{batch_id}`
  and `DELETE /shipments/{id}`. A new truck takes the first free code, so it no longer clashes with a truck that still exists.

## [1.0.2] - 2026-12-05

Fixes the optional AI report draft.

### Fixed
- AI report drafts: the default model is now `qwen3:4b-q4_K_M`, the original Qwen3-4B. The
  Ollama tag `qwen3:4b` now resolves to Qwen3-4B-Thinking-2507, which ignores `"think": false`,
  so drafts came out as English reasoning cut off mid-way. An existing `.env` that sets
  `LLM_MODEL=qwen3:4b` keeps the old model until it is changed.
- AI report drafts: the model can no longer change the facts. The counts line of the summary and
  sections 2-4 (what happened, what is locked, what was done) always come from the database; the
  model adds only summary prose and suggested follow-ups, each marked as AI, for QA to check. It
  gets plain Vietnamese statements without customer free text, answers in a fixed JSON shape at
  temperature 0, and an answer naming a lot, batch or shipment code it was not given falls back
  to the template.
- The report template uses Vietnamese labels for meal, status and lock type, says so when there
  are no complaints, locks or affected shipments, and no longer counts destroyed shipments as held.

### Changed
- The license policy and inventory no longer list `CC0-1.0` as OSI-approved; `type-fest`
  (`MIT OR CC0-1.0`) is accepted through MIT.

## [1.0.1] - 2026-12-05

Documentation release; no behaviour change.

### Added
- Vietnamese README (`README.vi.md`), linked from `README.md`; the README links the
  issue tracker and the changelog, and names the forms the kitchen steps follow.

## [1.0.0] - 2026-12-04

Contest submission release (OLP PMNM 2026, DX-OS Open-Core).

### Added
- README: how Clew answers the contest (tier 1, admin UI, space [P] Process, open source)
  and which of the organisers' design principles it builds.
- Cooking screen: "Tải Mẫu 2 (PDF)" on every finished batch (the cooking record with the
  audit anchor in its footer).
- Held shipments are never released: QA records their disposal with a reason
  (`POST /api/v1/shipments/{shipment_id}/dispose`, status `disposed`, audited, migration 0006).
  Food held by an incident is past the 120-minute hold limit by the time the incident closes.
  A disposed shipment can never be dispatched (`P3_SHIPMENT_DISPOSED`); the customer's recall
  notice does not change, so no new acknowledgement is asked.
  The customer portal shows such a shipment as "Đã hủy - không giao" (will not be delivered).

- Tests for recall notice idempotency and the missing-notice reconciler; `make perf` measures
  confirm → lock commit and confirm → every recall notice (results in `docs/performance.md`).
- Integration test: the worker survives Flowable being down for 60 s (marker `outage`).

### Fixed
- A process started late (Flowable was down when the incident opened or the fridge alarm fired)
  now catches up with what already happened: whoever starts it completes the steps the incident
  or alert has passed, so a contained incident or an acknowledged alert is no longer escalated
  to the director. The reconciler no longer races the start event into a second process.
- `scripts/make-release.sh` no longer drops the last line of the oldest CHANGELOG section from the release notes.
- Finishing a batch without inputs (`P2_MISSING_INPUTS`) and approving one's own close request
  (`P5_SAME_PERSON`) are now logged like every other poka-yoke block; a batch with no inputs
  and a low core temperature reports both violations at once.
- License declaration: the Noto Sans fonts are declared as bundled in the repository
  (`services/api/app/pdf_forms/fonts/`); the inventory pins pip-licenses 5.5.5 because our
  parser does not read the 6.x output format, and Python packages whose names use `_` or `.`
  are now matched to the runtime list (`typing_extensions`, `pydantic_core` are runtime).
- Docs: with Colima, clone inside the home directory (the only folder shared with its VM);
  the Keycloak admin console wording (only the account console is disabled at build
  time) and how a new school is added (Keycloak organization plus master data).

## [0.9.0] - 2026-11-22

First tagged release: feature complete for the contest scope.

### Changed
- The project is now called **Clew** (was the working name `metrace`): realm `clew`, clients
  `clew-web`, `clew-cli`, `clew-api`, `clew-test`, CLI command `clew`, database and roles `clew*`,
  compose project and images `clew`, `.env` keys `CLEW_*` (run `make reset` on an old checkout).
- Business routes still never call Flowable; the API now also reads it from the sysadmin endpoints.

### Added
- Tier-1 admin plane (`docs/admin-guide.md`): a second gateway listener `127.0.0.1:9081` that
  routes only the Keycloak admin console of realm `clew` (own admin hostname; the public
  listener denies `/auth/admin/*`, the master realm is routed nowhere); SeaweedFS master and
  filer UIs opt-in for maintenance (`make admin-tools-open`); APISIX Control API on the
  internal network only. Keycloak login and admin events are recorded (30 days).
- Platform role `sysadmin` and demo account `sysadmin-khoa`: reaches `/api/v1/admin/*` only,
  no business data; least-privilege console grants for realm `clew` (no impersonation).
- Clew core admin (`/admin` in the web app, `/api/v1/admin/*`): health of every core service,
  Flowable definitions, instances, tasks, timers and dead-letter retry, outbox backlog and retry,
  gateway routes (plugin names only). Admin retries are written to the audit chain.
- Repository skeleton: Apache-2.0, REUSE metadata, AUTHORS, CI (ruff, reuse lint, gitleaks, unit tests).
- `make init` generates local secrets into `.env`; compose refuses to start without it.
- Keycloak 26.8 (official image) with the account console disabled at build time; the admin
  console is served only on the admin plane (tier-1 admin plane entry above).
- Realm `clew`: roles, clients (web PKCE, CLI device flow, sensor client credentials), customer organizations.
- APISIX standalone gateway: `/auth` allowlist, `/api` JWT verification (JWKS), per-token rate limits.
- API: JWT re-verification, `GET /api/v1/whoami`.
- Flowable 8 REST client: idempotent deploy, idempotent start by business key, external-worker jobs, tasks.
- Compose stack with SeaweedFS (S3), one-shot `migrate` (Alembic + bucket), outbox `worker`, static `web`.
- Common error envelope with reason codes and request id; default-deny routers (internal, portal, sensor)
  enforced by a test that walks every route.
- Tamper-evident audit hash chain with anchor verification; runtime DB role cannot UPDATE/DELETE it.
- Transactional outbox and worker loop (claim, handle outside the transaction, mark; backoff; failure cap),
  heartbeat healthcheck, reconciler loop, idempotent BPMN deployment.
- File upload/download through the API only: magic-byte allow-list (JPEG, PNG, PDF), size cap,
  content-addressed storage, ownership per customer organization (other org gets 404).
- `scripts/smoke-core.sh` and a compose-smoke CI workflow (every PR, nightly, fresh volumes).
- Domain model (migrations 0002–0003): suppliers and certificates, receiving (Mẫu 1), lots, dishes,
  menus, cooking batches (Mẫu 2) with lot or intermediate-batch inputs, portion checks (Mẫu 3),
  retained samples, shipments, complaints, incidents, per-incident locks, four-eyes close requests,
  recall notices, Poka-yoke thresholds with their basis.
- `lineage_edge` view and `GET /api/v1/lineage/{type}/{id}?direction=forward|backward|both`
  (recursive CTE, cycle guard, depth/node caps, `truncated` flag, lock state, portions per point).
- Read-only master data endpoints (suppliers with certificate state, ingredients, dishes,
  delivery points, assets, menus, thresholds).
- One-shot `seed`: synthetic DEMO master data and two service days relative to now.
- `docs/domain-model.md`, `make openapi`.

- Poka-yoke rules P1–P4 as pure functions with thresholds that carry their basis
  (law/guidance/field/internal); every block answers 422 with all violations and is logged.
- Kitchen flow API: receiving (Mẫu 1), cooking batches with inputs and finish (Mẫu 2), retained
  samples with QR seal, portion checks (Mẫu 3), shipments with live blockers, dispatch,
  meal-service checklist (state machine in the API, no BPMN).
- Lock guards (one advisory lock, lineage-based, fail closed) wired into inputs, finish, add-item,
  dispatch and sample discard.
- `make demo-reset`: fresh "today" in about 10 seconds; seeded receivings carry delivery notes.
- `docs/poka-yoke-rules.md`.
- Incidents: complaints (internal channel), #3 cluster suggestions (SQL, QA confirms), incidents,
  confirm suspects => per-incident locks applied in one transaction (pending shipments held,
  fail closed on incomplete lineage), four-eyes close (approver role, different person),
  each incident releases only its own locks.
- Worker: BPMN `incident-recall` (triage SLA timer escalates to the director), idempotent process
  start by business key, recall notices per delivery point carrying the audit anchor,
  reconcilers for missing processes, escalation flags and missed notices.
- `outbreak` seed scenario; `GET /api/v1/lots`.
- Customer portal API (`/api/v1/portal/*`): deliveries, complaints (create/list), recall notices
  (list/acknowledge), scoped by the organizations in the token; references to another
  organization's delivery point or file answer 404.
- P6: complaint answer deadline from the customer profile (`sla_hours`), worker sweep flags
  overdue complaints (no BPMN).
- Customer differences (school vs factory) are profile data, not code branches.
- CLI `clew` (device-flow login, staff only, `whoami`, `trace`, `shipments list`, `incidents list`);
  lineage accepts business codes as well as UUIDs.
- Cold chain: sensor gateway machine identity may only report its own assets (claim), device clock
  skew is rejected, N consecutive out-of-band readings open one alert per asset and start the
  `cold-chain-alert` process (QA check, director escalation); alert shows lots and retained samples
  in that fridge. `tools/sensor-simulator` (normal/drift/breach).
- #6 audit verification: `GET /api/v1/audit/verify?anchor_seq=&anchor_hash=` and `GET /api/v1/audit/head`.

- Incident report drafts by a local LLM (Ollama, optional; deterministic template otherwise),
  edited and approved by QA; `scripts/ai-up.sh`.
- #1 Mẫu 2 as PDF (`GET /api/v1/forms/2/{batch_id}.pdf`, Noto Sans OFL-1.1) with the audit anchor in the footer.
- #2 recall drill (`POST /api/v1/recall-drills`, `clew drill run`): trace, lock preview in a
  rolled-back savepoint, portion coverage, recorded in the audit chain.

- Web screens: complaints with cluster suggestions and SLA countdowns, incident board and detail
  (confirm suspects, affected shipments, four-eyes close, report draft), trace table and graph
  (Cytoscape.js), cold-chain banner with sparkline, audit verification; mobile-first customer portal
  (deliveries, complaints with photos, recall notices with acknowledgement and audit anchor).

### Fixed
- Receiving and incident codes no longer collide under concurrent requests.

### Security
- `clew-web` and `clew-cli` tokens map only app roles (full scope off), so they never carry
  Keycloak admin roles.
- Error texts shown on the admin pages are sanitised (no credentials, SQL or parameters).
- The CI-only `clew-test` client only exists when `KC_OVERLAYS=test`; demos remove it.
