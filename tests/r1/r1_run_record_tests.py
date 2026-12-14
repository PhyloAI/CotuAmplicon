#!/usr/bin/env python3
"""R1-WP02 run-record integrity tests (R1 regression suite, part B).

Implements the 8 mandatory tests of the R1 taskbook WP02 section 2.6 plus
extra guards for the removed .retry appendage and atomic metadata writes.

The win development host deliberately produces a SYNTHETIC interrupted run:
the stub vsearch is not launchable by Windows Python, so a single-mode
pipeline stops at 06_consensus with a complete partial record and NO
RUN_COMPLETED marker — exactly the interrupted state the policy must
protect. "Accepted" therefore means: guard passed, outdir + run_record
created, all metadata files present, stage rows recorded, and no refusal
diagnostic emitted.

Env: R1_WBPY, R1_BASH, R1_STUBS (same contract as part A).
Exit code = number of failed tests.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WBPY = os.environ["R1_WBPY"]
BASH = os.environ.get("R1_BASH", "bash")
STUBS = os.environ.get("R1_STUBS", "")
PIPELINE = REPO / "workflow" / "run_pipeline.sh"
DEMO = REPO / "demo" / "input"

RESULTS = []
META = ["input_manifest.tsv", "config_snapshot.yaml", "software_versions.txt",
        "command.txt", "stage_status.tsv"]


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""), flush=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_state(root: Path):
    if not root.exists():
        return None
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        rel = d.relative_to(root).as_posix()
        if rel != ".":
            state[rel + "/"] = "dir"
        for fn in filenames:
            f = d / fn
            state[f.relative_to(root).as_posix()] = sha256_file(f)
    return state


def _posix(p: str) -> str:
    # Git-Bash reliably resolves POSIX-form PATH elements (empirical lesson:
    # Windows-form elements inside an injected PATH can be skipped).
    p = p.replace("\\", "/")
    if len(p) >= 2 and p[1] == ":":
        p = "/" + p[0].lower() + p[2:]
    return p


def run_pipeline(args, cwd: Path):
    env = dict(os.environ)
    # Convert the WHOLE inherited PATH: Git-Bash parses the entire string as
    # one format (Windows ";" vs Unix ":"); mixed formats silently drop dirs.
    inherited = [_posix(q) for q in env.get("PATH", "").split(";") if q]
    bash_dir = _posix(os.path.dirname(BASH))
    env["PATH"] = ":".join([_posix(p) for p in (STUBS, str(Path(WBPY).parent), bash_dir) if p]
                           + inherited)
    return subprocess.run([BASH, "--norc", "--noprofile", "-c",
                           'exec "' + PIPELINE.as_posix() + '" "$@"', "run_pipeline"] + args,
                          capture_output=True, text=True, env=env, cwd=str(cwd))


def single_args(outdir: str):
    return ["--r1", "in_R1.fastq", "--r2", "in_R2.fastq",
            "--barcode", "barcode.csv", "--primer", "primer.csv",
            "--outdir", outdir]


def accepted(run, outdir: Path):
    out = run.stdout + run.stderr
    refused = ("holds a COMPLETED" in out or "holds an INTERRUPTED" in out
               or "is NOT empty" in out or "input validation failed" in out)
    ok = (not refused and outdir.is_dir()
          and all((outdir / "run_record" / m).is_file() for m in META))
    return ok, refused


def main() -> int:
    scratch = Path(tempfile.mkdtemp(prefix="r1_wp02_"))
    print(f"[env] scratch={scratch}", flush=True)
    shutil.copy(DEMO / "demo_R1.fastq", scratch / "in_R1.fastq")
    shutil.copy(DEMO / "demo_R2.fastq", scratch / "in_R2.fastq")
    shutil.copy(DEMO / "barcode.csv", scratch / "barcode.csv")
    shutil.copy(DEMO / "primer.csv", scratch / "primer.csv")

    # RR-T1: NEW output directory -> accepted
    r = run_pipeline(single_args("out_t1"), scratch)
    ok, refused = accepted(r, scratch / "out_t1")
    interrupted = (scratch / "out_t1" / "run_record").is_dir() and \
                  not (scratch / "out_t1" / "run_record" / "RUN_COMPLETED").exists()
    record("RR-T1 new outdir accepted", ok and interrupted,
           f"rc={r.returncode} refused={refused} interrupted_state={interrupted}")

    # RR-T2: EXISTING EMPTY directory -> accepted
    (scratch / "out_t2").mkdir()
    r = run_pipeline(single_args("out_t2"), scratch)
    ok, refused = accepted(r, scratch / "out_t2")
    record("RR-T2 existing EMPTY dir accepted", ok, f"rc={r.returncode} refused={refused}")

    # RR-T3: EXISTING NON-EMPTY directory (foreign file, no run_record) ->
    # rejected with zero change
    (scratch / "out_t3").mkdir()
    (scratch / "out_t3" / "foreign.txt").write_text("foreign", newline="")
    tree_before = tree_state(scratch / "out_t3")
    r = run_pipeline(single_args("out_t3"), scratch)
    out = r.stdout + r.stderr
    ok = (r.returncode != 0 and "is NOT empty" in out
          and tree_state(scratch / "out_t3") == tree_before)
    record("RR-T3 existing NON-EMPTY dir rejected zero-change", ok, f"rc={r.returncode}")

    # RR-T4: EXISTING INCOMPLETE run record (from RR-T1's deliberate
    # interrupted synthetic run) -> rejected, zero change
    t4 = scratch / "out_t1"
    tree_before = tree_state(t4)
    r = run_pipeline(single_args("out_t1"), scratch)
    out = r.stdout + r.stderr
    ok = (r.returncode != 0 and "INTERRUPTED run record" in out
          and "immutable execution record" in out
          and tree_state(t4) == tree_before)
    record("RR-T4 interrupted run record rejected zero-change", ok, f"rc={r.returncode}")

    # RR-T5: EXISTING COMPLETED run record -> rejected, zero change
    (t4 / "run_record" / "RUN_COMPLETED").write_text("2026-01-01T00:00:00Z\n", newline="")
    tree_before = tree_state(t4)
    r = run_pipeline(single_args("out_t1"), scratch)
    out = r.stdout + r.stderr
    ok = (r.returncode != 0 and "COMPLETED run" in out and tree_state(t4) == tree_before)
    record("RR-T5 completed run record rejected zero-change", ok, f"rc={r.returncode}")

    # RR-T6: RETRY via a NEW output directory -> accepted
    r = run_pipeline(single_args("out_t6"), scratch)
    ok, refused = accepted(r, scratch / "out_t6")
    record("RR-T6 retry with NEW outdir accepted", ok, f"rc={r.returncode} refused={refused}")

    # RR-T7: interrupted METADATA byte-identical after rejection
    # (re-reject out_t1, comparing the four metadata files explicitly)
    meta_before = {m: sha256_file(t4 / "run_record" / m) for m in META[:4]}
    run_pipeline(single_args("out_t1"), scratch)
    meta_after = {m: sha256_file(t4 / "run_record" / m) for m in META[:4]}
    record("RR-T7 interrupted metadata byte-identical after rejection",
           meta_before == meta_after, "")

    # RR-T8: interrupted STAGE LOGS byte-identical after rejection
    logs = sorted((t4 / "run_record").glob("*.log"))
    logs_before = {p.name: sha256_file(p) for p in logs}
    run_pipeline(single_args("out_t1"), scratch)
    logs_after = {p.name: sha256_file(p) for p in sorted((t4 / "run_record").glob("*.log"))}
    record("RR-T8 interrupted stage logs byte-identical after rejection",
           logs_before == logs_after and len(logs_before) > 0, f"n_logs={len(logs_before)}")

    # Extra A: .retry appendage fully removed. The STRING may legitimately
    # appear in explanatory comments; it must be absent from all
    # non-comment code lines, and no record may contain .retry files.
    code_lines = [l for l in PIPELINE.read_text().splitlines()
                  if l.strip() and not l.strip().startswith("#")]
    src_code_retry = any(".retry" in l for l in code_lines)
    no_retry_files = not any(".retry" in p.name for d in ("out_t1", "out_t2", "out_t6")
                             for p in (scratch / d / "run_record").glob("*"))
    record("RR-X1 .retry behavior removed (code + records)",
           not src_code_retry and no_retry_files,
           f"code_retry={src_code_retry} retry_files={not no_retry_files}")

    # Extra B: atomic-write hygiene — no .tmp leftovers in any record
    tmps = [p for d in ("out_t1", "out_t2", "out_t6")
            for p in (scratch / d / "run_record").glob("*.tmp")]
    record("RR-X2 no .tmp leftovers after runs", not tmps, str([p.name for p in tmps]))

    # Extra C: command.txt preserves the FULL original invocation
    cmd = (scratch / "out_t6" / "run_record" / "command.txt").read_text()
    record("RR-X3 command.txt keeps full original args",
           "--outdir out_t6" in cmd and "--r1 in_R1.fastq" in cmd, cmd.strip()[:90])

    shutil.rmtree(scratch, ignore_errors=True)
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n==== R1-WP02 run-record integrity: {len(RESULTS) - len(failed)} passed, "
          f"{len(failed)} failed ====")
    for n in failed:
        print("FAILED:", n)
    return len(failed)


if __name__ == "__main__":
    sys.exit(main())
