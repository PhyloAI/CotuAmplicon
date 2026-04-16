# Step-by-step tutorial for CotuAmplicon

This tutorial is written for users who are new to GitHub and new to the CotuAmplicon workflow.

The goal of this tutorial is simple:

> start from raw tagged Illumina paired-end amplicon reads and move step by step to divided reads, consensus sequences, and review tables.

---

## Before you start

This workflow is designed primarily for:

- tagged Illumina paired-end amplicon reads
- Linux command-line environments
- projects using barcode and primer tables
- dense-sampling amplicon datasets processed under the Cotu framework

This workflow supports both:

- `.fq`
- `.fastq`
- `.fq.gz`
- `.fastq.gz`

In real projects, compressed files (`.fq.gz` or `.fastq.gz`) are more common.

---

## What you need

Before running the workflow, prepare the following files:

### 1. Raw read files
Example:

```text
TEST_1.fq
TEST_2.fq
```

In a real project, these will usually be:

```text
sample_R1.fastq.gz
sample_R2.fastq.gz
```

### 2. Barcode file
Example format:

```csv
barcode,sample
AGACCAGACC,S001
GAAATGAAAT,S002
GCTTAGCTTA,S003
```

### 3. Primer file
Example format:

```csv
gene,forward,reverse
Adecp_003,ATCG...,CGTA...
Adecp_039,GCTA...,TTAA...
```

### 4. Conda environment file
This repository provides:

```text
envs/cotu_amplicon.yml
```

### 5. Config file
This repository provides:

```text
config/config.example.yaml
```

---

## Workflow overview

The basic workflow is:

```text
raw reads
-> quality control
-> paired-end merge
-> trimming
-> barcode and primer division
-> consensus extraction
-> suspicious-sequence flagging
```

The corresponding scripts are:

- `workflow/00_check_env.sh`
- `workflow/01_qc.sh`
- `workflow/02_merge.sh`
- `workflow/03_trim.sh`
- `scripts/divide_amplicons.py`
- `scripts/consensus_pick.py`
- `scripts/curation_flags.py`

---

# Step 1. Check your software environment

Run:

```bash
bash workflow/00_check_env.sh
```

### What this step does
This checks whether required software is installed and visible in your Linux environment.

### What you should expect
You should see paths or warnings for tools such as:

- python
- fastqc
- flash2 or flash
- vsearch
- mafft
- blastn
- makeblastdb

### Why this step matters
If one of the required tools is missing, later steps may fail.

---

# Step 2. Run read quality control

Run:

```bash
bash workflow/01_qc.sh   --r1 TEST_1.fq   --r2 TEST_2.fq   --outdir results/qc
```

### What this step does
This runs FastQC on the paired-end raw reads.

If `multiqc` is available, it will also generate a summary report.

### Main outputs
Inside `results/qc/`, you should see FastQC output files such as:

- HTML reports
- ZIP archives
- optional MultiQC summary

### Why this step matters
This helps you detect obvious problems before continuing, such as:

- poor read quality
- abnormal sequence composition
- low-complexity reads
- adapter contamination

---

# Step 3. Merge paired-end reads

Run:

```bash
bash workflow/02_merge.sh   --r1 TEST_1.fq   --r2 TEST_2.fq   --outdir results/merged
```

### What this step does
This step uses FLASH or FLASH2 to merge overlapping paired-end reads.

### Main outputs
Inside `results/merged/`, the most important file is:

```text
out.extendedFrags.fastq
```

### Why this step matters
Later steps in the current workflow expect merged reads as the main input.

### Notes
- If neither `flash2` nor `flash` is installed, this step will fail.
- In real projects, you may also want to inspect the merge rate.

---

# Step 4. Trim merged reads

Run:

```bash
bash workflow/03_trim.sh   --input results/merged/out.extendedFrags.fastq   --outdir results/trimmed   --config config/config.example.yaml
```

### What this step does
This trims reads according to the values in the config file.

In the current default setup, trimming is controlled by:

- `trim5`
- `trim3`

### Main output
Inside `results/trimmed/`, the main file is:

```text
merged.trimmed.fastq
```

### Why this step matters
This step removes unwanted bases before barcode and primer assignment.

---

# Step 5. Divide reads by barcode and primer

Run:

```bash
python scripts/divide_amplicons.py   results/trimmed/merged.trimmed.fastq   -b TEST-barcode.csv   -p TEST-primer.csv   -o results/divided   -a 14   -m 5*2
```

### What this step does
This is the core step of the workflow.

The script:

1. reads the barcode table
2. reads the primer table
3. searches for primer signal in the expected post-barcode/post-linker region
4. evaluates whether the barcode region is:
   - valid
   - missing
   - incomplete
   - malformed
   - not found in the barcode table
