<!--
SPDX-FileCopyrightText: The Clew Authors
SPDX-License-Identifier: Apache-2.0
-->

# Clew

**English** | [Tiếng Việt](README.vi.md)

> *clew* (n.): the ball of thread Ariadne gave Theseus to find his way back out
> of the labyrinth, and the origin of the word *clue*.

The digital operating system of a catering company that cooks meals for school
canteens and factories. When children fall ill, Clew follows the thread from
the **cooking batch** back to ingredient lots and suppliers, and locks that food
at **every** delivery point within a second.

- **Poka-yoke, not paperwork:** a wrong step is impossible, not just recorded —
  expired supplier certificate, warm delivery, undercooked batch, missing
  retained sample or missing check form all block the action with the reason
  and its legal basis.
- **Trace and lock:** one lineage graph (lot → batch → intermediate batch →
  shipment → delivery point), recall locks that hold every pending truck in the
  same transaction, recall notices for food that already left, four-eyes close.
- **Headless core:** Keycloak (SSO), Apache APISIX (gateway), PostgreSQL +
  SeaweedFS (data), Flowable (workflow). One web app, a CLI and a sensor
  simulator all use the same API through the gateway.

The kitchen steps follow the Vietnamese three-step food check and sample
retention forms (Quyết định 1246/QĐ-BYT): Mẫu 1 at goods receipt, Mẫu 2 while
cooking, Mẫu 3 before the meals leave, retained samples kept for 24 hours.

## How Clew answers the contest (OLP PMNM 2026, DX-OS Open-Core)

| Requirement | In Clew |
|---|---|
| Tier 1: headless core with SSO, API gateway, structured + unstructured data, workflow | Keycloak, Apache APISIX, PostgreSQL + SeaweedFS, Flowable REST, started with `make init` and one `docker compose up` |
| Tier 1: admin UI for system admins | Admin plane: Keycloak admin console, core admin page `/admin`, SeaweedFS UIs for maintenance ([admin-guide.md](docs/admin-guide.md)) |
| Tier 2: at least one app with a UI in one H-P-D-I space | Space **[P] Process**: receiving, cooking, sampling, dispatch and incident recall run as automated flows with **poka-yoke** barriers, so a wrong step cannot be done. Web app (`/ops`, `/portal`), CLI |
| Open source | Apache-2.0, REUSE compliant, every dependency declared with an OSI license ([license-declaration.md](docs/license-declaration.md)) |

Design principles (guidance from the organisers; we built the ones this problem needs):

- **(ii) IT/OT:** the sensor simulator (OT) reports fridge temperatures; consecutive
  out-of-band readings open a `cold-chain-alert` process for QA (IT).
- **(iii) Data governance:** one lineage graph from supplier to delivery point,
  a tamper-evident audit hash chain, and every poka-yoke block logged with its rule.
- **(iv) Zero trust + GitOps:** the JWT is verified at the gateway and again in the
  API, routes deny by default, uploads are checked by content; gateway routes, realm
  and workflows live in Git, and containers restart automatically when they stop.
- **(i) Hot/cold data:** not built (one PostgreSQL database is enough at this scale); roadmap.

All data in this repository is **synthetic** (names tagged DEMO).

## Quick start

