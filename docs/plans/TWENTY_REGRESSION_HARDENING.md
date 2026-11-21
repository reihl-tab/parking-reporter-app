# Twenty-issue regression hardening batch

Based on main `bc0dbc7`. This batch is separate from submission routing, recovery
pins and activation. No workflow dispatch, live input, municipal request, secret
configuration or filing behavior is changed.

## Scope and evidence

A reference here is not an automatic issue closure. Several old issues already
have most implementation on main; this batch adds missing, specific regressions
rather than counting the earlier implementation again.

| Issue | New work | Remaining acceptance |
| --- | --- | --- |
| #233 | Short discovered sensitive values use global exact-leaf matching, not embedded substring removal; explicit credentials still use global substring removal | Independent privacy review |
| #240 | OCR boundary detects spaced logging and an unrelated bound masking an unbounded return | Independent non-token dataflow review remains necessary |
| #358 | Clock regression expires both process-private rotation holders | Full process-death policy is unchanged |
| #105 | Empty normalized aliases cannot make unrelated queries match | Real-device/UI acceptance remains separate |
| #522 | Fuzzy matching uses bounded-distance linear memory; exhaustive small-string equivalence and maximum-length inputs | Full load/large-photo/transport matrix is not completed here |
| #234 | Legacy invalid ID blocks save after an unrelated edit or blanking until explicitly repaired | Instrumented execution |
| #244 | Passport delete confirmation waits for authenticated host callback, with cancel/no-save checks | First-send disclosure/revision integration remains open |
| #362 | Controlled selection switches radio semantics exactly once, with no callback on restored state | Actual TalkBack reading order/utterance evidence remains open |
| #355 | Vertical interior-column silhouettes supplement side/bottom tag contour checks; corner geometry is not proven | Device raster execution and actual TalkBack remain open |
| #397 | Repeated identical pending snapshots retain one line and one polite region | This does not measure TalkBack announcements |
| #391 | Eight-digit plates join seven-digit theme/font screenshot grid | Pixel inspection at both display profiles remains required |
| #359 | Keyboard-open review actions gain optional double-font test | Landscape and full review-through-shell coverage remain open |
| #363 | Second-save test awaits actual edited phone semantics before saving | This does not diagnose native Compose disposal crashes |
| #400 | Settings reason/save assertions settle IME without dropping displayed checks | Exact-head emulator results required |
| #409 | Capture pre-scroll viewport and assert typed input before visibility poll | Exact-head emulator results and screenshot inspection required |
| #498 | Accepted identity removes every revision, not a similarly prefixed report | No new production filter behavior claimed |
| #503 | Missing/nonpositive time and corrupt draft preserve known receipt metadata | UI/device evidence remains separate |
| #241 | Both explicit autumn offsets preserve original bytes; edited overlap refuses | Current UI has no manual time editor; localized editor explanation deferred |
| #84 | Invalid ELF identity/header versions refuse before alignment claims | ZIP alignment, signing, real-device and Play policy checks remain open |
| #44 | NaN, infinity and out-of-range coverage thresholds cannot bypass comparisons | Current full-scope percentage and >=80% requirement remain open; no denominator exclusion or floor reduction |

## Test plan

- Run repository checks and relevant offline Python tests locally.
- Run Android build, JVM tests and API 29/30/36 matrix through normal PR CI.
- Require independent review on the final head after green technical checks.
- Inspect generated screenshots before treating visual changes as verified.
- Do not close broad issues just because a narrower regression merged.

The two double-font real-keyboard tests still use the existing
`extendedKeyboardMatrix=1` opt-in. A normal PR run skipping them is not proof of
that extended matrix. No new producer/benchmark/live run is authorized here.

## Documentation decision

README links this scope record, and CHANGELOG distinguishes preparation from
verified device evidence. No user-facing translation or municipal wording is
changed. Wiki behavior is unchanged, so no separate Wiki edit is needed.

## Independent review delta

The first full review at `3919e70` found no blocking production defect. The delta
adds the missing offline-engine decoy-bound mutation test, pins the existing
short-secret diagnostic policy, corrects the icon probe description to interior
columns, and moves this batch note out of the historical 0.4.0 release. Exact-head
CI and same-reviewer delta review remain required. Actual corners, TalkBack and
the extended keyboard matrix are still not claimed.


## Diagnostic residual risk and fixture provenance

Discovered sensitive strings of one to three characters are matched against whole
leaves globally. Embedded occurrences inside a longer nonsensitive leaf remain in
the diagnostic. This avoids destroying dates and counts, but it is a residual
privacy limitation, not a guarantee of all-echo removal. Explicitly supplied
credentials still use global substring removal, including short values. The
regression pins both behaviors; it does not approve publishing private diagnostics.

Settings test phone values use NANPA's fictitious non-working 555-0100..0199
range, with the +1 country code, rather than potentially assigned Israeli mobiles.
Source: https://www.nanpa.com/numbering/555-line-numbers . These isolated local
settings tests make no phone calls or municipal requests and accept international
numbers through the existing supported-phone validation. They no longer exercise
Israeli-mobile canonicalization, which remains in the dedicated input tests.