5. writes the reads to different output groups

### Main outputs
Inside `results/divided/`, the main directories are:

- `BARCODE/`
- `GENE/`
- `BARCODE-GENE/`
- `BARCODE-MISSING-GENE/`
- `wrong/`

You will also see summary files such as:

- `divide_summary.tsv`
- `barcode_info.tsv`
- `barcode_sequence_info.tsv`
- `primer_info.tsv`

### Why this step matters
This step converts raw merged reads into biologically useful subsets.

### Important interpretation
Real datasets are often imperfect. Not all reads carry valid barcodes.

This is why the workflow distinguishes:

- reads with valid barcode + valid primer
- reads with detectable primer but missing/incomplete barcode
- reads without detectable primer

This behavior is intentional and is one of the strengths of the current workflow.

### When to change `-m`
The `-m` argument controls barcode mode.

Examples:

- `-m 5*2` means the barcode is a 5-bp unit repeated twice
- `-m 10*1` means the barcode is a single 10-bp sequence

If your barcode structure is wrong, many reads may end up in:

- `barcode_mode_wrong`
- `barcode_not_in_table`

### If you want to force barcode-only acceptance
You can add:

```bash
--barcode-required
```

Then reads without valid barcode will be treated as failures instead of being retained in `BARCODE-MISSING-GENE/`.

---

# Step 6. Extract consensus sequences

Run:

```bash
python scripts/consensus_pick.py   --input-dir results/divided/BARCODE-GENE   --outdir results/consensus   --config config/config.example.yaml
```

### What this step does
This step performs clustering and extracts the top consensus sequences.

The current logic is:

1. cluster reads with VSEARCH
2. rename `;seqs=` to `;size=`
3. apply minimum size filtering
4. keep the top consensus sequence(s)

### Main outputs
Inside `results/consensus/`, you will see files such as:

- `*.cons.fasta`
- `*.cons.min.fasta`
- `*.top.fasta`
- `consensus_summary.tsv`

### Why this step matters
This turns per-sample per-locus read piles into sequence candidates for downstream analysis.

---

# Step 7. Flag suspicious consensus sequences

Run:

```bash
python scripts/curation_flags.py   --input-dir results/consensus   --outdir results/reports   --config config/config.example.yaml
```

### What this step does
This creates a report that flags sequences requiring attention.

The current rules include checks for:

- short sequences
- too many `N`
- `N` at sequence edges
- gap characters

### Main output
Inside `results/reports/`, the key file is:

```text
curation_flags.tsv
```

### Why this step matters
This is not meant to decide biological truth automatically.

Instead, it provides a first-pass review table so that users can find problematic outputs quickly.

---

# Step 8. Review the results

At this stage, you should inspect the summary files.

## 8.1 Check `divide_summary.tsv`
Questions to ask:

- How many reads passed primer detection?
- How many reads had valid barcodes?
- How many reads were barcode-missing or barcode-not-in-table?
- Is the result biologically reasonable for this dataset?

## 8.2 Check `primer_info.tsv`
Questions to ask:

- Which loci were recovered most successfully?
- Are some loci consistently absent or under-represented?

## 8.3 Check `barcode_info.tsv`
Questions to ask:

- Are reads distributed across samples as expected?
- Are some samples unexpectedly absent?

## 8.4 Check `curation_flags.tsv`
Questions to ask:

- Which sequences are flagged as short?
- Which sequences have too many `N`?
- Which outputs need manual review?

---

# Common mistakes

## Mistake 1. Uploading the wrong barcode file
The barcode file must contain:

```csv
barcode,sample
```

If you accidentally upload a primer file here, the script will fail.

## Mistake 2. Using the wrong barcode mode
If your data use repeated 5-bp barcodes, but you set `-m 10*1`, many reads may fail barcode validation.

## Mistake 3. Expecting all reads to have valid barcodes
In real datasets, some amplicons may not have been successfully tagged.

This is why the workflow keeps `BARCODE-MISSING-GENE/`.

## Mistake 4. Ignoring summary files
The output folders alone are not enough. Always inspect the summary tables.

---

# Example one-line workflow

Once your files and parameters are ready, the workflow can be run through the main shell script:

```bash
bash workflow/run_pipeline.sh   --r1 TEST_1.fq   --r2 TEST_2.fq   --barcode TEST-barcode.csv   --primer TEST-primer.csv   --outdir results   --config config/config.example.yaml
```

---

# Final note

This workflow is designed to be practical and transparent.

It does **not** assume that all reads are ideal.
It does **not** assume that all barcode assignments will succeed.
It does **not** replace expert review.

Its purpose is to give users a reproducible and community-friendly path from raw tagged amplicon reads to structured sequence outputs under the Cotu framework.
