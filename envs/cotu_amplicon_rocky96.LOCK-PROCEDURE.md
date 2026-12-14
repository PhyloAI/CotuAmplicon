# cotu_amplicon_rocky96.LOCK — generation procedure (DESIGN ONLY until WP08 runs it)

Status: **NOT YET GENERATED** — no lock file is shipped. Producing it requires the
Rocky Linux 9.6 reference environment (taskbook §2.7: no invented resolution).

Toolchain standard (R1-WP04): the supported installation path is **Miniforge +
`conda`** (see `docs/01_installation_rocky96.md`). The lock procedure uses plain
`conda` commands only; no other environment manager is part of the standard
procedure. (R1 correction note: this document previously used `micromamba`,
which the installation documentation never installs — the inconsistency was
the review finding.)

Command syntax verified against the current conda CLI documentation
(docs.conda.io, `conda list` / `conda create` pages, retrieved during
R1-WP04):
* `conda list --name <env> --explicit` — "List explicitly all installed conda
  packages with URL (output may be used by conda create --file)". The output
  is an explicit lock: comment header + `@EXPLICIT` marker line + one exact
  channel URL per installed package (build string included).
* `conda create --name <env> --file <lock>` — reads package specs from a file;
  the format is detected from the filename **or contents**; an `@EXPLICIT`
  lockfile reproduces the environment with **no solver run** ("Create from a
  lockfile (no solve, exact reproduction)"). If an older conda does not detect
  the `.LOCK` filename, append `--format explicit`.

Run on the Rocky 9.6 reference machine, in the Miniforge base shell
(`source "$HOME/miniforge3/etc/profile.d/conda.sh"`):

```bash
# 1. create the environment (human-readable spec, strict priority)
conda create -y --strict-channel-priority \
  -f envs/cotu_amplicon_rocky96.yml -n cotu_amplicon_v1

# 2. export the FULL resolved spec to a TEMPORARY file first — a crashed or
#    interrupted export must never leave a partially written lock in place
conda list --name cotu_amplicon_v1 --explicit \
  > envs/cotu_amplicon_rocky96.LOCK.tmp
#    (explicit lock = exact channel URLs + build strings of every package)

# 3. prepend the solve context (still on the temp file), then ONE atomic rename
#    puts the complete lock in place
{ echo "# solved on: $(grep PRETTY_NAME /etc/os-release)"; \
  echo "# solved at: $(date -u +%FT%TZ)"; \
  echo "# solver: $(conda --version)"; } \
  | cat - envs/cotu_amplicon_rocky96.LOCK.tmp \
  > envs/cotu_amplicon_rocky96.LOCK.tmp2 \
  && mv envs/cotu_amplicon_rocky96.LOCK.tmp2 envs/cotu_amplicon_rocky96.LOCK \
  && rm -f envs/cotu_amplicon_rocky96.LOCK.tmp
#    (leading '#' comment lines are part of the explicit format and are
#     ignored by `conda create --file` parsing; the @EXPLICIT marker stays)

# 4. reproduce from the lock on another Rocky 9.6 user account
#    (acceptance LR-06 analogue; no solve, exact reproduction)
conda create -y --name cotu_amplicon_v1_repro --file envs/cotu_amplicon_rocky96.LOCK
```

Verification inside WP08 after creation (all mandatory):
1. every executable: `fastqc --version`, `flash2 --version`(or -h), `vsearch --version`, `python --version`
2. import battery: `python -c "import Bio, regex, yaml"`
3. `vsearch --version` output must be **vsearch v2.28.1** — the pinned accepted
   version; any other resolution = solve drift, report, do not silently accept.
4. sha256 of the LOCK file recorded in the run evidence AND committed beside it
   as `envs/cotu_amplicon_rocky96.LOCK.sha256` (`sha256sum -c` format, generated
   inside `envs/`: `sha256sum cotu_amplicon_rocky96.LOCK > cotu_amplicon_rocky96.LOCK.sha256`)
   — the regression suite's D4 State-B check consumes this sidecar
   (tests/r1/run_r1_suite.py `check_d4`, FINAL-CLOSURE-01 WP04).

If the strict solve cannot satisfy the candidate pins jointly (possible — the
candidate versions were verified individually, not jointly solved), DO NOT edit
versions ad hoc: capture the solver error, adjust ONLY by relaxing the exact pin
to the oldest channel-available release that satisfies the solver AND is >= the
functionally validated floor (python>=3.11, biopython>=1.83, pyyaml>=6, regex
modern, fastqc>=0.12, flash2=2.2.00, vsearch=2.28.1 hard — the vsearch pin is a
scientific-evidence anchor and any deviation requires PI notification), and log
the deviation in the change register.

Scope guard (R1-WP04 §4.3): correcting this procedure authorizes NOTHING else —
no production lock generation off the reference machine, no pin changes
(vsearch 2.28.1 stays hard), no new dependency solve, and no claim that the
Rocky environment reproduces. Actual LOCK generation and clean-reconstruction
testing remain WP08.
