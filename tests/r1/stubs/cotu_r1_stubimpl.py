"""Windows-host orchestration stubs (test infrastructure only).

1:1 port of the accepted bash stubs used since WP06 (same outputs, same
bytes, same exit codes). Installed into an ISOLATED stub venv via pip
console_scripts so Windows subprocess list-invocations can launch them.
Orchestration only; scientific tool behavior is pinned by conda pins and
verified on the Linux reference target (WP08).
"""
import os
import shutil
import sys

SEQ = "ACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGT" * 3  # 108 bp

def _find(args, flag):
    for i in range(len(args) - 1):
        if args[i] == flag:
            return args[i + 1]
    return None

def _write(path, header):
    with open(path, "w", newline="\n") as fh:
        fh.write(header + "\n" + SEQ + "\n")

def vsearch_main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] == "--version":
        print("vsearch v2.28.1 stub (orchestration only)")
        return 0
    consout = _find(a, "-consout")
    if consout:
        _write(consout, ">cluster1;seqs=1")
    out = _find(a, "--output")
    if out:
        _write(out, ">cluster1;size=1")
    return 0

def flash2_main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    d = _find(a, "-d")
    r1 = None
    i = 0
    while i < len(a):
        if a[i] == "-d":
            i += 2
            continue
        if a[i].startswith("-"):
            i += 1
            continue
        if r1 is None:
            r1 = a[i]
        i += 1
    if not d or not r1:
        print("stub flash2: need -d DIR and an input file", file=sys.stderr)
        return 2
    os.makedirs(d, exist_ok=True)
    shutil.copyfile(r1, os.path.join(d, "out.extendedFrags.fastq"))
    return 0

def fastqc_main(argv=None):
    return 0
