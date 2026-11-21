# Single private input staging, offline handoff only

Refs #560. This PR prepares the acceptance record. It contains no ciphertext,
private locator, identity, contact information, photo, credential or data key.
No private source was retrieved. No data update or live staging is claimed.

## Approved approach, exact object still unresolved

On 2026-11-21 the owner selected the recommended approach in the private
conversation: one exact encrypted input with its matching pin, only after the
source owner privately verifies it. This approves the approach, not an
unidentified incident, destination or package. No private object or recipient
was supplied by that decision. Preparation can continue; actual private access
and transfer wait for the exact object and audience to be grounded.

## Separate preparation from execution

The issue requests a single ciphertext update and explicitly separates dispatch.
Its historical approval language is context, not fresh authority to fetch,
decrypt, publish or submit any report. The current work is limited to this
public, non-identifying preparation document. No environment or workflow changes
are included. The six files reserved by PR726 are untouched.

The repository documents multiple historical input mechanisms. The current
protected encrypted-bundle contract is in `LIVE_ENCRYPTED_BUNDLE.md`. The older
private-photo reference route is described in `LIVE_PRIVATE_PHOTO_STAGING.md`.
Do not assume that either document proves the current active route. Before an
actual update, re-read the owning workflow and source at its exact approved
head, identify which input contract it consumes and stop on any disagreement.
No fallback from a failed current bundle to a historical fixture is permitted.

## Private handoff record, to be completed outside the public repository

Record only in an authorized private destination:

- The approved incident and immutable source identity, and who owns the handoff.
- Exact input contract and source head, not a guessed or expired workflow route.
- Ciphertext byte length and hash, plus privately verified inner content hashes.
- Exact approved text, original-photo identity and outgoing derivative approval
  if that route consumes one. Do not substitute a thumbnail or a new incident.
- Current accepted/unknown history and sole-writer reservation status.
- Authorized audience, transfer route, temporary-file cleanup and key custody.

The public PR must never be used to collect that private record. If the owner
later authorizes a ciphertext PR, put the exact ciphertext and its matching pin
in the same reviewed change. Ciphertext can still disclose size and stable
identity; publishing it needs authority for that audience and object. No key,
plaintext, private incident mapping or locator belongs in that PR or its logs.

## Offline acceptance before any data update

- [ ] Fresh owner evidence identifies the exact incident and permitted transfer.
- [ ] Active source contract verified, without changing the protected settings.
- [ ] Authorized source owner prepares ciphertext and verifies the exact inner
      inventory, bounds and hashes under that contract.
- [ ] Recipient verifies the ciphertext length and pin before any decryption.
- [ ] Synthetic refusal tests cover corruption, mismatched pin, extra/archive
      traversal entries and absent input, without using real incident material.
- [ ] Plaintext staging is cleaned up on success and failure; retained evidence
      is restricted and encrypted according to the approved route.
- [ ] A later data PR records exact changed bytes and validation without private
      content, and receives the normal independent review and CI gate.

## Still blocked and explicitly not done

Actual private access, ciphertext preparation/transfer, pin update, credential
handling and private verification are not performed by this document. Numeric
topic support and the selected engine's current acceptance must be verified
before any separate live request. A merged preparation or data PR does not
approve dispatch. Unknown outcomes remain held for reconciliation, never retry.
Issue #560 remains open until the actual authorized data update and its evidence
are complete. Filing and activation remain separate owner decisions.
