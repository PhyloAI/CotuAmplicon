# Installing CotuAmplicon on Rocky Linux 9.6

Target: Rocky Linux 9.6, x86_64, **user-level install — no root required**.
Status: commands below are the V1 procedure, source-level checked. The workflow
was used in the associated research analysis on the team's Rocky Linux 9.6
environment; re-running this installation document end-to-end on a reference
machine as a separate formal validation pass is a follow-up, not a claim of this
release.

## 0. What you need

- a Rocky Linux 9.6 login on your machine or HPC node (x86_64)
- ~3 GB free disk space (Miniforge + one environment)
- outbound HTTPS to `github.com` and `conda.anaconda.org` (or your site mirror)

Check you are on the right platform:

```bash
cat /etc/os-release | grep PRETTY_NAME   # expect "Rocky Linux 9.6 ..."
uname -m                                  # expect x86_64
```

## 1. Install Miniforge (user-level)

Download the installer **and its official checksum file** (versions pinned; both
files must come from the same release):

```bash
MAMBA_VER=26.9.4-2
curl -LO "https://github.com/conda-forge/miniforge/releases/download/${MAMBA_VER}/Miniforge3-${MAMBA_VER}-Linux-x86_64.sh"
curl -LO "https://github.com/conda-forge/miniforge/releases/download/${MAMBA_VER}/Miniforge3-${MAMBA_VER}-Linux-x86_64.sh.sha256"
```

**Verify the checksum before running anything** (expected value recorded from the
release's own `.sha256` asset on 2026-12-11; re-download both files if it differs):

```bash
sha256sum -c "Miniforge3-${MAMBA_VER}-Linux-x86_64.sh.sha256"
# expected line: Miniforge3-26.9.4-2-Linux-x86_64.sh: OK
# expected hash: bbaf16b3897da24c4be50315934ba74848f617b4495982841d6a0a60e0edbbdf
```

Install into your home directory (batch mode, no prompts):

```bash
bash "Miniforge3-${MAMBA_VER}-Linux-x86_64.sh" -b -p "$HOME/miniforge3"
```

Activate for the current shell (the installer also adds `conda init` hooks to
`~/.bashrc` — skip that with `-p` batch mode and use the line below or add it yourself):

```bash
source "$HOME/miniforge3/etc/profile.d/conda.sh"
```

## 2. Conda channel policy (strict priority)

CotuAmplicon uses exactly two channels with **strict** priority:

```bash
conda config --set channel_priority strict
conda config --add channels bioconda
conda config --add channels conda-forge
conda config --get channels channel_priority   # verify: bioconda/conda-forge present, strict
```

(Or omit this section entirely — the environment files below pin channels and
every documented `conda` command carries `--strict-channel-priority`. Conda is the
standard tool for the whole installation and lock procedure; other environment
managers are out of scope for the supported path.)

## 3. Create the CotuAmplicon environment

The single-page dependency manifest — what is required, imported, invoked, and
optional — is [`envs/DEPENDENCIES.md`](../envs/DEPENDENCIES.md).

From a clone of the repository:

```bash
git clone https://github.com/PhyloAI/CotuAmplicon.git
cd CotuAmplicon
conda create -y --strict-channel-priority -f envs/cotu_amplicon_rocky96.yml -n cotu_amplicon_v1
```

Automated alternative (does exactly the steps of this document — platform guard,
pinned Miniforge opt-in, environment creation from the same files, then the checks
below; refuses to touch an existing environment): `bash envs/install_rocky96.sh`
(`--help` for options; review with `--dry-run` first).

Activate it:

```bash
conda activate cotu_amplicon_v1
```

Optional tools (QC aggregation multiqc; mafft per project decision; blast for
documented manual downstream steps) — the pipeline runs WITHOUT them:

```bash
conda install -y --strict-channel-priority -n cotu_amplicon_v1 \
  -f envs/cotu_amplicon_optional_rocky96.yml
```

## 4. Verify the installation

```bash
# executables
python --version      # expect 3.11.*
vsearch --version     # expect v2.28.1 (exact pinned version)
fastqc --version      # expect 0.12.1
flash2 --version || flash --version

# python modules used by the pipeline
python -c "import Bio, regex, yaml; print('modules OK')"

# the pipeline's own environment gate (from the repo root)
bash workflow/00_check_env.sh

# exact version check against the pinned manifest (envs/DEPENDENCIES.md)
bash envs/verify_versions.sh
```

`00_check_env.sh` must end with `Environment check finished`; any `[ERROR]` line
names exactly what is missing. `[WARN]` lines are optional/manual-downstream
tools only. That script is the **presence gate**; `envs/verify_versions.sh` is
the separate **exact-pin check**: it extracts each tool's version token from
its banner and compares by exact string equality (trailing zeros significant,
e.g. `2.2.00`), fails closed on missing/unparseable/erroring tools, and exits
non-zero if only the `flash` merger fallback is available (that fallback does
not satisfy the `flash2=2.2.00` pin). A version mismatch (solve drift) exits
non-zero — report it, do not silently accept it; `vsearch` must be exactly
2.28.1.

## 5. Troubleshooting quick links

Solve conflicts, corporate proxies/mirrors, and HPC module-system notes are in
`docs/06_troubleshooting.md`. Never install pipeline dependencies into the system
Python, and never modify shared HPC environments — everything above is per-user.

## 6. Next

Proceed to `docs/02_quick_start.md` (prepare inputs → one command → first files to inspect).
The resolved package set for this environment is recorded by the LOCK procedure
(`envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md`); compare it with
`conda list --explicit` if you need to prove nothing drifted.
