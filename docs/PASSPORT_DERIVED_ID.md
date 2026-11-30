# Passport holders: derived city ID (v1)

Replaces the fixed placeholder 123456782. For a reporter without an Israeli ID, the app sends a value derived from the whole passport number.

1. Normalize: Unicode NFKC, keep letters and digits only, upper-case. "ab-123 45" and "AB12345" give the same value.
2. Hash: SHA-256 of `reporter-passport-id-v1:` + normalized text. Take the first 8 bytes as an unsigned big-endian number, modulo 10^7, left-padded to 7 digits.
3. Check digit: the standard Israeli ID check digit over `0` + the 7 digits. The 8-digit result is the 7 hash digits followed by the check digit.
4. Sent in the 9-digit ID field as `0` + the 8 digits. It always passes the city's check-digit validation.

Properties and limits:
- Deterministic: the same person always gets the same value.
- 10^7 possible values. Two passport holders collide by chance with probability about n^2 / 2*10^7 (about 50% at roughly 3,800 users).
- The 9-digit form is a valid Israeli ID number by construction. Whether it equals an assigned real ID depends on how many real IDs start with 0; we cannot measure that, so it is not "impossible", only a small and unquantified chance.
- It is a hash, not an ID, and the report text says so and shows the value.
- Passport numbers have little entropy, so the value should not be treated as secret.

Tests: `PassportDerivedIdTest` (known vectors, determinism, normalization, check digit).
