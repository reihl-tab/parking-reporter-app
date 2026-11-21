# Trial identifier disclosure decision, pending owner choice

Refs #651. Decision proposal only. This document adds no approval, changes no
activation configuration and reproduces no private package identifier.

## What is known

The issue records a review concern about private-package identifiers in public
activation configuration. A package name, immutable commit or digest is not a
credential, but publishing it can reveal correlation, existence and timing.
Encryption protects contents, not that metadata. Removing a value from the tip
does not erase Git history, forks, caches, review bodies or retained artifacts.
No private package was retrieved for this assessment. No claim is made that all
historical disclosures have been inventoried or removed.

## Proposed boundary

Keep the public repository limited to synthetic examples, public schemas and
constant refusal results. Keep real package locations, incident associations,
private commit IDs and their binding digests in an owner-controlled private
record. Retain immutable identity checks at runtime; moving a pin out of public
source must not turn a digest-bound input into an arbitrary mutable input.

This is a recommendation, not a chosen policy or implementation. Existing
configuration and history remain unchanged by this PR.

## Choices for the owner

1. Accept the existing metadata exposure for the already published records,
   with the exact allowed fields and future publication boundary recorded
   privately. This does not approve publishing new identifiers.
2. Keep future real identifiers private, with a separate reviewed change that
   supplies a fixed immutable binding through the protected execution boundary.
   Source-only redaction is insufficient: tests must reject missing, mutable,
   conflicting or substituted bindings before private retrieval or effects.
3. Request a privately scoped historical exposure inventory before choosing.
   Inventory access, audience and remediation must be authorized separately.

Proposed default for review: option 2 for future records. No option is selected
by opening or merging this document. Do not delete history, rotate credentials,
change environments or weaken identity checks under this decision proposal.

## Remaining acceptance

- [ ] Owner chooses a boundary and fields allowed to remain visible.
- [ ] Existing exposures and retention surfaces assessed in the agreed scope.
- [ ] Any runtime migration gets its own reviewed implementation and tests.
- [ ] Immutable-input and no-fallback checks preserved through that migration.
- [ ] Private operational evidence establishes the chosen boundary, without
      copying identifiers into a public issue, PR, review or artifact.

Issue #651 remains open. This document is not dispatch, filing, credential,
private retrieval or activation permission.
