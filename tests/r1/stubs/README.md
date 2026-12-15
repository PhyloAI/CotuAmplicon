# R1 test stubs (Windows development host only)

These stubs exist so the full pipeline can be exercised end-to-end on the
Windows development host. `scripts/consensus_pick.py` invokes `vsearch`
through shell-free subprocess lists; Windows Python cannot launch the
extensionless bash-shebang stubs originally used in earlier development-domain runs (WinError 2).

Install into an ISOLATED venv (never into the scientific environment):

```bash
python -m venv <stub-venv>
<stub-venv>/Scripts/python -m pip install tests/r1/stubs
```

This produces `vsearch.exe`, `flash2.exe`, `fastqc.exe` in the stub venv's
Scripts directory (standard pip console-script launchers; no compiler is
needed — the framework C# compiler is blocked by the sandbox policy, which
is why the exe wrappers come from pip rather than a compiled shim).

Behavior is a 1:1 port of the accepted development-domain bash stubs: same
output files, same bytes, same exit codes.

SCOPE LIMIT (governance): these stubs test ORCHESTRATION ONLY. Real
vsearch/flash2/fastqc scientific behavior is pinned by
`envs/cotu_amplicon_rocky96.yml` and verified exclusively on the Rocky
Linux 9.6 reference target, as a separate target-platform validation. No scientific claim may ever cite a
stub run.