Requirements: Docker with Compose v2 (on Apple Silicon: Colima with ≥6 GB; clone
the repository inside your home directory, the only folder Colima shares with its VM
by default), GNU Make, Bash, curl, jq. macOS and Linux are tested (CI runs on
Ubuntu 24.04); on Windows, see [Windows (WSL 2)](#windows-wsl-2).

```bash
make init                   # writes .env with random secrets (never committed)
docker compose up -d --wait # builds, migrates, seeds; first run takes a few minutes
```

Open <http://localhost:9080> (bound to 127.0.0.1 only).

| Path      | Service |
|-----------|---------|
| `/`       | Web app: `/ops` for staff (tablet), `/portal` for customers (phone), `/admin` for system admins |
| `/api/*`  | Clew API (JWT verified at the gateway and again in the API) |
| `/auth/*` | Keycloak login, token, device and discovery endpoints only |

Demo accounts (the password is `DEMO_USER_PASSWORD` in your `.env`):

| Username | Role |
|---|---|
| `procurement-mai` | Goods receipt |
| `chef-hung` | Cooking, shipments |
| `qa-lan` | Quality: samples, checks, incidents |
| `approver-ha` | Second approver (four-eyes close) |
| `driver-tuan` | Dispatch |
| `cskh-thu` | Customer care: complaints |
| `director-nam` | Director |
| `truong-a`, `truong-b`, `truong-c`, `nha-may-x` | Customer staff (schools, factory) |
| `sysadmin-khoa` | System admin (tier 1): core admin page and Keycloak admin console (no impersonation), no business data |

Admin plane (tier 1, also bound to 127.0.0.1 only; see [admin-guide.md](docs/admin-guide.md)):

| URL | Admin UI |
|---|---|
| <http://localhost:9080/admin> | Clew core admin: health of every core service, Flowable processes and dead-letter retry, outbox, gateway routes |
| <http://localhost:9081/auth/admin/clew/console/> | Keycloak admin console: users, roles, customer organizations, clients, sessions |
| <http://localhost:9333/>, <http://localhost:8888/> | SeaweedFS master UI and file browser, for maintenance only (`make admin-tools-open` / `make admin-tools-close`) |

Fresh demo data for "today" at any time:

```bash
make demo-reset                           # yesterday delivered, today's lunch ready to ship
scripts/demo-reset.sh baseline,outbreak   # plus two complaints about yesterday's lunch
```

### Windows (WSL 2)

Run the same commands inside WSL 2, not in PowerShell:

1. In PowerShell as administrator: `wsl --install -d Ubuntu`, then restart.
2. Install Docker Desktop, keep its WSL 2 engine, and turn on
   *Settings → Resources → WSL integration* for Ubuntu.
3. In the Ubuntu terminal: `sudo apt-get update && sudo apt-get install -y make jq curl git`.
4. Clone into the Linux home (`cd ~ && git clone https://github.com/clew-os/clew.git`),
   not under `/mnt/c/...`: files on the Windows drive are slow to mount into containers.
5. Run `make init` and `docker compose up -d --wait` as above, then open
   <http://localhost:9080> in the Windows browser.

WSL gets half of the machine's memory by default; the stack needs about 4 GB.
For AI report drafts, install Ollama for Windows and run `ollama pull qwen3:4b-q4_K_M`
in PowerShell instead of `scripts/ai-up.sh`.

## Command line

```bash
uv tool install ./cli
clew login                                     # device flow in the browser, staff only
clew trace lot LOT-20261008-XUONG-LON -d forward
clew shipments list --status held
clew drill run lot LOT-20261008-XUONG-LON      # recall drill, dry run
```

## Optional pieces

- **Sensors:** `cd tools/sensor-simulator && uv run simulate_fridge.py --asset TU-MAU-01 --mode breach`
  (needs `SENSOR_GATEWAY_CLIENT_SECRET` from `.env`).
- **Local AI:** `scripts/ai-up.sh` runs Ollama with Qwen3-4B on the host. The same model helps
  in four places, always as a draft that a person checks; facts and numbers come from the database
  and the code rejects an answer that names a code or number it was not given:
  - incident report: the model writes only the summary and suggested follow-ups;
  - "AI điền sẵn": paste a message from a school (Zalo, phone notes) and the complaint form is
    pre-filled; every field is checked against real delivery points, dates and meals, and the
    original text is kept as the description;
  - a message to customers on recall/hold notices, shown only after QA approves it;
  - "Tóm tắt ca": a short paragraph for the director over the day's figures, which the page also
    shows as a table.
  Without the model everything still works: templates for the texts, and the form is filled by hand.

## Documentation

| Document | Content |
|---|---|
| [architecture.md](docs/architecture.md) | Tiers, data flow, identity model |
| [domain-model.md](docs/domain-model.md) | Entities, lineage view, demo data |
| [poka-yoke-rules.md](docs/poka-yoke-rules.md) | Every blocking rule, reason code and threshold basis |
| [bpmn.md](docs/bpmn.md) | The two workflows (incident recall, cold-chain alert) |
| [api.md](docs/api.md) | Authentication, authorization, errors, endpoints |
| [deployment.md](docs/deployment.md) | Configuration, operations, clean-machine check |
| [admin-guide.md](docs/admin-guide.md) | Administering the headless core (tier 1) |
| [performance.md](docs/performance.md) | Measured recall latency and behaviour during a Flowable outage |
| [demo-guide.md](docs/demo-guide.md) | A 15-minute walkthrough |
| [license-policy.md](docs/license-policy.md), [license-declaration.md](docs/license-declaration.md) | Licensing |

## Development

```bash
make lint                # ruff + reuse
make test                # API unit tests
make test-integration    # starts the stack with dev ports and runs integration tests
npm ci && npm run typecheck && npm test && npm run build   # web app
make licenses            # regenerate the license declaration (fails outside the allow-list)
```

Per-project setup and checks: [CONTRIBUTING.md](CONTRIBUTING.md).

Building from source: the API, worker and web images are built from this
repository (`services/api`, `infra/web`); Keycloak is the official
`quay.io/keycloak` 26.8 image, built locally with our options (`infra/keycloak`);
the other services are pulled by tag from their publishers (see `compose.yaml`).

## Issues and feedback

Open an issue at <https://github.com/clew-os/clew/issues>, in English or Vietnamese.
Release history: [CHANGELOG.md](CHANGELOG.md).

## License

Apache-2.0, see [LICENSE](LICENSE). Every file carries an SPDX header and
`reuse lint` passes. Contributors are listed in [AUTHORS](AUTHORS).
