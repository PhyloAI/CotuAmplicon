"""D4 LOCK-state unit tests — registered as integrated-suite row D5
(FINAL-CLOSURE-01 WP04). Exercises run_r1_suite.check_d4() against isolated
fixture repositories; the real repository is used only as the source of the
LOCK-PROCEDURE document. Cases (new numbering per taskbook §VII — the
historical D1–D4 rows are untouched):

  D4a  State A: no LOCK + deferral declaration            -> expect PASS
  D4b  State B: valid Rocky LOCK + matching SHA sidecar   -> expect PASS
  D4c  State B truncated: no package URL lines            -> expect FAIL
  D4d  State B missing @EXPLICIT marker                   -> expect FAIL
  D4e  .LOCK.tmp residue next to a valid LOCK             -> expect FAIL
  D4f  SHA sidecar mismatch                               -> expect FAIL

Standalone:  python tests/r1/test_d4_lock_state.py [repo_root]
Exit 0 iff all cases behave as expected. Pure stdlib.
"""
from __future__ import annotations

import hashlib
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

LOCK_REL = "envs/cotu_amplicon_rocky96.LOCK"
GOOD_LOCK = (
    "# solved on: Rocky Linux 9.6 (Green Obsidian)\n"
    "# solved at: 2026-12-13T00:00:00Z\n"
    "# solver: conda 24.9.0\n"
    "@EXPLICIT\n"
    "https://conda.anaconda.org/conda-forge/linux-64/python-3.11.13-h9e4cc4f_0_cpython.conda\n"
    "https://conda.anaconda.org/bioconda/linux-64/vsearch-2.28.1-he991b0b.0.conda\n"
)


def _load_check_d4(repo_root: Path):
    sp = importlib.util.spec_from_file_location(
        "run_r1_suite_for_d5", repo_root / "tests" / "r1" / "run_r1_suite.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod.check_d4


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _mk_repo(tmp: str, lockdoc_src: Path) -> Path:
    root = Path(tmp)
    (root / "envs").mkdir(parents=True, exist_ok=True)
    shutil.copy(lockdoc_src, root / "envs" / "cotu_amplicon_rocky96.LOCK-PROCEDURE.md")
    (root / "envs" / "cotu_amplicon_rocky96.yml").write_text(
        "name: cotu_amplicon_v1\ndependencies://n  - python=3.11.13\n",
        encoding="utf-8", newline="\n")
    return root


def _place_lock(root: Path, body: str, sha_ok: bool = True) -> None:
    (root / LOCK_REL).write_text(body, encoding="utf-8", newline="\n")
    want = _sha(body.encode("utf-8")) if sha_ok else "0" * 64
    (root / (LOCK_REL + ".sha256")).write_text(
        f"{want}  cotu_amplicon_rocky96.LOCK\n", encoding="utf-8", newline="\n")


def run_all(repo_root: Path) -> tuple[int, int, list[str]]:
    repo_root = Path(repo_root).resolve()
    check_d4 = _load_check_d4(repo_root)
    lockdoc = repo_root / "envs" / "cotu_amplicon_rocky96.LOCK-PROCEDURE.md"
    truncated = ("# solved on: Rocky Linux 9.6\n# solved at: 2026-12-13T00:00:00Z\n"
                 "# solver: conda 24.9.0\n@EXPLICIT\n")
    no_marker = ("# solved on: Rocky Linux 9.6\n# solved at: 2026-12-13T00:00:00Z\n"
                 "# solver: conda 24.9.0\n"
                 "https://conda.anaconda.org/bioconda/linux-64/vsearch-2.28.1.conda\n")
    cases = [
        ("D4a", lambda r: None, "PASS"),
        ("D4b", lambda r: _place_lock(r, GOOD_LOCK, True), "PASS"),
        ("D4c", lambda r: _place_lock(r, truncated, True), "FAIL"),
        ("D4d", lambda r: _place_lock(r, no_marker, True), "FAIL"),
        ("D4e", lambda r: (_place_lock(r, GOOD_LOCK, True),
                           (r / (LOCK_REL + ".tmp")).write_text("partial", encoding="utf-8")),
         "FAIL"),
        ("D4f", lambda r: _place_lock(r, GOOD_LOCK, False), "FAIL"),
    ]
    npass = nfail = 0
    notes: list[str] = []
    for cid, setup, want in cases:
        tmp = tempfile.mkdtemp(prefix=f"d5_{cid}_")
        try:
            root = _mk_repo(tmp, lockdoc)
            setup(root)
            got, why = check_d4(root)
            if got == want:
                npass += 1
                print(f"[{cid}] behaves as expected ({want}): {why.splitlines()[0][:80]}")
            else:
                nfail += 1
                notes.append(f"{cid}: want {want} got {got} — {why}")
                print(f"[{cid}] MISMATCH — want {want} got {got}: {why}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return npass, nfail, notes


if __name__ == "__main__":
    rr = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    n, f, notes = run_all(rr)
    print(f"D5 lock-state tests: {n} pass / {f} fail")
    sys.exit(0 if f == 0 else 1)
