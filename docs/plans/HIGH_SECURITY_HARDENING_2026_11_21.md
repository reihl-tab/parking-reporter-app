## Scope and priority
HIGH-first offline security hardening, separate from draft #727. Sixteen genuine issue slices, not twenty HIGH closures: thirteen high-labelled items first, then three security/reliability follow-ups. No empty padding, recycled merged fixes or automatic issue closures.

| Issue | New work | Acceptance still open |
|---|---|---|
| #558 | Exact lowercase immutable CAS revision on remote journal load/save | Full hybrid activation, all-writer fence and provisioning |
| #649 | Invalid claim revision poisons without create-only downgrade; blank token refused | Broader credentialed trial acceptance |
| #607 | Production bridge identity helper excludes repository/key aliases | Actual credential authority/provisioning |
| #618 | Huge GPS-only coordinate values refuse before conversion | Broader policy/location acceptance |
| #630 | Frozen approved report across preflight/create/attach copies | Full caller/effect proof |
| #548 | Validate whole staging inventory before first photo write | Snapshot benchmark and activation |
| #598 | Isolate hybrid preflight and reject shared manifest mutation before reserve | All activation gates and supervised live proof |
| #609 | Accepted-but-unacknowledged claim timeout poisons with no replay | External service semantics beyond synthetic transport |
| #615 | Accepted create then timeout stays held, no attach/release/replay | Incident reconciliation, never guessed complete |
| #616 | Lose injected writer guard at every boundary, no later effect | Actual exclusive external all-writer fence |
| #629 | Timezone-less activation clock typed refusal | Fresh execution approval and activation evidence |
| #608 | Claim/journal cross-domain substitution refusal; migration design limits | Separate derived keys and ciphertext migration NOT implemented |
| #153 | Production MockWebServer create/attach redirect refusal, single-shot | Broader live route/product acceptance |
| #725 | Reject negative/bool/oversize per-object history metadata before read | Evidence minimization and history-growth readiness |
| #334 | Additional instrumentation result invalidates earlier success | Real installed-upgrade evidence |
| #673 | Refuse linked signing-directory ancestry before key staging | Persistent key provisioning and real data-preserving upgrade |

## Validation
- [x] 344 Python script tests passed with JDK17, synthetic fixtures only.
- [x] 251 repository tests passed under unittest discovery at36e2ec48; reviewer pytest discovery found322. Fresh combined delta unittest:598 tests passed (346 scripts +252 repository).
- [x] Strict standalone Gradle dependency-verification build and tests passed, including real MockWebServer redirect checks.
- [x] Repository foundation checker and `git diff --check` passed.
- [ ] Exact-head CI fully green.
- [ ] Independent exact-head review and any findings handled.

The KSP failure strings printed by Python tests are deliberate fake-runner fixtures, not an Android build result. Android compilation/emulator proof is left to CI. Existing standalone Kotlin shadowed-extension/redundant-cast warnings are unchanged.

## Safety, documentation and limits
- [x] No live filing, workflow dispatch, activation, settings/environment or credential changes.
- [x] Reserved #726 files untouched, as are the current submission route/workflows.
- [x] Synthetic fixtures and mock services only; no private package retrieval or real photos.
- [x] Durable ambiguity holds, no automatic replay/release/resume and no-retry rules retained.
- [x] README links the scope/acceptance map; crypto migration limits documented. CHANGELOG remains release-generated.
- [x] Architecture/status and Wiki reviewed: no user steps, screens or active route changed; no update needed beyond the scope note.
- [x] Rotation N/A: no key/certificate provisioned or rotated. Staging hardening does not claim a race-proof filesystem sandbox.

All issue references are scoped progress, not full acceptance. This PR does not authorize a future run or replace source-grounded approval. No APK delivery or merge is requested while draft/CI/review remain pending.


## Review delta after36e2ec48

Production hybrid effect ports now receive private copies at reserve/create/attach,
and the original frozen plan is checked before each municipal effect. Synthetic
mutating create/attach/reserve tests pin approved photo/text binding. This closes
the callback-mutation gap, not an actual external writer fence.

Preview-signing regressions now run explicitly in repository CI. Their mode test
sets its expected mode explicitly so an earlier restrictive umask cannot change
the result. Signing paths are made absolute and parent traversal refuses before
staging; filesystem races are still outside this helper's guarantee.

Test-runner counts differ: author unittest discovery at36e2ec48 ran251 repository
tests; independent reviewer pytest discovery ran322. They are different discovery
commands, not evidence of a lost71-test result. Fresh delta counts are reported
with their exact runner below/through the PR body.

Fresh combined delta validation:598 unittest tests passed in one process with JDK17,
including script tests before preview-signing tests.14 hybrid and6 signing tests
passed separately. pytest is not installed in this local validation environment.
