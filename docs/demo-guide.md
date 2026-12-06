<!--
SPDX-FileCopyrightText: The Clew Authors
SPDX-License-Identifier: Apache-2.0
-->

# Demo guide (15 minutes)

Before starting: `scripts/ai-up.sh` for the local model, then `make demo-preflight`
(keeps the laptop awake, checks clocks and health, resets data with the outbreak
scenario, warms up). Open one browser
profile per persona and log in. Use device mode: tablet (landscape) for `/ops`,
phone for `/portal`. For a short escalation timer start the stack with
`INCIDENT_TRIAGE_SLA=PT1M COLDCHAIN_CHECK_SLA=PT1M`.

## 1. Kitchen: mistakes are impossible (≈4 min, tablet, `/ops`)

1. **Receiving** as `procurement-mai`: pick *Gia vị DEMO* → blocked, certificate
   expired. Pick *Thủy sản DEMO* → accepted with a yellow "certificate expires in
   10 days" warning. Enter 6 °C for chilled meat → blocked with the threshold and
   its basis.
2. **Cooking** as `chef-hung`: start a batch, add a lot, finish at 70 °C →
   blocked (core temperature); finish at 82 °C → done.
3. **Samples** as `qa-lan`: store 90 g → blocked; 150 g → sealed with a QR code
   and a countdown that cannot be cut short.
4. **Dispatch**: the shipment shows what is missing (Mẫu 3, sample); record the
   check → the truck can leave. On the cooking screen a finished batch has
   "Tải Mẫu 2 (PDF)": the cooking record with the audit anchor in its footer.

## 2. Incident: from three complaints to every school in seconds (≈5 min)

1. Two schools have already reported children with stomach aches after
   yesterday's lunch. On the phone (`/portal`, `truong-c`) file the third report.
2. As `qa-lan`, the **cluster suggestion** points at yesterday's lunch batches
   reaching 3 delivery points; the broth batch sits behind the soup.
3. Open the incident, look at the **graph**: the bones lot behind the broth was
   also used **today**. Confirm the broth batch with "Xác nhận nghi vấn và khóa"
   (confirm suspects and lock): the lock is
   committed in well under a second; today's lunch trucks are **held**, the
   delivery points that already ate get **recall notices**.
4. On the phone, the school sees its notice (only its own) and acknowledges it.
5. Right after the lock, "Soạn bản nháp" — the report draft. The model writes the summary
   and suggested follow-ups (marked AI); the facts sections come from the database. Without the
   model it is the template. QA reads, edits, approves.
   Below it, "Lời nhắn gửi từng khách hàng": "Soạn cho tất cả" drafts one message per
   notified school or factory from its own notice (its meals, dishes and portions, delivered
   and being recalled or held at the kitchen, and what to do), about 30 s for four points.
   QA reads each one, edits, "Duyệt và gửi" per point; each phone shows only its own message under
   its notice as "Lời nhắn từ bếp".
6. A dispatch attempt for a held truck is blocked. Held food is never released: `qa-lan` records its disposal with "Ghi nhận hủy" (reason required); the truck shows "Đã hủy" and has no actions.
7. Close, only once the report is approved: `qa-lan` requests, `approver-ha`
   approves (the same person cannot) or rejects with a note that QA sees.

## 3. Operating system, not an app (≈3 min)

- Switch the portal to `nha-may-x`: same code, a factory with two shifts and a
  12-hour answer deadline (profile data, not code branches).
- CLI: `clew trace lot LOT-…-XUONG-LON -d forward`, `clew shipments list
  --status held`, `clew drill run lot LOT-…` (dry run, coverage %).
- Cold chain: run the simulator in `breach` mode for the sample fridge → an
  alert opens, lists the retained samples inside, and escalates to the director
  after `COLDCHAIN_CHECK_SLA` if nobody acknowledges it.
- Tamper evidence: copy the anchor printed on a recall notice or the PDF footer,
  verify it; change one audit row in the database → verification names the seq.
- Local AI, never a decision: as `cskh-thu` paste a call note or a Zalo message
  into "AI điền sẵn" on the complaint form → the fields fill in for a person to
  check and send. As `director-nam`, "Tóm tắt ca" shows the day's counts and "Việc còn
  mở": what is still open right now and where each incident is stuck. No model there on
  purpose: a paragraph could only restate the table.
- Headless core admin: as `sysadmin-khoa` open `/admin` → every core service
  with its health, the running recall process and its open tasks, outbox and
  gateway routes; the same login opens the Keycloak admin console on `:9081`
  (users, customer organizations). The sysadmin cannot open any business screen.
  Optional: `docker compose stop flowable` → its card turns red while the
  kitchen keeps working; `docker compose start flowable`.

## 4. Close (≈1 min)

Roadmap: health-authority adapter, parents' view, EPCIS/FSMA export, master-data admin
screens, hot/cold data split (lakehouse for history and reports).
