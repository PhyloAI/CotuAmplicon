#!/usr/bin/env python3
"""R1 integrated regression suite (WP06 §6.1, sections A-E).

Taskbook COTUAMP-V1-ROCKY96-WORKFLOW-01-R1, §6.1:
  A  identifier/path safety   -> r1_identifier_safety_tests.py (15 tests)
  B  run-record integrity     -> r1_run_record_tests.py        (11 tests)
  C  output manifest          -> r1_output_manifest_tests.py   (7 tests)
  D  lock procedure           -> implemented here (D1..D4)
  E  repository metadata      -> implemented here (E1..E4)

QA status vocabulary (taskbook §6.5) — ONLY these five:
    PASS | FAIL | BLOCKED—INPUT | BLOCKED—ENVIRONMENT | NOT VERIFIED
No overall success percentage is computed. A section whose required test
prerequisites are missing is reported BLOCKED—ENVIRONMENT, never as PASS.

Exit code = number of FAIL rows. BLOCKED rows keep a non-zero-uncleared
record in the printed matrix and must be handled per §6.5.

Environment contract for the subprocess sub-suites (A/B/C):
  R1_WBPY     python executable the pipeline runs under      (required)
  R1_BASH     bash executable for run_pipeline.sh            (default: bash)
  R1_STUBS    directory of bash stub tools used by A/B       (required by A/B)
  R1_STUBVENV directory whose Scripts/bin holds vsearch/flash2/fastqc
              executables (required by C)
Python standard library only — no test dependencies are introduced.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent

RESULTS: list[tuple[str, str, str]] = []  # (id, status, detail)


def record(tid: str, status: str, detail: str = "") -> None:
    print(f"[{tid}] {status} — {detail}", flush=True)
    RESULTS.append((tid, status, detail))


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def repo_files(skip_vcs: bool = True) -> list[Path]:
    """All regular files in the working tree (relative paths), excluding .git."""
    out: list[Path] = []
    for root, dirs, files in os.walk(REPO):
        rel_root = Path(root).relative_to(REPO)
        if skip_vcs and ".git" in dirs:
            dirs.remove(".git")
        if "__pycache__" in dirs:
            dirs.remove("__pycache__")
        for f in files:
            if "__pycache__" in rel_root.parts:
                continue
            out.append(Path(rel_root / f))
    return sorted(out)


# ---------------------------------------------------------------- sub-suites
def run_subsuite(sec: str, script: str, required_env: dict[str, str],
                 label: str) -> None:
    missing = []
    for k, v in required_env.items():
        if not v:
            missing.append(f"{k} unset")
        elif k in ("R1_WBPY", "R1_STUBVENV", "R1_STUBS") and not Path(v).exists():
            missing.append(f"{k} path missing: {v}")
    if missing:
        record(sec, "BLOCKED—ENVIRONMENT",
               f"{label}: missing prerequisites: {'; '.join(missing)}")
        return
    proc = subprocess.run(
        [sys.executable, str(HERE / script)],
        cwd=REPO, capture_output=True, text=True)
    tail = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    m = re.search(r"(\d+) passed, (\d+) failed", tail)
    if m and int(m.group(2)) == 0 and proc.returncode == 0:
        record(sec, "PASS", f"{label}: {m.group(1)} passed, 0 failed "
                            f"(exit 0; script {script}, sha {sha256_file(HERE/script)[:12]}…)")
    elif m and int(m.group(2)) > 0:
        record(sec, "FAIL", f"{label}: {m.group(1)} passed, {m.group(2)} failed "
                            f"(exit {proc.returncode})")
    else:
        record(sec, "FAIL", f"{label}: unparseable summary; exit {proc.returncode}; "
                            f"tail={tail!r}")


# ---------------------------------------------------------------- section D
LOCKDOC = REPO / "envs" / "cotu_amplicon_rocky96.LOCK-PROCEDURE.md"


def check_d4(root: Path, lock_doc_text: str | None = None) -> tuple[str, str]:
    """LOCK-aware D4 (FINAL-CLOSURE-01 WP04 — bounded upgrade, registered).

    State A — before Rocky LOCK generation (historical semantics preserved):
      envs/cotu_amplicon_rocky96.LOCK absent; no stray lock artifacts; no
      @EXPLICIT-bearing data files; the procedure document declares generation
      deferred (WP08 runner). => PASS("State A").
    State B — after a real Rocky 9.6 LOCK was generated:
      the LOCK carries the procedure's metadata header (# solved on/at, # solver)
      and an @EXPLICIT marker followed by >= 1 package URL line; no .LOCK.tmp /
      .LOCK.tmp2 residue; no other lock artifacts; env yml files remain plain
      specs (no @EXPLICIT); the SHA-256 sidecar
      envs/cotu_amplicon_rocky96.LOCK.sha256 exists and matches; FILE_LIST.txt
      (when present) lists the LOCK. => PASS("State B").
    Anything else FAILs. Only test-program sources are exempt from the data
    scan (they reference the marker in case strings by design)."""
    lockdoc = root / "envs" / "cotu_amplicon_rocky96.LOCK-PROCEDURE.md"
    if not lockdoc.is_file():
        return "FAIL", f"missing {lockdoc.name}"
    text = lock_doc_text if lock_doc_text is not None else lockdoc.read_text(encoding="utf-8")

    files: list[Path] = []
    for r, dirs, fs in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for f in fs:
            files.append((Path(r) / f).relative_to(root))
    names = [str(q).replace("\\", "/") for q in files]

    lock_rel = "envs/cotu_amplicon_rocky96.LOCK"
    stray = [n for n in names
             if (n.endswith(".LOCK") or n.lower().endswith(".lock")) and n != lock_rel]
    residue = [n for n in names if re.search(r"\.LOCK\.tmp2?$", n)]

    scan: list[str] = []
    for q in files:
        n = str(q).replace("\\", "/")
        if q.name in ("run_r1_suite.py", "test_d4_lock_state.py"):
            continue  # these mention the marker in test strings
        if n == lock_rel:
            continue  # the State B lock itself is validated below
        fq = root / q
        if fq.stat().st_size > 2_000_000:
            continue
        if b"@EXPLICIT" in fq.read_bytes()[:200]:
            scan.append(n)

    yml_plain = not any(
        "@EXPLICIT" in (root / n).read_text(encoding="utf-8", errors="replace")
        for n in names if n.startswith("envs/") and n.endswith(".yml"))

    lock = root / lock_rel
    if not lock.is_file():
        declares = ("WP08" in text and ("not generated" in text.lower()
                    or "no lock file" in text.lower() or "remain" in text.lower()))
        ok = not stray and not scan and not residue and declares and yml_plain
        return ("PASS" if ok else "FAIL"), (
            "State A (pre-generation): no lock file in the repository; procedure "
            "document declares generation deferred to the Rocky 9.6 runner"
            if ok else f"State A violated — lock artifacts: {stray + residue}; "
                       f"@EXPLICIT data files: {scan}; deferral statement: {declares}; "
                       f"yml plain: {yml_plain}")

    # ---- State B ----
    lines = lock.read_text(encoding="utf-8", errors="replace").splitlines()
    expl_i = next((i for i, ln in enumerate(lines) if ln.strip() == "@EXPLICIT"), None)
    has_expl = expl_i is not None
    meta = all(any(ln.startswith(k) for ln in lines)
               for k in ("# solved on:", "# solved at:", "# solver:"))
    pkgs = [ln for ln in (lines[expl_i + 1:] if has_expl else [])
            if ln.strip() and not ln.strip().startswith("#")]
    side = root / (lock_rel + ".sha256")
    if side.is_file():
        parts = side.read_text(encoding="utf-8").split()
        want = parts[0].lower() if parts else ""
        got = sha256_file(lock)
        sha_ok = want == got
        sha_detail = "sidecar SHA matches" if sha_ok else f"sidecar SHA MISMATCH (got {got[:16]}…)"
    else:
        sha_ok, sha_detail = False, "SHA-256 registration sidecar missing"
    fl = root / "FILE_LIST.txt"
    fl_ok = True
    if fl.is_file():
        entries = [ln.strip() for ln in fl.read_text(encoding="utf-8").splitlines()
                   if ln.strip() and not ln.startswith("#")]
        fl_ok = lock_rel in entries
    ok = (has_expl and meta and bool(pkgs) and not residue and not stray
          and not scan and sha_ok and yml_plain and fl_ok)
    detail = (
        f"State B: LOCK valid (@EXPLICIT at line {expl_i + 1}, {len(pkgs)} package "
        "lines, metadata header present, no residue, no stray locks, yml plain, "
        "FILE_LIST includes LOCK" if ok else
        f"State B violated — @EXPLICIT: {has_expl}; metadata header: {meta}; "
        f"package lines: {len(pkgs)}; tmp residue: {residue}; stray locks: {stray}; "
        f"@EXPLICIT data files: {scan}; {sha_detail}; yml plain: {yml_plain}; "
        f"FILE_LIST includes LOCK: {fl_ok}")
    return ("PASS" if ok else "FAIL"), detail


def section_D() -> None:
    if not LOCKDOC.is_file():
        record("D1", "FAIL", f"missing {LOCKDOC.relative_to(REPO)}")
        for t in ("D2", "D3", "D4"):
            record(t, "NOT VERIFIED", "lock procedure document absent")
        return
    text = LOCKDOC.read_text(encoding="utf-8")

    # D1 — command syntax (must match the documented conda CLI usage)
    need = ["conda list", "--name", "--explicit",
            "conda create", "--file", "-y",
            "--format explicit", "@EXPLICIT",
            "output may be used by conda create --file"]
    miss = [tok for tok in need if tok not in text]
    bad_cmd = re.findall(r"(micromamba|conda-lock|pixi)\s+(create|install|list|run|activate|add)", text)
    ok = not miss and not bad_cmd
    record("D1", "PASS" if ok else "FAIL",
           "command syntax: all documented conda tokens present, no foreign-manager commands"
           if ok else f"missing tokens: {miss}; foreign commands: {bad_cmd}")

    # D2 — explicit lock-format consistency (temp-file assembly, ONE atomic
    # rename into the final .LOCK; yml specs must not masquerade as locks)
    mv_final = re.findall(r"mv\s+\S*LOCK\.tmp2\s+(\S*\.LOCK)\b", text)
    tmp_flow = (".LOCK.tmp" in text and ".LOCK.tmp2" in text
                and len(mv_final) == 1)
    yml_not_lock = not any("@EXPLICIT" in p.read_text(encoding="utf-8", errors="replace")
                           for p in REPO.glob("envs/*.yml"))
    ok = tmp_flow and yml_not_lock
    record("D2", "PASS" if ok else "FAIL",
           "explicit-format flow: header prepended on temp file, single atomic "
           "mv into envs/cotu_amplicon_rocky96.LOCK; yml files contain no @EXPLICIT"
           if ok else f"tmp_flow={tmp_flow} (mv_final={mv_final}), yml_not_lock={yml_not_lock}")

    # D3 — documentation consistency: the supported path names conda only.
    # Miniforge (the installer) and the MAMBA_VER installer-version variable
    # are legitimate; the forbidden tokens are the alternative MANAGERS.
    docs = [REPO / "README.md", REPO / "docs" / "01_installation_rocky96.md",
            REPO / "docs" / "06_troubleshooting.md",
            *sorted(REPO.glob("envs/*.yml"))]
    hits: list[str] = []
    for p in docs:
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\bmicromamba\b|\bconda-lock\b|\bpixi\b", line):
                hits.append(f"{p.name}:{i}")
    ok = not hits
    record("D3", "PASS" if ok else "FAIL",
           "README/docs/env-headers contain no micromamba/conda-lock/pixi references"
           if ok else f"stale manager references: {hits}")

    # D4 — LOCK-aware (FINAL-CLOSURE-01 WP04 bounded upgrade). Two legitimate
    # states; see check_d4(). Historical State A semantics are preserved verbatim
    # for the pre-Rocky condition; State B validates a real Rocky LOCK.
    st, why = check_d4(REPO, lock_doc_text=text)
    record("D4", st, why)


def section_D5() -> None:
    """D5 — D4 lock-state unit tests (FINAL-CLOSURE-01 WP04; new tests numbered
    separately per taskbook §VII, historical A–E rows untouched)."""
    try:
        import importlib.util
        tp = Path(__file__).with_name("test_d4_lock_state.py")
        spec = importlib.util.spec_from_file_location("test_d4_lock_state", tp)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        npass, nfail, notes = mod.run_all(REPO)
        record("D5", "PASS" if nfail == 0 else "FAIL",
               f"LOCK-state unit tests (D4a–D4f): {npass} pass / {nfail} fail"
               + (f"; problems: {notes}" if notes else ""))
    except Exception as exc:  # noqa: BLE001 — a broken test program IS a failure
        record("D5", "FAIL", f"test program error: {exc!r}")


# ---------------------------------------------------------------- section E
def section_E() -> None:
    # E1 — FILE_LIST completeness / determinism / self-consistency
    fl = REPO / "FILE_LIST.txt"
    if not fl.is_file():
        record("E1", "FAIL", "FILE_LIST.txt missing")
        return
    raw = fl.read_bytes()
    lines = raw.decode("utf-8").split("\n")
    entries = [ln for ln in lines if ln and not ln.startswith("#")]
    decl = next((int(ln.rsplit(":", 1)[1]) for ln in lines
                 if ln.startswith("# Total files listed:")), None)
    problems: list[str] = []
    if raw.count(b"\r"):
        problems.append("CRLF bytes present")
    if entries != sorted(entries, key=lambda s: s.encode("utf-8")):
        problems.append("entries not in LC_ALL=C byte order")
    if decl != len(entries):
        problems.append(f"declared total {decl} != {len(entries)} entries")
    if "FILE_LIST.txt" in entries:
        problems.append("FILE_LIST.txt lists itself")
    if ".gitignore" not in entries:
        problems.append("hidden .gitignore not listed")
    tree = {p.as_posix() for p in repo_files()} - {"FILE_LIST.txt"}
    missing = sorted(tree - set(entries))
    extra = sorted(set(entries) - tree)
    if missing:
        problems.append(f"files on disk not listed: {missing}")
    if extra:
        problems.append(f"listed but not on disk: {extra}")
    record("E1", "PASS" if not problems else "FAIL",
           f"FILE_LIST.txt: {len(entries)} entries, deterministic, complete, "
           "self-excluded, LF-only" if not problems else "; ".join(problems))

    # E2 — CITATION.cff validity (yaml library if importable, else a strict
    # structural parse; the four required properties are asserted either way)
    cit = (REPO / "CITATION.cff").read_text(encoding="utf-8")
    mode = "raw-structural"
    ok = True
    detail = ""
    try:
        import yaml  # type: ignore
        # Public-release semantics: the released CITATION carries a real
        # date-released (ISO calendar date, identical in both sections).
        d = yaml.safe_load(cit)
        both_dates = (str(d.get("date-released")),
                      str(d["preferred-citation"].get("date-released")))
        ok = (str(d["version"]) == "1.0.0"
              and str(d["preferred-citation"]["version"]) == "1.0.0"
              and both_dates[0] == both_dates[1]
              and re.fullmatch(r"\d{4}-\d{2}-\d{2}", both_dates[0]) is not None
              and [(a["family-names"], a["given-names"]) for a in d["authors"]]
                  == [("Liu", "Bin-Bin"), ("Xu", "Chao")])
        mode = "PyYAML"
        detail = "YAML parses; version 1.0.0 x2; date-released " + both_dates[0] + " x2 (matching); authors Liu Bin-Bin, Xu Chao"
    except ImportError:
        checks = [
            re.search(r'^version: "?1\.0\.0"?\s*$', cit, re.M),
            cit.count('version: "1.0.0"') == 2 or len(re.findall(r'version:\s*"?1\.0\.0"?', cit)) == 2,
            len(re.findall(r'^\s*date-released:\s*"?(\d{4}-\d{2}-\d{2})"?\s*$', cit, re.M)) == 2,
            cit.find("Bin-Bin") < cit.find("Chao"),
            "\t" not in cit,
        ]
        ok = all(checks)
        detail = "raw structural checks (PyYAML unavailable in this interpreter)"
    record("E2", "PASS" if ok else "FAIL", f"CITATION.cff valid ({mode}): {detail}"
           if ok else f"CITATION.cff check failed ({mode}): {detail}")

    # E3 — version consistency: 0.1.0 only in whitelisted historical files;
    # the CHANGELOG carries the single v1.0.0 release heading (no candidate
    # headings) and the CITATION carries its release date (both sections).
    hist_whitelist = {"CHANGELOG.md", "RELEASE-v0.1.0.md",
                      "RELEASE-V1.0.0-candidate.md", "Initial-project-structure.md"}
    # Excluded from the version-consistency scan (none of these ASSERTS a
    # software version; each merely names historical files or narrates):
    #   - the four historical documents (whitelist above);
    #   - path/checksum manifests (FILE_LIST.txt, SHA256SUMS.txt) which
    #     legitimately contain the filename RELEASE-v0.1.0.md;
    #   - this checker file (its own rule text);
    #   - **_GOVERNANCE/** governance evidence (package layers: R1_GOVERNANCE,
    #     BC01_GOVERNANCE, BR01_GOVERNANCE, RELEASE01_GOVERNANCE) whose reports
    #     quote version history as narrative. (RELEASE-01 generalization of the
    #     original R1_GOVERNANCE-only exclusion: package governance layers are
    #     by design NOT part of the published software surface; the scan of
    #     every published-surface file is unchanged. Register: RELEASE-01.)
    scan_skip = hist_whitelist | {"FILE_LIST.txt", "SHA256SUMS.txt",
                                  "run_r1_suite.py"}
    stray: list[str] = []
    for p in repo_files():
        if p.name in scan_skip or any(part.endswith("_GOVERNANCE") for part in p.parts):
            continue
        if p.suffix.lower() not in (
                ".md", ".cff", ".yml", ".yaml", ".txt", ".sh", ".py"):
            continue
        if "0.1.0" in (REPO / p).read_text(encoding="utf-8", errors="replace"):
            stray.append(p.as_posix())
    chg = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    # Public-release semantics: field-form check only (comments are not CFF
    # fields; E2 asserts the parsed form). The released tree carries exactly
    # one CHANGELOG release heading (v1.0.0), no pre-release candidate
    # headings anywhere, and a real date-released field in both CITATION
    # sections.
    hasdate = len(re.findall(
        r'^\s*date-released:\s*"?\d{4}-\d{2}-\d{2}"?\s*$',
        (REPO / "CITATION.cff").read_text(encoding="utf-8"), re.M)) == 2
    heads = ("## v1.0.0" in chg,
             "CANDIDATE" not in chg and "## v0.1.0" not in chg,
             hasdate)
    ok = not stray and all(heads)
    record("E3", "PASS" if ok else "FAIL",
           "0.1.0 confined to historical files; CHANGELOG carries the single "
           "v1.0.0 release heading and no candidate headings; CITATION carries "
           "date-released in both sections"
           if ok else f"stray 0.1.0 in {stray}; headings v1.0.0/no-candidate/date={heads}")

    # E4 — internal Markdown links resolve to existing files
    broken: list[str] = []
    checked = 0
    for p in (x for x in repo_files() if x.suffix.lower() == ".md"):
        md = REPO / p
        for m in re.finditer(r"\[[^\]]*\]\(([^)\s]+)\)", md.read_text(encoding="utf-8")):
            tgt = m.group(1).split("#", 1)[0]
            if not tgt or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", tgt) or tgt.startswith("/"):
                continue
            from urllib.parse import unquote
            checked += 1
            if not (md.parent / unquote(tgt)).resolve().exists():
                broken.append(f"{p}: {m.group(1)}")
    record("E4", "PASS" if not broken else "FAIL",
           f"all {checked} internal markdown links resolve"
           if not broken else f"broken links: {broken}")


def main() -> int:
    print(f"# R1 integrated suite @ {REPO}", flush=True)
    print(f"# python: {sys.executable}", flush=True)
    print(f"# git HEAD: {subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()}", flush=True)

    run_subsuite("A", "r1_identifier_safety_tests.py",
                 {"R1_WBPY": os.environ.get("R1_WBPY", ""),
                  "R1_STUBS": os.environ.get("R1_STUBS", "")},
                 "identifier safety (WP01)")
    run_subsuite("B", "r1_run_record_tests.py",
                 {"R1_WBPY": os.environ.get("R1_WBPY", ""),
                  "R1_STUBS": os.environ.get("R1_STUBS", "")},
                 "run-record integrity (WP02)")
    run_subsuite("C", "r1_output_manifest_tests.py",
                 {"R1_WBPY": os.environ.get("R1_WBPY", ""),
                  "R1_STUBVENV": os.environ.get("R1_STUBVENV", "")},
                 "output manifest (WP03)")
    section_D()
    section_D5()
    section_E()

    n_fail = sum(1 for _, s, _ in RESULTS if s == "FAIL")
    counts = {v: sum(1 for _, s, _ in RESULTS if s == v)
              for v in ("PASS", "FAIL", "BLOCKED—INPUT",
                        "BLOCKED—ENVIRONMENT", "NOT VERIFIED")}
    print("\n==== R1 integrated suite matrix ====")
    for tid, s, d in RESULTS:
        print(f"{tid:6s} {s:22s} {d.splitlines()[0][:90]}")
    print("---- status counts (no overall percentage, per §6.5): " +
          " | ".join(f"{k} {v}" for k, v in counts.items()))
    return n_fail


if __name__ == "__main__":
    sys.exit(main())
