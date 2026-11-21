# Four offline boundary follow-ups

Four distinct open issue IDs, not a twenty-issue batch. Current labels put #632
at HIGH, #700 at MEDIUM, #730 at LOW and #734 without a priority label. The cache
change addresses both #700 and part of #734; that overlap is not a fifth issue.
No broad acceptance is auto-closed.

| Issue | New offline slice | Remaining acceptance |
|---|---|---|
| #632 HIGH | API-only executor freezes its plan after preflight and passes disposable copies through reserve/create/record-case/attach. Regression mutates caller references, journal arguments, returned case and first-attachment objects, preserving the second photo's identity and held state semantics. | Actual intake/journal caller integration and remote durable semantics are separate; injected ports remain trusted code, not a sandbox. No live caller added. |
| #700 MEDIUM | Online consumers use one bounded, digest-verified byte snapshot, not a verified path followed by an unchecked reopen. Tests cover post-snapshot replacement, tampered contents and an endless input bound. | Full Android integration and real concurrency/filesystem behavior need CI and later evidence; a snapshot does not prevent deletion or provide availability. |
| #730 LOW | Two-photo hybrid regression isolates the accepted case from journal, returned-result and attachment mutations; copy case before storing/passing it. Rename the absolute-path-with-parent fixture accurately; separate README paragraphs. | No live GitHub/API or key provisioning proof. |
| #734 unlabelled | Capture both signer output streams without masking apksigner exit; assert workflow contract. Intentionally reject altitude-bearing positions and zero-area rings, with regressions. Cache-reopen note is addressed under #700 above. | Real install-upgrade workflow not dispatched. Geometry checks are not a general topology validator; self-intersections and dataset replacement remain outside this slice. |

## Local proof at 3fea56d

- 350 scripts and 261 repository unittest tests pass with JDK17 on PATH.
- Direct cached Kotlin 2.4.21 compilation of production AddressFileCache and
  AddressLookupPin plus JUnit test: 9 pass. No full Gradle build claimed locally.
- All 243 pinned CBS geometries pass the stricter validator using the existing
  local public snapshot, without network or regenerated dataset publication.
- Repository scaffold checker and diff whitespace checker pass.
- Full exact-head CI, Android matrix and independent review remain pending.

## Scope limits

No private input, real ciphertext/pin staging, credentials, municipal requests,
workflow dispatch, activation, settings/environment change, new data publication
or source-pin rotation. No #726-reserved file edit. The namespace-upgrade
workflow change only retains stderr as evidence; it does not run that workflow.
Existing accepted/unknown report claims stay held; no resume, release or retry.
#651/#560 private-binding implementation and exact object/audience remain separate.
