# Troubleshooting

This document lists common problems and how to interpret them.

The CotuAmplicon workflow is designed for real amplicon datasets, and real datasets are often imperfect. Some problems come from software setup, while others come from the biological or experimental structure of the input data.

---

## 1. Installation and environment problems

### Problem 1. `conda: command not found`
Conda is not installed or not available in your shell.

### Solution
Install Conda and restart the terminal, then run:

```bash
conda --version
```

---

### Problem 2. `FLASH executable not found`
The merge step requires either:

- `flash2`
- or `flash`

### Solution
Install one of them in the Conda environment and test with:

```bash
flash2 --version
```

or

```bash
flash --version
```

---

### Problem 3. `ModuleNotFoundError`
Python packages are missing, or the environment is not activated.

### Solution
Run:

```bash
conda activate cotu_amplicon
```

and re-check the environment.

---

## 2. Input file problems

### Problem 4. Barcode file error
Example message:

```text
must contain columns: barcode,sample
```

### Cause
The barcode file is wrong, or a primer file was uploaded by mistake.

### Solution
Make sure the file starts with:

```csv
barcode,sample
```

---

### Problem 5. Primer file error
Example message:

```text
must contain columns: gene,forward,reverse
```

### Cause
The primer file is wrong or malformed.

### Solution
Make sure the file starts with:

```csv
gene,forward,reverse
```

---

## 3. Workflow logic problems

### Problem 6. `primer_pass` is very low
This means only a small fraction of reads matched the expected primer patterns.

### Possible causes
- wrong primer file
- wrong adapter length
- wrong search settings
- poor read quality
- non-target reads in the dataset

### What to check
- check `TEST-primer.csv`
- check `adapter` in config
- inspect raw reads with FastQC
- inspect `wrong/primer_wrong.fastq`

---

### Problem 7. `barcode_valid = 0` but `primer_pass > 0`
This is a very important diagnostic pattern.

### Possible causes
- wrong barcode mode
- wrong barcode table
- barcode sequences in the reads do not correspond to the provided table
- many reads may be missing proper barcode tags

### What to check
- test `-m 5*2` vs `-m 10*1`
- inspect `barcode_sequence_info.tsv`
- inspect `BARCODE-MISSING-GENE/`

### Interpretation
This does not automatically mean the script is wrong. It may reflect real structure in the data.

---

### Problem 8. Many reads go to `BARCODE-MISSING-GENE/`
This means primer-positive reads were found, but barcode assignment failed or was incomplete.

### Possible causes
- barcode missing in some amplicons
- barcode region incomplete
- malformed barcode structure
- barcode sequence not in table

### Why this folder exists
The workflow keeps these reads intentionally instead of discarding them silently.

This is useful for:
- diagnosing experimental structure
- understanding barcode failure
- keeping potentially informative reads for review

---

### Problem 9. Many reads go to `barcode_mode_wrong`
This usually means the barcode mode parameter is inconsistent with the actual read structure.

### Solution
Check whether the dataset uses:
- `5*2`
- `10*1`
- or another barcode pattern

---

### Problem 10. Many reads go to `barcode_not_in_table`
This means barcode-like prefixes were found, but they are not present in the barcode CSV.

### Possible causes
- wrong barcode file
- reads belong to another barcode set
- barcode region contains errors
- real dataset contains incompletely tagged products

### What to inspect
- `barcode_sequence_info.tsv`
- original experimental records
- barcode table used for this run

---

## 4. Consensus problems

### Problem 11. No consensus files produced
Possible causes:
- `BARCODE-GENE/` contains too few files
- too few reads per file
- VSEARCH not installed
- clustering thresholds too strict

### What to check
- `results/divided/BARCODE-GENE/`
- `vsearch --version`
- clustering settings in config

---

### Problem 12. Many consensus sequences are flagged as `short`
Possible causes:
- reads are too short after trimming
- merged products are short
- clustering output contains poor fragments

### What to check
- trim settings
- original merged read lengths
- `min_length` in config

---

### Problem 13. Many consensus sequences are flagged as `too_many_N`
Possible causes:
- poor sequence quality
- ambiguous consensus construction
- problematic loci or reads

### What to check
- raw read quality
- locus-specific recovery patterns
- whether the dataset needs additional curation

---

## 5. Output and directory problems

### Problem 14. `Output directory already exists`
This is expected behavior in the current scripts.

### Solution
Remove the old output directory or choose a new one.

---

### Problem 15. `Permission denied`
The workflow cannot write files in the target directory.

### Solution
Run the workflow in a writable directory and check file permissions.

---

## 6. General advice

### Start small
When testing a new dataset, do not start with the largest run immediately.

First test:
- environment
- merge
- divide step
- summary tables

### Always inspect summary files
The most important files for diagnosis are:

- `divide_summary.tsv`
- `barcode_info.tsv`
- `barcode_sequence_info.tsv`
- `primer_info.tsv`
- `consensus_summary.tsv`
- `curation_flags.tsv`

### Treat flagged outputs as diagnostic tools
The workflow is not meant to hide problems.
It is designed to expose them in a structured way.

---

## 7. If something still looks wrong

If the workflow behaves unexpectedly, collect the following before debugging further:

- the exact command you ran
- the config file used
- the barcode and primer files used
- the summary tables generated
- the relevant error message

This information will make debugging much faster and more reliable.
