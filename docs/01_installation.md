# Installation

This document explains how to install the CotuAmplicon workflow in a Linux environment.

The workflow is designed as a **Linux-first command-line pipeline** for tagged Illumina paired-end amplicon data processed under the Cotu framework.

---

## 1. Recommended environment

The recommended setup is:

- Linux
- Conda or Miniconda
- command-line access
- enough disk space for raw reads, intermediate files, and outputs

This workflow is primarily intended for:

- Illumina paired-end amplicon reads
- barcode table + primer table based processing
- dense-sampling targeted sequencing projects

---

## 2. Files needed for installation

The repository provides the following installation-related file:

```text
envs/cotu_amplicon.yml
```

This Conda environment file includes the main software dependencies used by the current workflow.

---

## 3. Install Conda if needed

If Conda is not already installed, install either:

- Miniconda
- Anaconda

For most users, **Miniconda** is sufficient and lighter.

After installation, make sure `conda` is available in your shell:

```bash
conda --version
```

If Conda is working, you can continue.

---

## 4. Create the environment

Run:

```bash
conda env create -f envs/cotu_amplicon.yml
```

This creates an environment named:

```text
cotu_amplicon
```

---

## 5. Activate the environment

Run:

```bash
conda activate cotu_amplicon
```

---

## 6. Check installed software

After activating the environment, test the main software:

```bash
python --version
fastqc --version
vsearch --version
mafft --version
blastn -version
```

If available, also test:

```bash
flash2 --version
```

or

```bash
flash --version
```

---

## 7. Run the environment check script

The repository includes a simple environment-check script:

```bash
bash workflow/00_check_env.sh
```

This script reports which executables are found in the current environment.

---

## 8. Main software currently expected by the workflow

The current workflow expects the following tools:

- Python
- Biopython
- regex
- PyYAML
- FastQC
- optional MultiQC
- FLASH2 or FLASH
- VSEARCH
- MAFFT
- BLAST+

Not every tool is used in every step, but this is the main intended software stack.

---

## 9. Notes on FLASH / FLASH2

The current merge step requires either:

- `flash2`
- or `flash`

If neither is installed, the merge step will fail.

If your Conda environment does not provide one by default, install it manually in the same environment.

---

## 10. Notes on compressed input files

This workflow supports both uncompressed and compressed read files:

- `.fq`
- `.fastq`
- `.fq.gz`
- `.fastq.gz`

In real projects, compressed files (`.fq.gz` / `.fastq.gz`) are more common.

---

## 11. What to do after installation

After installation, the next documents to read are:

- `docs/02_quick_start.md`
- `docs/03_input_format.md`
- `docs/04_step_by_step.md`

---

## 12. Common installation problems

### Problem 1. `conda: command not found`
Conda is not installed correctly or not added to the shell environment.

### Problem 2. `FLASH executable not found`
Neither `flash2` nor `flash` is available in the current environment.

### Problem 3. `ModuleNotFoundError`
The Conda environment may not be activated, or required Python packages are missing.

### Problem 4. `Permission denied`
The script may not be executable, or the working directory may not allow writing files.

---

## 13. Minimal installation test

A minimal test sequence is:

```bash
conda env create -f envs/cotu_amplicon.yml
conda activate cotu_amplicon
bash workflow/00_check_env.sh
```

If this works, the workflow is ready for the next stage.
