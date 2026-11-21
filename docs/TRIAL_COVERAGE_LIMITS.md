# Offline trial coverage and limits (#650)

`PYTHONPATH=scripts python -m unittest discover -s scripts -p "test_*.py"`
exercises synthetic controller, intake, journal, encrypted persistence, preparation,
and subprocess boundaries. Preparation explicitly retains legacy plaintext ZIP
compatibility; credentialed trial callers use the shared encrypted-only default.
No command here dispatches a workflow or calls the municipality.

`JAVA_HOME=/path/to/jdk17 sh gradlew -p api-bridge test` compiles the exact JVM
municipal sources and tests listed in api-bridge/build.gradle.kts. A green Python
mock test is not proof of HTTP behavior, Android lifecycle, emulator pixels,
real private repository CAS/create-only semantics, external writer fencing,
current municipal catalog policy, or activation authority. Android proof belongs
to the exact-head emulator checks and retained screenshots. Independent full-file
review is a separate merge requirement. Historical passing runs do not prove a
new head. None of these tests authorizes a live write.

## Preflight adapter boundary (#633)
The compiled bridge adapter's preflight sends prepare for every report, then
one login. Its local operation vocabulary excludes create and attach. Regression
tests invoke that production method and assert the complete operation sequence,
including early prepare refusal. This is reviewed trusted-code enforcement, not
a sandbox for an arbitrary adapter supplied by an untrusted caller. The inactive
controller cannot turn an unreviewed object into a read-only capability. Each live
caller still requires exact adapter review and all-claims-before-writes tests.

## Scale slice (#522)
An offline actual SQLite journal test executes the controller's maximum 50-report,
500-attachment fanout with unique synthetic identities and a mock API. It asserts
exact create/attach counts and no replay. This is an operation-count regression,
not an emulator timing, memory, image-decoding or transport 429/500 benchmark.
Issue #522 remains open for those measurements and per-PR numeric comparisons.
