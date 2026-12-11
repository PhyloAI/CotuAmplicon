#!/usr/bin/env python3
from __future__ import annotations
import argparse, gzip
from Bio import SeqIO

def parse_args():
    p = argparse.ArgumentParser(description="Trim reads from 5' and/or 3' ends for FASTA/FASTQ.")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--trim5", type=int, default=0)
    p.add_argument("--trim3", type=int, default=0)
    return p.parse_args()

def open_auto(path: str, mode: str = "rt"):
    return gzip.open(path, mode) if path.endswith(".gz") else open(path, mode)

def detect_format(path: str) -> str:
    with open_auto(path, "rt") as fh:
        first = fh.readline().strip()
    return "fasta" if first.startswith(">") else "fastq"

def main():
    args = parse_args()
    import os
    if not os.path.isfile(args.input):
        raise SystemExit(f"[ERROR] input file not found: {args.input}")
    fmt = detect_format(args.input)
    n_total = 0
    n_kept = 0
    with open_auto(args.input, "rt") as inp, open(args.output, "w") as out:
        for rec in SeqIO.parse(inp, fmt):
            n_total += 1
            seq_len = len(rec.seq)
            start = max(0, args.trim5)
            end = seq_len - max(0, args.trim3)
            if start >= end:
                continue
            trimmed = rec[start:end]
            SeqIO.write(trimmed, out, fmt)
            n_kept += 1
    print(f"Input records: {n_total}")
    print(f"Written records: {n_kept}")

if __name__ == "__main__":
    main()
