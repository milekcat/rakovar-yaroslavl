# Customer journey & delivery — 2026-11-28
Baseline: inspected main app.py, shop.py, account.html and master spec. Existing checkout quote, delivery thresholds, status history and notices observed. Courier assignment/GPS reported by owner but local version unavailable; preserve and reconcile before integrating. No production deployment.
## Customer journey
| ID | Priority | Acceptance |
|---|---|---|
| CJ-01 | P1 | Campaign landing with attribution and consent; no invented offers; mobile CTA and delivery terms |
| CJ-02 | P1 | Search, filters, actual photos, size and weight, dietary info, budget/occasion recommendations |
| CJ-03 | P0 | Server quote, transparent fees, guest checkout, address validation, accessible errors, no forced upsells |
| CJ-04 | P0 | Estimated weight then operator revision, customer acceptance, immutable invoice revision, payment reconciliation |
| CJ-05 | P0 | Account order timeline, scoped chat, receipt, status notifications, pickup/delivery distinction |
| CJ-06 | P1 | Reorder with current prices and availability, favorites, consented reminders, partner rewards without bonus rubles |
| CJ-07 | P1 | Funnel events deduplicated by event ID, campaign attribution, conversion and retention cohorts, no PII in analytics |
## Courier
| ID | Priority | Dependencies | Acceptance |
|---|---|---|---|
| DEL-03 | P0 | Local reconciliation, DEL-02 | Preserve courier roles and assignment APIs; document state transitions, ownership, concurrency and revoke |
| DEL-04 | P0 | DEL-03 | Android authenticated app: shift, assigned jobs, pickup, navigation, delivery confirmation, incident reporting, offline queue |
| DEL-05 | P0 | DEL-03 | Location ingest scoped to active assignment; timestamp, accuracy, sequence, replay and rate limits; server receipt time; stale indicator |
| DEL-06 | P0 | DEL-05 | Customer sees only own active delivery, dispatcher sees authorized fleet, no cross-order leakage; stop sharing at completion/reassignment |
| DEL-07 | P1 | DEL-05 | Provider-neutral map and ETA; traffic-aware route if available, uncertainty and last update; no fabricated ETA |
| DEL-08 | P1 | DEL-04 | Dispatcher assignment board, workload, exceptions, reassign with audit, proof of delivery, COD reconciliation |
| DEL-09 | P0 | DEL-04..06 | Android foreground location service with persistent notification and explicit start/stop, permission denial handling, screen-off and network tests |
| DEL-10 | P0 | DEL-05..06 | Retention policy, legal review, least privilege, access audit, deletion, no tracking outside active delivery |
## Architecture
Prefer native Kotlin Android with foreground location service; evaluate existing Android app before choosing stack. HTTPS authenticated API; short-lived revocable device session, Android Keystore, no embedded secrets. Location cadence proposed 10–15 seconds moving, 30–60 stationary, configurable after battery tests. Offline bounded queue, deduplicate sequence per assignment/device; reject future/old points and mark stale rather than animate fictitious movement. Customer reads current location via authorized order endpoint, polling initially; dispatcher uses scoped fleet endpoint. Never expose courier home/shift-only location or other customer addresses. Map provider and commercial terms pending. ETA computed from routing provider and marked estimate. Proof of delivery via one-time code or authorized exception; do not require photo of customer. GPS spoofing signals are not proof of fraud. Retention proposal latest point only for customer, short operational history for authorized staff subject to legal approval. No background location permission unless necessary and reviewed; start service while app visible. Android/iOS differences require separate tests.
## Tests
Ownership/IDOR, revoked session, reassignment, duplicate/out-of-order points, invalid coordinates, stale location, offline replay, completion race, COD, permissions, battery and screen-off, accessibility and mobile browser, existing checkout and courier regression. No APK or runtime integration in this documentation commit.
