# One run for several municipal cases, no filing PR

## Target

One owner-initiated, main-only workflow dispatch receives an immutable private
commit/path and the exact encrypted package digest, with a short expiry. It
builds the standalone JVM bridge once, starts the VPN once, logs in once, and
files the approved reports sequentially as separate municipal cases. Filing
requires neither a source edit nor a PR nor a temporary branch. Normal code
changes still require green CI and independent exact-head review.

A queue event may later invoke the same worker. It must not weaken the actor,
source, approval or immutable-package boundary. A queue upload alone is not
proof of permission to send. Direct dispatch is the first target, not an
unreviewed public queue endpoint.

## First slice, inactive

`approved_case_batch.py` is a dependency-injected controller, with no CLI,
credentials, live trigger or concrete batch bridge. It freezes 1..20 individual
approved trial JSON documents. It deliberately starts with existing sidewalk
vehicle reports, one approved JPEG each. Other topics, shared originals and
multiple attachments remain future work, not silently mapped to sidewalk.

It shares `two_car_ci.execute_reserved`, so the accepted-WebCase receipt and
write-ahead no-replay state machine are identical to the proven single-case
route. The original single-case `execute` still preflights and reserves once.

Ordering is strict:

1. Validate all exact JSON pins, reports, original/outgoing hashes, and duplicate
   original/crop/text/report identities. Reject the whole batch on any error.
2. Reconcile existing private claims and legacy photo/text aliases under the
   same exclusive writer fence used by every other live writer.
3. Prepare every report/photo and check the live category before the first city
   write. The future adapter must retain every approved payload/photo binding
   and use one authenticated client, not silently reuse only the last report.
4. Create all existing-namespace original-photo claims durably. The claim
   factory must return the production create-once/CAS `PrivateTrialClaim`.
   No parallel private history or per-run-only dedup database is permitted.
5. Sequentially write creating intent, create exactly once, persist the actual
   accepted receipt, write attaching intent, attach exactly once and save
   completion. Recheck expiry, source and route before each city operation.

All claim conflicts, uncertain persistence, create errors and attachment errors
stop the whole run immediately. Earlier completed receipts stay complete;
untouched cases stay reserved. A crash never releases any identity. No automatic
resume, rerun, claim deletion, replacement case or attachment backfill is added.
A rerun must fail on its prior reservations, including an unstarted last case.

The controller is not itself authority evidence. The orchestrator must ground
each exact report in the owner's approved scope and validate original/package
bytes and full JPEG decode before passing any data here. None of the synthetic
results are a live municipal filing or a claim that the route is activated.

## Remaining slices before use

- A multi-case JVM bridge that checks each approved payload and photo, verifies
  live subject metadata once and preserves case-to-photo binding for all cases.
- An encrypted outer package staging contract with per-case subdirectories and
  digest checks, using existing original claims and legacy reconciliation.
- A main-only dispatch workflow without temporary submission refs. It needs the
  existing shared concurrency group, narrow execution environment, exact green
  source check, actor/run-attempt checks, approval expiry and VPN write guard.
  Never use pull_request or workflow_run to execute untrusted report artifacts.
- Per-case encrypted receipts and a final encrypted batch summary, including
  accepted-but-photo-uncertain and reserved-but-not-started states. Public logs
  contain constant status only. Private report preservation and confirmation
  email matching remain per case.
- Synthetic transport/workflow tests and normal review before activation. No
  previously accepted photo is reused as a live test. No batch dispatch is
  performed merely to prove infrastructure readiness.

The single-report fallback remains available and rollback PR #683 is untouched.
