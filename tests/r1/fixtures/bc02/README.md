# BC02 fixtures

`verify_versions_substring_legacy.sh` is an archived copy (with header banner only;
body verbatim from commit 61e882d) of the pre-BC02 substring checker, kept solely as
a regression fixture so tests can prove the old implementation wrongly accepted
3.11.130 / 2.28.10 / 0.12.10 / 2.2.001 and the new one rejects them.
Not an environment check. Do not modify the body.
