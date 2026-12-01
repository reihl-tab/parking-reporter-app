# CI issue filing integration candidate

This adds an explicit version-3 encrypted package mode to the existing main-only, source-guarded, VPN batch worker. It does not activate a branch, change repository variables or perform a filing. The legacy package modes and original claim paths remain unchanged.

## Boundaries

- Package byte, signature, image, EXIF and immutable outer-pin checks reuse the existing reader. Version 3 requires one original per case and explicit nonvehicle issue approvals. Parking cannot enter this route.
- The controller recomputes the keyed identity from the actual normalized report, original and stable issue ID. Caller-supplied admission must match, and unexpected admission keys refuse.
- Every case is checked for a bound Warning before any case effects. An acknowledgment is exact data bound to original, issue, manifest and immutable history snapshot. The trusted operator still owns approval and must obtain conscious intent, not manufacture it from file contents.
- The existing CI encryption secret derives a separate identity key through a fixed HMAC domain. No new secret is generated or persisted. Losing or rotating that existing secret requires an independently reviewed migration. Historical records with another key ID refuse. This custody reuse is a review boundary, not an assertion of approval.
- Both complete immutable private trees are inspected. Existing encrypted single/aggregate parking claims are authenticated and classified slot by slot. Old nonparking records without a resolvable issue ID, unknown matching aliases, unsupported live journals, corrupt objects and mismatches refuse.
- Exact archived complete report/receipt pairs must match an authenticated claim. Known summary-email aliases must bind the original and WebCase. Matching tracked photo objects require the same canonical pair. Relevant legacy ledger entries remain unresolved and refuse, rather than silently mapping by a photo alone.
- New issue claims use a separate `api-issues/` namespace with the existing encrypted create-only/exact-CAS transport. Existing original claims are never overwritten, removed, extended or resumed.
- Full private path/object trees are fenced. Only an exact ciphertext Git blob acknowledgment from this run advances its expected issue path. Changes to any other object or the ledger stop execution. Unknown persistence poisons the claim instance and preserves its hold.
- Existing main SHA, source checks, actor, expiry, shared writer lane, VPN guards, bridge-only reporter identity and encrypted evidence cleanup remain in force. The version-3 confirmation is explicit and cannot be inferred from an older package.

## Evidence and remaining qualification

Local full Python discovery: 530 tests, zero failures, one existing skip, using a real JDK. An initial local discovery lacked javac on PATH and failed that explicit prerequisite; the corrected run passed. Targeted offline integration uses a real temporary Git snapshot, authenticated encrypted old claim, recomputed identity, Warning, exact acknowledgment, synthetic municipality, encrypted CAS backend, write fence and a refused second attempt. No live service is used by these tests.

A separate read-only private-history check classified the two intended evidence sets without changing their refs or making a claim or municipal request. Those private identifiers are not included here.

This candidate still requires independent review of complete adapter coverage, key derivation/custody, worker wiring and fault behavior, followed by required exact-head checks and qualified main integration. Parent core changes have their own review and qualification. No local test, acknowledgment file or successful read-only scan is permission to activate or replay an accepted/uncertain case.

## Mixed same-original batch

The explicit version-3 package can contain a vehicle approval (`kind: vehicle`,
`stableIssueId: null`, verified real plate) and a plate-free infrastructure
approval (`kind: nonvehicle`, explicit stable issue ID). It does not use the
legacy distinct-vehicle sharedOriginals exception or change schema 1/2 rules.

Both new and previously authenticated originals can enter this controller.
Unknown legacy aliases still refuse. A nonvehicle member sharing the original
with another member needs the exact bound REUSED_PHOTO acknowledgment even if
no earlier historical claim exists. An acknowledgment in a package is not owner
authority, which the caller must separately establish. Vehicle members never take
the Warning path: reused vehicle evidence with its own verified real plate is
admitted without a REUSED_PHOTO choice, and an acknowledgment attached to a
vehicle member refuses.

All bindings, histories and Warning decisions are checked before preflight.
One bridge preflight prepares the entire batch, then every issue reserves with
create-only encrypted CAS before the first CreateCase. A later reservation
conflict therefore prevents all creates. The reservations already made then
remain as reserved no-replay journal entries, so a same-package retry refuses
as same-issue-held until they are reconciled; nothing is silently replayed or
rolled back. Every effect checks the unchanged
source/write fence; an uncertain create or attachment stops without replay and
preserves earlier completed receipts. Original bytes and each approved outgoing
image remain exactly pinned. No fake plate is added to infrastructure payloads.

Synthetic worker entrypoint tests cover mixed previously used/fresh evidence,
missing acknowledgment, later reservation conflict and its no-replay residue,
and second-create uncertainty. Snapshot tests cover the refusal of a fresh
original whose hash matches only an unrelated issue journal.
They patch external source/transport ports, not the package reader, byte staging,
history decoder, identity binding, reservation controller or encrypted claim store.
This is not proof of a live municipal mixed submission, physical-device UI flow
or qualification of a saved operational source branch. No real report is needed
to test this change. Existing saved routes and their immutable source pins are
not updated by this PR. No screen or translation changed; native user-guide
updates are not applicable to this controller-only change.
