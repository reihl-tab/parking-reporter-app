# Trial identifier disclosure boundary, implementation pending

Refs #651. The owner selected the recommended future-publication boundary on
2026-11-21 through the private conversation. This records that choice without
changing activation configuration or reproducing a private package identifier.

## What is known

The issue records a review concern about private-package identifiers in public
activation configuration. A package name, immutable commit or digest is not a
credential, but publishing it can reveal correlation, existence and timing.
Encryption protects contents, not that metadata. Removing a value from the tip
does not erase Git history, forks, caches, review bodies or retained artifacts.
No private package was retrieved for this assessment. No claim is made that all
historical disclosures have been inventoried or removed.

## Selected boundary for future records

Keep the public repository limited to synthetic examples, public schemas and
constant refusal results. Keep real package locations, incident associations,
private commit IDs and their binding digests in an owner-controlled private
record. Retain immutable identity checks at runtime; moving a pin out of public
source must not turn a digest-bound input into an arbitrary mutable input.

This is the selected publication policy, not its runtime implementation. Existing
configuration and history remain unchanged by this PR. The older publication
instructions under "Atomic activation configuration edits" in
[the trial guide](SUPERVISED_API_TRIAL.md#atomic-activation-configuration-edits)
are superseded for future real inputs: no new real pins go into public files,
and a new activation waits for the reviewed private-binding implementation.

## Considered choices

1. Accept the existing metadata exposure for the already published records,
   with the exact allowed fields and future publication boundary recorded
   privately. This does not approve publishing new identifiers.
2. Keep future real identifiers private, with a separate reviewed change that
   supplies a fixed immutable binding through the protected execution boundary.
   Source-only redaction is insufficient: tests must reject missing, mutable,
   conflicting or substituted bindings before private retrieval or effects.
3. Request a privately scoped historical exposure inventory before choosing.
   Inventory access, audience and remediation must be authorized separately.

Selected: option 2 for future records. The existing-exposure inventory scope is
still unresolved. Do not delete history, rotate credentials,
change environments or weaken identity checks under this decision.

## Remaining acceptance

- [x] Owner selects the recommended private boundary for future real identifiers.
- [ ] Review the exact runtime implementation and any field-specific exception.
- [ ] Existing exposures and retention surfaces assessed in the agreed scope.
- [ ] Any runtime migration gets its own reviewed implementation and tests.
- [ ] Immutable-input and no-fallback checks preserved through that migration.
- [ ] Private operational evidence establishes the chosen boundary, without
      copying identifiers into a public issue, PR, review or artifact.

Issue #651 remains open. This document is not dispatch, filing, credential,
private retrieval or activation permission.
