#!/usr/bin/env python3
"""R1-WP01 identifier-safety tests (R1 regression suite, part A).

Covers the mandatory tests of the R1 taskbook WP01 section 1.6, extended by
R1-BC01 WP03 with the whitespace-policy tests T14-T22 (raw-CSV whitespace
rejection, genuine-empty skip preservation, dual entry-point coverage). Every
rejection test additionally verifies the zero-change contract:
  * non-zero exit code + diagnostic identifying file/field/row;
  * no output directory created when it did not exist;
  * complete before/after tree comparison (SHA-256 per file) when the
    output root pre-existed with foreign content;
  * no new file written anywhere under the scratch root outside the
    intended output roots (before/after directory-set diff).

Pure Python standard library. Runtime paths are injected via environment:
  R1_WBPY   venv python (biopython/regex/pyyaml) used to run divide/pipeline
  R1_BASH   bash executable for run_pipeline.sh tests
  R1_STUBS  directory containing fastqc/flash2/vsearch stubs (pipeline tests)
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
DIVIDE = REPO / "scripts" / "divide_amplicons.py"
PIPELINE = REPO / "workflow" / "run_pipeline.sh"
DEMO = REPO / "demo" / "input"

RESULTS = []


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
    """Complete tree snapshot: relpath -> sha256 ('dir' for dirs; None if absent)."""
    if not root.exists():
        return None
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        rel_d = d.relative_to(root).as_posix()
        if rel_d != ".":
            state[rel_d + "/"] = "dir"
        for fn in filenames:
            f = d / fn
            state[f.relative_to(root).as_posix()] = sha256_file(f)
    return state


def file_set(root: Path):
    return {str(Path(dp) / fn) for dp, _, fns in os.walk(root) for fn in fns}


def run_divide(barcode: Path, primer: Path, merged: Path, outdir: Path, config: Path):
    return subprocess.run(
        [WBPY, str(DIVIDE), str(merged), "-b", str(barcode), "-p", str(primer),
         "-o", str(outdir), "--config", str(config)],
        capture_output=True, text=True)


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
    bash_cmd = ['exec "' + PIPELINE.as_posix() + '" "$@"', "run_pipeline"] + args
    return subprocess.run([BASH, "--norc", "--noprofile", "-c", bash_cmd[0], bash_cmd[1],
                           *[a for a in bash_cmd[2:]]],
                          capture_output=True, text=True, env=env, cwd=str(cwd))


def reject_case(tag: str, bad_value: str, scratch: Path, field: str):
    """Inject one bad identifier into sample/gene column -> REJECT + zero change."""
    merged, cfg = scratch / "in_MERGED.fastq", scratch / "config.yaml"
    table = scratch / ("barcode.csv" if field == "sample" else "primer.csv")
    extra = f"AAAAAAAA,{bad_value}\n" if field == "sample" else f"{bad_value},ACGGT,AAACC\n"
    table.write_text(table.read_text().rstrip("\n") + "\n" + extra, newline="")

    # (a) output root did NOT exist before -> must not be created
    out_absent = scratch / f"out_{tag}_absent"
    files_before = file_set(scratch)
    r1 = run_divide(scratch / "barcode.csv", scratch / "primer.csv", merged, out_absent, cfg)
    leak1 = file_set(scratch) - files_before
    ok_a = (r1.returncode != 0 and "IDENTIFIER ERROR" in r1.stderr
            and not out_absent.exists() and not leak1)

    # (b) output root pre-existed with foreign content -> must be byte-identical
    out_pre = scratch / f"out_{tag}_pre"
    (out_pre / "BARCODE").mkdir(parents=True)
    (out_pre / "BARCODE" / "sentinel.txt").write_text("pre-existing foreign file", newline="")
    tree_before = tree_state(out_pre)
    files_before2 = file_set(scratch)
    r2 = run_divide(scratch / "barcode.csv", scratch / "primer.csv", merged, out_pre, cfg)
    tree_after = tree_state(out_pre)
    leak2 = file_set(scratch) - files_before2
    ok_b = (r2.returncode != 0 and "IDENTIFIER ERROR" in r2.stderr
            and tree_before == tree_after and not leak2)

    diag = f"rc={r1.returncode}/{r2.returncode}"
    if not ok_a:
        diag += f" | A: out_exists={out_absent.exists()} leak={sorted(leak1)[:3]}" \
                f" diag_msg={'IDENTIFIER ERROR' in r1.stderr} stderr_tail={r1.stderr[-300:]!r}"
    if not ok_b:
        diag += f" | B: tree_eq={tree_before == tree_after} leak={sorted(leak2)[:3]}" \
                f" stderr_tail={r2.stderr[-300:]!r}"
    record(tag, ok_a and ok_b, diag)
    # restore pristine demo tables for the next case
    shutil.copy(DEMO / "barcode.csv", scratch / "barcode.csv")
    shutil.copy(DEMO / "primer.csv", scratch / "primer.csv")


def main() -> int:
    scratch = Path(tempfile.mkdtemp(prefix="r1_wp01_"))
    print(f"[env] scratch={scratch}\n[env] WBPY={WBPY}\n[env] BASH={BASH}\n[env] STUBS={STUBS}",
          flush=True)

    # shared fixtures from the repo demo (config keeps the demo mismatch policy)
    shutil.copy(DEMO / "demo_MERGED.fastq", scratch / "in_MERGED.fastq")
    shutil.copy(DEMO / "barcode.csv", scratch / "barcode.csv")
    shutil.copy(DEMO / "primer.csv", scratch / "primer.csv")
    shutil.copy(DEMO / "config.yaml", scratch / "config.yaml")

    # T01 normal alphanumeric identifiers -> PASS (full divide run)
    r = run_divide(scratch / "barcode.csv", scratch / "primer.csv",
                   scratch / "in_MERGED.fastq", scratch / "out_T01", scratch / "config.yaml")
    ok = r.returncode == 0 and (scratch / "out_T01" / "divide_summary.tsv").is_file()
    record("T01 alphanumeric identifiers PASS", ok, f"rc={r.returncode}")

    # T02 underscore + hyphen identifiers -> PASS
    bc = scratch / "barcode.csv"
    bc.write_text(bc.read_text().rstrip("\n") + "\nAAAAAAAA,S_1-2\n", newline="")
    r = run_divide(bc, scratch / "primer.csv", scratch / "in_MERGED.fastq",
                   scratch / "out_T02", scratch / "config.yaml")
    record("T02 underscore/hyphen identifiers PASS", r.returncode == 0, f"rc={r.returncode}")

    # T03 normal period inside identifiers (sample AND gene) -> PASS
    pr = scratch / "primer.csv"
    bc.write_text(bc.read_text().rstrip("\n") + "\nCCCCCCCC,S.a-1\n", newline="")
    pr.write_text(pr.read_text().rstrip("\n") + "\nIT.S,GGGGG,TTTTT\n", newline="")
    r = run_divide(bc, pr, scratch / "in_MERGED.fastq", scratch / "out_T03", scratch / "config.yaml")
    record("T03 normal period within identifier PASS", r.returncode == 0, f"rc={r.returncode}")
    shutil.copy(DEMO / "barcode.csv", bc)
    shutil.copy(DEMO / "primer.csv", pr)

    # T04..T08 rejection matrix, each with zero-change tree verification
    reject_case("T04", "../outside", scratch, "sample")
    reject_case("T05", "../../outside", scratch, "sample")
    reject_case("T06", "/etc/passwd", scratch, "sample")
    reject_case("T07", "evil\\payload", scratch, "sample")
    reject_case("T08", "A B", scratch, "sample")
    reject_case("T08b", "..", scratch, "gene")

    # T09 empty identifier -> existing skip policy preserved (NOT rejected)
    bc.write_text(bc.read_text().rstrip("\n") + "\nGGGGGGGG,\n", newline="")  # sample empty
    r = run_divide(bc, scratch / "primer.csv", scratch / "in_MERGED.fastq",
                   scratch / "out_T09", scratch / "config.yaml")
    ok = r.returncode == 0 and "IDENTIFIER ERROR" not in r.stderr
    record("T09 empty sample row: existing skip policy preserved", ok, f"rc={r.returncode}")
    shutil.copy(DEMO / "barcode.csv", bc)

    # T10 duplicate lane name -> REJECT, outdir not created.
    # Relative read paths keep the lane spec colon-free; cwd is the scratch dir.
    fake = scratch / "fake_R1.fastq"
    fake.write_text("@x\nA\n+\nI\n", newline="")
    spec = "L001:fake_R1.fastq:fake_R1.fastq"
    r = run_pipeline(["--lane", spec, "--lane", spec,
                      "--barcode", "barcode.csv", "--primer", "primer.csv",
                      "--outdir", "out_T10"], scratch)
    ok = (r.returncode != 0 and "duplicate lane name" in (r.stderr + r.stdout)
          and not (scratch / "out_T10").exists())
    record("T10 duplicate lane name REJECT (no outdir)", ok,
           f"rc={r.returncode}" + ("" if ok else f" out={(r.stdout + r.stderr)[-400:]!r}"))

    # T11 malformed lane specification (2 fields) -> REJECT, outdir not created
    r = run_pipeline(["--lane", "L001:only_one_field",
                      "--barcode", "barcode.csv", "--primer", "primer.csv",
                      "--outdir", "out_T11"], scratch)
    ok = (r.returncode != 0 and "malformed specification" in (r.stderr + r.stdout)
          and not (scratch / "out_T11").exists())
    record("T11 malformed lane specification REJECT (no outdir)", ok,
           f"rc={r.returncode}" + ("" if ok else f" out={(r.stdout + r.stderr)[-400:]!r}"))

    # T11b lane name violating the identifier policy -> REJECT before outdir
    r = run_pipeline(["--lane", "../evil:fake_R1.fastq:fake_R1.fastq",
                      "--barcode", "barcode.csv", "--primer", "primer.csv",
                      "--outdir", "out_T11b"], scratch)
    ok = (r.returncode != 0 and "IDENTIFIER ERROR" in (r.stderr + r.stdout)
          and not (scratch / "out_T11b").exists())
    record("T11b lane-name identifier policy REJECT (no outdir)", ok,
           f"rc={r.returncode}" + ("" if ok else f" out={(r.stdout + r.stderr)[-400:]!r}"))

    # T12 duplicate barcode mapping -> existing last-wins policy preserved
    demo_rows = (DEMO / "barcode.csv").read_text().strip().splitlines()
    s3_bc, s3_name = demo_rows[3].split(",")[:2]  # S3 data row of the demo table
    bc.write_text("\n".join(demo_rows) + f"\n{s3_bc},ZLAST\n", newline="")
    r = run_divide(bc, scratch / "primer.csv", scratch / "in_MERGED.fastq",
                   scratch / "out_T12", scratch / "config.yaml")
    bar = scratch / "out_T12" / "BARCODE"
    ok = (r.returncode == 0 and "last-wins" in r.stderr
          and (bar / "ZLAST.fastq").is_file() and not (bar / f"{s3_name}.fastq").exists())
    record("T12 duplicate barcode last-wins preserved", ok,
           f"rc={r.returncode} ZLAST={(bar / 'ZLAST.fastq').is_file()} {s3_name}.absent="
           f"{not (bar / (s3_name + '.fastq')).exists()}")
    shutil.copy(DEMO / "barcode.csv", bc)

    # T13 composite <sample>-<gene> collision -> REJECT before processing:
    # sample "A-B" x gene "C" and sample "A" x gene "B-C" both map to A-B-C.fastq
    bc.write_text("barcode,sample\nAAAAAAAA,A-B\nCCCCCCCC,A\n", newline="")
    pr.write_text("gene,forward,reverse\nC,AGGGT,CCCAA\nB-C,AGGCT,CCCAC\n", newline="")
    files_before = file_set(scratch)
    r = run_divide(bc, pr, scratch / "in_MERGED.fastq", scratch / "out_T13", scratch / "config.yaml")
    leak = file_set(scratch) - files_before
    ok = (r.returncode != 0 and "composite output filename collision" in r.stderr
          and not (scratch / "out_T13").exists() and not leak)
    record("T13 composite filename collision REJECT", ok, f"rc={r.returncode}")

    # ---- R1-BC01 WP03: whitespace policy tests (taskbook 5.2). Same
    # reject_case harness => identical zero-change contract (5.3): non-zero
    # exit + IDENTIFIER ERROR + absent outdir untouched + sentinel tree
    # byte-identical + no stray files. Raw CSV input, no function-level probes.
    reject_case("T14", " S1", scratch, "sample")   # leading whitespace
    reject_case("T15", "S1 ", scratch, "sample")   # trailing whitespace
    reject_case("T16", "   ", scratch, "sample")   # whitespace-only != empty
    reject_case("T17", " G1", scratch, "gene")
    reject_case("T18", "G1 ", scratch, "gene")
    reject_case("T19", "   ", scratch, "gene")

    # T20/T21: genuine (zero-length) empty fields keep the existing skip policy
    bc.write_text(bc.read_text().rstrip("\n") + "\nGGGGGGGG,\n", newline="")
    r = run_divide(bc, scratch / "primer.csv", scratch / "in_MERGED.fastq",
                   scratch / "out_T20", scratch / "config.yaml")
    ok = r.returncode == 0 and "IDENTIFIER ERROR" not in r.stderr
    record("T20 empty sample row: skip policy preserved (BC01 re-check)", ok, f"rc={r.returncode}")
    shutil.copy(DEMO / "barcode.csv", bc)
    pr.write_text(pr.read_text().rstrip("\n") + "\n,ACGGT,AAACC\n", newline="")
    r = run_divide(bc, pr, scratch / "in_MERGED.fastq",
                   scratch / "out_T21", scratch / "config.yaml")
    ok = r.returncode == 0 and "IDENTIFIER ERROR" not in r.stderr
    record("T21 empty gene row: skip policy preserved (BC01 re-check)", ok, f"rc={r.returncode}")
    shutil.copy(DEMO / "primer.csv", pr)

    # T22 second entry point (taskbook 5.4 B): run_pipeline.sh pre-flight uses
    # the SAME validator on the SAME tables -> reject before outdir creation.
    bc.write_text(bc.read_text().rstrip("\n") + "\nAAAAAAAA, S1\n", newline="")
    shutil.copy(bc, scratch / "pipeline_barcode.csv")
    r = run_pipeline(["--lane", "L001:fake_R1.fastq:fake_R1.fastq",
                      "--barcode", "pipeline_barcode.csv", "--primer", "primer.csv",
                      "--outdir", "out_T22"], scratch)
    ok = (r.returncode != 0 and "IDENTIFIER ERROR" in (r.stderr + r.stdout)
          and not (scratch / "out_T22").exists())
    record("T22 whitespace sample REJECT via run_pipeline pre-flight (shared validator)", ok,
           f"rc={r.returncode}" + ("" if ok else f" out={(r.stdout + r.stderr)[-400:]!r}"))
    shutil.copy(DEMO / "barcode.csv", bc)

    shutil.rmtree(scratch, ignore_errors=True)
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n==== R1-WP01 identifier-safety: {len(RESULTS) - len(failed)} passed, "
          f"{len(failed)} failed ====")
    for n in failed:
        print("FAILED:", n)
    return len(failed)


if __name__ == "__main__":
    sys.exit(main())
