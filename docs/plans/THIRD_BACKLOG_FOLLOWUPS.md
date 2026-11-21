# Third backlog follow-ups, four distinct issues

This is a smaller draft, not a twenty-issue completion claim. Audit of the open
backlog found many already-implemented items, proof-only gaps and private/live
work. Those are not recycled or counted as new fixes. The two remaining HIGH
preparation issues are separate PR731/PR732 and are not counted here.

| Issue | New change | Local proof | Still open |
|---|---|---|---|
| #700 | Refuse malformed public polygon rings/coordinates before shard routing; bound digest reads inside persisted-cache verification, not just the file-length precheck | 7 Python shard tests, all 243 pinned CBS geometries accepted; 7 targeted cache JVM tests including growing input | Android integration/pixels and broad online/cache acceptance are separate |
| #674 | Refuse nonnumeric, bool, nonfinite and out-of-range public source coordinates before rebuild serialization | 18 offline builder tests with fetch stubbed | Real source acquisition, reproducible snapshot/provenance, coverage comparison and publication remain undone; production dataset/pin unchanged |
| #327 | Reject failed signature-verification text and unrecognized signer prefixes rather than accepting a matching digest inside arbitrary output | 3 signer-evidence tests | Real namespace install-upgrade run/evidence remain outstanding |
| #10 | Header schema references the full report schema instead of merely checking object type; schema registry guidance and nested malformed-header regressions | 12 spec tests including huge integer refusal without overflow | Kotlin receiver/golden integration and stable Pages publication remain separate acceptance |

No issue is auto-closed by this PR. It contains four issue slices across four
code commits plus this scope record. There are not twenty genuine new issue
fixes in this draft.

## Validation at source head 5c357c5

- 255 repository Python tests pass.
- 332 scripts Python tests pass with JDK17 on PATH. An initial run without that
  PATH correctly failed the mandatory Java regression; no test was skipped.
- 18 address-builder Python tests pass with network fetch stubbed.
- Cache production sources and its test compiled directly with cached Kotlin
  2.4.21 plus JUnit4, running 7 passing tests. This targeted harness is not a
  full Android/Gradle build. A first Gradle harness attempt timed out before
  tasks completed; no result is claimed from that attempt.
- All 243 pinned public CBS geometries pass the new geometry validator without
  fetching or regenerating a dataset.
- Full exact-head CI, Android matrix and independent review remain pending.

## Exclusions

No private retrieval, real input/ciphertext staging, runtime activation,
municipal operation, credential/environment/settings change, new data release,
source-pin rotation, dependency change or blind emulator rerun. No edits to the
six files reserved by PR726. Existing held/accepted report states stay held.
The data builder's live network path was not invoked.
