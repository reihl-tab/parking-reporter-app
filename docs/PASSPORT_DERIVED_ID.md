# Passport holders: derived city ID (v2)

Replaces the fixed placeholder 123456782. For a reporter without an Israeli ID, the app sends a 9-digit value derived from the whole passport number.

1. Normalize: Unicode NFKC, keep letters and digits only, upper-case. "ab-123 45" and "AB12345" give the same value.
2. Hash: SHA-256 of `reporter-passport-id-v2:` + normalized text. Take the first 8 bytes as an unsigned big-endian number, modulo 10^8, left-padded to 8 digits.
3. Check digit: the standard Israeli ID check digit over those 8 digits, appended as the 9th digit.
4. Sent as the 9-digit ID. It always passes the city's check-digit validation.

Properties and limits:
- Deterministic: the same person always gets the same value.
- 10^8 possible values. Two passport holders collide by chance with probability about n^2 / 2*10^8 (about 50% at roughly 12,000 users).
- Because it is checksum-valid by construction, it looks like any valid Israeli ID. Valid IDs are about 1 in 10 of all 9-digit numbers, and real assigned IDs occupy roughly a tenth of that valid space (estimate, not measured), so a given derived value may equal a real person's ID with a chance of about 10%. This is not "very unlikely"; the report text discloses that the number is derived and not an ID.
- It is a hash, not an ID. Passport numbers have little entropy, so the value should not be treated as secret.

Tests: `PassportDerivedIdTest` (known vectors computed independently, determinism, normalization, check digit).
