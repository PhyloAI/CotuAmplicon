# cotu_amplicon_rocky96.LOCK — generation procedure (DESIGN ONLY until WP08 runs it)

Status: **NOT YET GENERATED** — no lock file is shipped. Producing it requires the
Rocky Linux 9.6 reference environment (taskbook WP04/§2.7: no invented resolution).

Run on the Rocky 9.6 reference machine, in a user-level micromamba install:

```bash
# 1. create the environment (human-readable spec, strict priority)
micromamba create -y --strict-channel-priority \
  -f envs/cotu_amplicon_rocky96.yml -n cotu_amplicon_v1

# 2. export the FULL resolved spec — this output IS the lock record
micromamba list -n cotu_amplicon_v1 --explicit > envs/cotu_amplicon_rocky96.LOCK
#    (explicit lock = exact channel URLs + build strings of every package)

# 3. record the solve context beside the lock
{ echo "# solved on: $(cat /etc/os-release | grep PRETTY_NAME)"; \
  echo "# solved at: $(date -u +%FT%TZ)"; \
  echo "# solver: $(micromamba --version)"; } \
  | cat - envs/cotu_amplicon_rocky96.LOCK > envs/cotu_amplicon_rocky96.LOCK.tmp \
  && mv envs/cotu_amplicon_rocky96.LOCK.tmp envs/cotu_amplicon_rocky96.LOCK

# 4. reproduce from the lock on another Rocky 9.6 user account (acceptance LR-06 analogue)
micromamba create -y -n cotu_amplicon_v1_repro --file envs/cotu_amplicon_rocky96.LOCK
```

Verification inside WP08 after creation (all mandatory):
1. every executable: `fastqc --version`, `flash2 --version`(or -h), `vsearch --version`, `python --version`
2. import battery: `python -c "import Bio, regex, yaml"`
3. `vsearch --version` output must be **vsearch v2.28.1** — the pinned accepted
   version; any other resolution = solve drift, report, do not silently accept.
4. sha256 of the LOCK file recorded in the run evidence.

If the strict solve cannot satisfy the candidate pins jointly (possible — the
candidate versions were verified individually, not jointly solved), DO NOT edit
versions ad hoc: capture the solver error, adjust ONLY by relaxing the exact pin
to the oldest channel-available release that satisfies the solver AND is >= the
functionally validated floor (python>=3.11, biopython>=1.83, pyyaml>=6, regex
modern, fastqc>=0.12, flash2=2.2.00, vsearch=2.28.1 hard — the vsearch pin is a
scientific-evidence anchor and any deviation requires PI notification), and log
the deviation in the change register.
