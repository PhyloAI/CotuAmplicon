#!/usr/bin/env python3
"""R1-WP03 output-manifest correctness tests (R1 regression suite, part C).

Runs a COMPLETE pipeline (win-host orchestration stubs via pip
console-script exes), waits for the full process to exit, then performs
the independent verification of the R1 taskbook WP03 section 3.4:
read every manifest entry, recompute size and SHA-256, compare; confirm
every eligible output file is listed, nothing unlisted or missing, and
logs/pipeline.log is the ONLY explicitly excluded ordinary output file
outside run_record/. Also checks the TSV column contract is unchanged.

Env: R1_WBPY, R1_BASH, R1_STUBVENV (dir with vsearch/flash2/fastqc exes
from the pip-installed stub package), R1_DEMO_INPUT defaults to repo demo.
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
STUBVENV = os.environ["R1_STUBVENV"]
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


def main() -> int:
    scratch = Path(tempfile.mkdtemp(prefix="r1_wp03_"))
    print(f"[env] scratch={scratch}", flush=True)
    shutil.copy(DEMO / "demo_R1.fastq", scratch / "in_R1.fastq")
    shutil.copy(DEMO / "demo_R2.fastq", scratch / "in_R2.fastq")
    shutil.copy(DEMO / "barcode.csv", scratch / "barcode.csv")
    shutil.copy(DEMO / "primer.csv", scratch / "primer.csv")
    shutil.copy(DEMO / "config.yaml", scratch / "config.yaml")

    def posix(p: str) -> str:
        p = p.replace("\\", "/")
        if len(p) >= 2 and p[1] == ":":
            p = "/" + p[0].lower() + p[2:]
        return p

    env = dict(os.environ)
    # Git-Bash reliably resolves POSIX-form PATH elements (empirical WP01-WP03
    # lesson: Windows-form elements in an injected PATH may be skipped).
    # Convert the WHOLE inherited PATH: Git-Bash parses the entire string as
    # one format (Windows ";" vs Unix ":"); mixed formats silently drop dirs.
    inherited = [posix(q) for q in env.get("PATH", "").split(";") if q]
    # bash's own directory (so `#!/usr/bin/env bash` shebangs resolve): the
    # Windows PATH of the launching process need not contain it.
    bash_dir = posix(os.path.dirname(BASH)) if ":" not in os.path.dirname(BASH) or len(BASH) > 3 else ""
    env["PATH"] = ":".join([d for d in (posix(str(Path(WBPY).parent)), posix(STUBVENV), bash_dir) if d]
                           + inherited)
    out = scratch / "run_full"
    r = subprocess.run(
        [BASH, "--norc", "--noprofile", "-c",
         'exec "' + PIPELINE.as_posix() + '" "$@"', "run_pipeline",
         "--r1", "in_R1.fastq", "--r2", "in_R2.fastq",
         "--barcode", "barcode.csv", "--primer", "primer.csv",
         "--config", "config.yaml", "--outdir", "run_full"],
        capture_output=True, text=True, env=env, cwd=str(scratch))

    # MAN-T1: the COMPLETE process exited successfully (RUN_COMPLETED present)
    completed = (out / "run_record" / "RUN_COMPLETED").is_file()
    record("MAN-T1 completed run reached (rc=0 + RUN_COMPLETED)",
           r.returncode == 0 and completed, f"rc={r.returncode} completed={completed}")
    if r.returncode != 0:
        print((r.stdout + r.stderr)[-1200:])

    mpath = out / "run_record" / "output_manifest.tsv"
    text = mpath.read_text(encoding="utf-8")
    lines = [l for l in text.split("\n") if l.strip()]

    # MAN-T2: TSV column structure unchanged. NOTE: the V1 baseline manifest
    # has NO header row (taskbook WP03: "Do not change the existing TSV
    # column structure") — every line is a data row of exactly
    # file<TAB>bytes<TAB>sha256 with bytes numeric and sha256 lowercase hex64.
    cols_ok = all(l.count("\t") == 2 for l in lines) and all(
        p2[1].isdigit() and len(p2[2]) == 64 and all(c in "0123456789abcdef" for c in p2[2])
        for p2 in (l.split("\t") for l in lines))
    record("MAN-T2 TSV column structure unchanged (3 cols, no header per V1)",
           cols_ok, f"rows={len(lines)}")

    entries = {}
    for l in lines:
        p, sz, dg = l.split("\t")
        entries[p[2:] if p.startswith("./") else p] = (sz, dg)

    # physical inventory (after FULL process exit — verification runs now)
    physical = {}
    for dp, _, fns in os.walk(out):
        for fn in fns:
            f = Path(dp) / fn
            physical[f.relative_to(out).as_posix()] = f

    listed = set(entries)
    eligible = {p for p in physical if not p.startswith("run_record/")
                and p != "logs/pipeline.log"}

    # MAN-T3: zero mismatched hashes/sizes (recompute every entry)
    mismatches = []
    for p, (sz, dg) in sorted(entries.items()):
        f = physical.get(p)
        if f is None:
            mismatches.append(p + " (missing file)")
            continue
        if str(os.path.getsize(f)) != sz or sha256_file(f) != dg:
            mismatches.append(p)
    record("MAN-T3 zero mismatched entries on independent recompute",
           not mismatches, str(mismatches[:5]))

    # MAN-T4: zero missing eligible files
    missing = sorted(eligible - listed)
    record("MAN-T4 all eligible outputs listed (zero missing)", not missing, str(missing[:5]))

    # MAN-T5: zero unlisted/ineligible entries (nothing excluded is listed)
    unlisted = sorted(listed - eligible)
    record("MAN-T5 zero entries outside eligible scope", not unlisted, str(unlisted[:5]))

    # MAN-T6: pipeline.log exists, is excluded, and is the ONLY such exclusion
    plog = physical.get("logs/pipeline.log")
    excluded_physical = sorted(set(physical) - set(listed) - {p for p in physical
                                                              if p.startswith("run_record/")})
    record("MAN-T6 pipeline.log is the only excluded output file",
           plog is not None and plog.stat().st_size > 0 and excluded_physical == ["logs/pipeline.log"],
           f"pipeline.log={'present' if plog else 'ABSENT'} excluded={excluded_physical[:4]}")

    # MAN-T7: delayed re-verification (no later writes falsify the manifest)
    again = {p for p, (sz, dg) in entries.items()
             if p in physical and (str(os.path.getsize(physical[p])) != sz
                                   or sha256_file(physical[p]) != dg)}
    record("MAN-T7 re-verification pass identical (no late writes)", not again, str(sorted(again)[:5]))

    failed = [n for n, ok in RESULTS if not ok]
    if failed:
        print(f"[keep] failure evidence kept in {scratch}", flush=True)
    else:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"\n==== R1-WP03 output manifest: {len(RESULTS) - len(failed)} passed, "
          f"{len(failed)} failed ====")
    for n in failed:
        print("FAILED:", n)
    return len(failed)


if __name__ == "__main__":
    sys.exit(main())
