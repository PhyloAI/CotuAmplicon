#!/usr/bin/env python3
from __future__ import annotations
import argparse, subprocess
from pathlib import Path
import yaml

def parse_args():
    p = argparse.ArgumentParser(description="Cluster per-sample per-locus amplicon reads and extract top consensus sequences.")
    p.add_argument("--input-dir", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--identity", type=float, default=None)
    p.add_argument("--minsize", type=int, default=None)
    p.add_argument("--topn", type=int, default=None)
    p.add_argument("--strand", default=None)
    p.add_argument("--config", default=None)
    return p.parse_args()

def load_config(path):
    # WP02: friendly, fatal config errors (same posture as divide's ConfigError);
    # parsing semantics unchanged.
    if not path:
        return {}
    try:
        with open(path) as fh:
            cfg = yaml.safe_load(fh) or {}
    except Exception as exc:
        raise SystemExit(f"[CONFIG ERROR] cannot read --config {path}: {exc}")
    if not isinstance(cfg, dict):
        raise SystemExit(f"[CONFIG ERROR] --config must contain a YAML mapping at top level: {path}")
    return cfg

def run(cmd: list):
    # WP02: execute WITHOUT a shell (no interpolation/injection surface).
    # Argument values are passed verbatim — the legacy single-dash vsearch
    # flags are accepted existing behavior and are deliberately NOT altered
    # here (their Rocky runtime coverage belongs to WP08 verification).
    print("[CMD] " + " ".join(cmd))
    subprocess.run(cmd, check=True)

def main():
    args = parse_args()
    cfg = load_config(args.config)
    ccfg = cfg.get("cluster", {})
    identity = args.identity if args.identity is not None else ccfg.get("identity", 0.97)
    minsize = args.minsize if args.minsize is not None else ccfg.get("minsize", 5)
    topn = args.topn if args.topn is not None else ccfg.get("topn", 1)
    strand = args.strand if args.strand is not None else ccfg.get("strand", "both")
    input_dir = Path(args.input_dir)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    summary_lines = ["file\tcons\tcons_min\ttop"]
    fastqs = sorted(input_dir.glob("*.fastq"))
    if not fastqs:
        raise FileNotFoundError(f"No FASTQ files found in {input_dir}")
    for fq in fastqs:
        base = fq.stem
        cons = outdir / f"{base}.cons.fasta"
        cons_min = outdir / f"{base}.cons.min.fasta"
        top = outdir / f"{base}.top.fasta"
        run(["vsearch", "-cluster_size", str(fq), "-id", str(identity),
             "-clusterout_sort", "-strand", strand, "-consout", str(cons)])
        run(["sed", "-i", "s/;seqs=/;size=/", str(cons)])
        run(["vsearch", "--sortbysize", str(cons), "--minsize", str(minsize),
             "--output", str(cons_min)])
        run(["vsearch", "--sortbysize", str(cons_min), "--topn", str(topn),
             "--output", str(top)])
        summary_lines.append(f"{fq.name}\t{cons.name}\t{cons_min.name}\t{top.name}")
    with open(outdir / "consensus_summary.tsv", "w") as out:
        out.write("\n".join(summary_lines) + "\n")
    print(f"Consensus extraction finished: {outdir}")

if __name__ == "__main__":
    main()
