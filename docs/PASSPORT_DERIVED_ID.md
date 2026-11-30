# Passport holders: derived city ID (v3)

Replaces the fixed placeholder 123456782. For a reporter without an Israeli ID, the app sends a 9-digit value derived from the whole passport number.

1. Normalize: Unicode NFKC, keep letters and digits only, upper-case. "ab-123 45" and "AB12345" give the same value.
2. Hash: SHA-256 of `reporter-passport-id-v3:` + normalized text. Take the first 8 bytes as an unsigned big-endian number, modulo 8*10^7. The quotient by 10^7 (0 to 7) picks the first digit from `01456789` (2 and 3 are skipped); the remainder gives the other 7 digits, left-padded. That is still 8 hash digits.
3. Check digit: the standard Israeli ID check digit over those 8 digits, appended as the 9th digit.
4. Sent as the 9-digit ID. It always passes the city's check-digit validation.

Properties and limits:
- Deterministic: the same person always gets the same value.
- 8*10^7 possible values. Two passport holders collide by chance with probability about n^2 / 1.6*10^8 (about 50% at roughly 10,000 users).
- Because it is checksum-valid by construction, it looks like any valid Israeli ID. The owner states that most real IDs start with 2 or 3, so those first digits are never produced. If, say, 5 to 10 percent of roughly 10 million assigned IDs start with another digit (an assumption, not measured), that is 0.5 to 1 million real IDs among the 8*10^7 possible values: about 0.6 to 1.2 percent chance that a derived value equals a real ID. Without the 2/3 exclusion it was about 10 percent. The report text discloses that the number is derived and not an ID.
- It is a hash, not an ID. Passport numbers have little entropy, so the value should not be treated as secret.

Tests: `PassportDerivedIdTest` (known vectors computed independently, determinism, normalization, check digit).
