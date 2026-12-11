# Initial project structure

> **Historical document (v0.1.0 era).** This describes the *initial planned*
> structure and file names (`envs/cotu_amplicon.yml`, the first workflow
> scripts, …). It is NOT the current repository tree — for the current
> inventory see `FILE_LIST.txt`; for the current environment specifications
> see `envs/cotu_amplicon_rocky96.yml` and the V1 docs (`docs/01`–`06`).

This file describes the initial repository structure for **CotuAmplicon**.

## Recommended repository tree

```text
CotuAmplicon/
├── README.md
├── LICENSE
├── CITATION.cff
├── CHANGELOG.md
├── envs/
│   └── cotu_amplicon.yml
├── config/
│   └── config.example.yaml
├── workflow/
│   ├── run_pipeline.sh
│   ├── 00_check_env.sh
│   ├── 01_qc.sh
│   ├── 02_merge.sh
│   └── 03_trim.sh
├── scripts/
│   ├── divide_amplicons.py
│   ├── trim_reads.py
│   ├── consensus_pick.py
│   └── curation_flags.py
├── docs/
│   ├── 01_installation.md
│   ├── 02_quick_start.md
│   ├── 03_input_format.md
│   ├── 04_step_by_step.md
│   └── 05_troubleshooting.md
├── test_data/
└── results_example/
```

## Minimum files for the first upload

For the first public version, these files are enough:

- `README.md`
- `envs/cotu_amplicon.yml`
- `config/config.example.yaml`
- `workflow/run_pipeline.sh`
- `workflow/00_check_env.sh`
- `workflow/01_qc.sh`
- `workflow/02_merge.sh`
- `workflow/03_trim.sh`
- `scripts/divide_amplicons.py`
- `scripts/trim_reads.py`
- `scripts/consensus_pick.py`
- `scripts/curation_flags.py`

## Suggested first commit message

```text
Initial project structure
```

## Suggested second upload batch

After the first upload, add:

- `docs/01_installation.md`
- `docs/02_quick_start.md`
- `docs/03_input_format.md`
- `docs/04_step_by_step.md`
- `docs/05_troubleshooting.md`

## Suggested next steps

1. Upload the minimum working files.
2. Confirm that the repository homepage renders correctly.
3. Add documentation files under `docs/`.
4. Add demo data under `test_data/`.
5. Create the first release after testing.

## Notes

- This project is designed for **Linux-first processing of tagged Illumina paired-end amplicon data**.
- The workflow is intended to be community-friendly and step-by-step.
- Real datasets may contain barcode-missing or structurally incomplete reads, so the pipeline should preserve diagnostic outputs rather than silently discarding them.
