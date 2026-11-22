# API controller intake and journal contract evidence

Issue #632, offline verification only. This PR does not create or activate a live caller.

## Dependencies inspected

- `live_batch_input.validate_zip` checks the outer digest, bounded ZIP bytes/entries, strict member paths/types, manifest duplicate keys, exact field sets, directory pin, report/text/photo identity, allowed topic membership and optional v2 derivation through separately supplied topic policy. A JPEG signature fixture is sufficient for these boundary tests; it does not establish full image decoding or safe outgoing-photo production.
- `live_batch_api.run_api_batch` checks its small effect-plan shape, calls trusted read-only preflight on a disposable copy, freezes the plan and reserves the complete batch before intent/write calls. It is not an intake validator or sandbox for arbitrary adapters. The caller must provide validated effective input and a separately reviewed adapter.
- `BatchJournal.reserve` uses one SQLite transaction for the batch/report/text/photo identities. Stable report IDs, exact text hashes, photo hashes and legacy held aliases are exclusion identities. A reservation conflict rolls the new whole batch back. The journal commits creating/attaching intent before control reaches each adapter write.
- `record_case` accepts a nonempty case identity; zero planned attachments completes only after case receipt persistence succeeds. With photos, completion follows acknowledged attachments in order. Neither transport completion nor an ID proves enforcement action.
- `record_attachment` records the photo and report transition in one transaction. Failed receipt persistence does not release the already committed intent. There is no automatic resume/release/retry.

## New integrated suite

`test_api_intake_journal_contract.py` uses actual ZIP intake or actual effective-manifest validation, actual API controller and an actual on-disk SQLite journal. Only the municipal adapter is synthetic. It does not mock journal transitions. A second SQLite connection reopens the journal inside each fake write to prove the intent is already visible on disk, rather than merely observing an in-memory event list.

Nine tests cover:

- Complete real ZIP-intake/controller/journal path with one photo, reopening the completed state, and repeat reservation refusing before a second create.
- Altered text, duplicate report, wrong photo bytes and unexpected fields rejected before controller preflight or reservation.
- Modern zero-photo effective-manifest completion; this is not v2 author-derivation or topic permission proof.
- Conflicting identity rolls back a new batch/report atomically, while preserving the old reservation.
- A real SQLite trigger rejects the create-intent transaction and prevents any adapter create.
- A real SQLite trigger rejects case receipt storage after synthetic acceptance, preserving `creating`, stopping attachments and preventing another create.
- A real SQLite trigger rejects attachment receipt storage after synthetic acceptance, preserving `attaching` and preventing repeat create/attach.
- A zero-photo accepted case whose receipt save fails remains `creating`, never falsely complete.
- CI explicitly runs the suite; a wiring assertion guards the command.

The SQL failure triggers use fixed test-owned statements, not report text. Every image/string is synthetic. The suite is wired into the existing public Linux repository-check job. No additional job, paid service or municipal traffic is added.

## Still separate before any live caller

This verifies local dependency composition, not remote GitHub/API durability, storage encryption, external-writer fencing, history completeness, private seed authority, network preflight purity of an arbitrary adapter, credential isolation, live endpoint behavior, or proof against filesystem/power-loss faults. Those remain caller-specific gates. SQLite visibility from a second connection is not a proof of remote persistence or hardware crash durability. No live activation, permission change or report is authorized by passing this suite. Do not close wider activation issues from this result.
