# Reviewed disclosure lines

Android uses the same leading-character rule when detecting and checking the current passport/foreign-phone disclosure. Leading whitespace and Unicode FORMAT characters are ignored for the comparison only. The exact reviewed report text is still sent unchanged.

This is not a loose text match: the number of recognized disclosure lines and their set must exactly match the current profile disclosure. Stale profiles, extra or duplicate lines, trailing changes and interior format characters remain refused. It does not change the compatibility values, disclosure wording or contact policy in `PassportSubmission`.

The regression tests in `SubmissionCoordinatorTest` exercise passport-only, foreign-phone-only and combined profiles with synthetic values. Correct prefixed lines must reach the mock transport unchanged. Stale/extra/changed disclosure cases must remain blocked, with stale profiles refused before login. This is a comparison fix, not a live activation or municipal-contract claim. See issue #766.
