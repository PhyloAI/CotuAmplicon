# Input format

This document explains the required input file formats for CotuAmplicon.

The workflow expects:

1. paired-end read files
2. a barcode table
3. a primer table
4. an optional config file

---

## 1. Read files

Supported file types:

- `.fq`
- `.fastq`
- `.fq.gz`
- `.fastq.gz`

Typical paired-end naming examples:

```text
sample_R1.fastq.gz
sample_R2.fastq.gz
```

or

```text
TEST_1.fq
TEST_2.fq
```

### Important note
The workflow currently assumes that paired-end reads can be merged and then processed in downstream steps.

---

## 2. Barcode file format

The barcode file must be a CSV file with exactly these column names:

```csv
barcode,sample
```

### Example

```csv
barcode,sample
AGACCAGACC,S001
GAAATGAAAT,S002
GCTTAGCTTA,S003
```

### Rules
- `barcode` = barcode sequence
- `sample` = sample name
- barcodes should be unique
- sample names should be unique or at least consistently defined
- barcode letters should use standard DNA alphabet

### Important
Do **not** upload a primer file here by mistake.

If the barcode file does not contain the columns:

```text
barcode,sample
```

the script will fail.

---

## 3. Primer file format

The primer file must be a CSV file with exactly these column names:

```csv
gene,forward,reverse
```

### Example

```csv
gene,forward,reverse
Adecp_003,ATCGATCGATCG,CGTACGTACGTA
Adecp_039,GCTAGCTAGCTA,TTAATTAACTGA
```

### Rules
- `gene` = locus name
- `forward` = forward primer sequence
- `reverse` = reverse primer sequence
- primer names should correspond to the target loci in your project

---

## 4. Config file format

The workflow includes:

```text
config/config.example.yaml
```

This file stores adjustable workflow parameters.

### Current parameter groups include:
- `project`
- `divide`
- `cluster`
- `curation`

### Example sections

```yaml
divide:
  adapter: 14
  barcode_mode: "5*2"
  strict_barcode: false
  barcode_required: false
  max_primer_mismatch: 4
  search_window_extra: 8
```

```yaml
cluster:
  identity: 0.97
  strand: both
  minsize: 5
  topn: 1
```

---

## 5. How barcode mode should be interpreted

Barcode mode is one of the most important settings.

### Example 1
```text
5*2
```
This means:
- barcode unit length = 5
- repeated 2 times
- total barcode region length = 10

### Example 2
```text
10*1
```
This means:
- barcode length = 10
- not repeated

If barcode mode is wrong, many reads may be assigned to:
- `barcode_mode_wrong`
- `barcode_not_in_table`

---

## 6. Real-data note

In real datasets, not all reads may have valid barcode structures.

This is why the workflow distinguishes:
- valid barcode reads
- barcode-missing reads
- barcode-incomplete reads
- barcode-not-in-table reads

Therefore, barcode mismatch does not always mean the script is wrong. It may reflect real experimental or structural issues in the input data.

---

## 7. Output dependence on input format

The quality of the final outputs depends directly on whether the input files are correct.

### If read files are wrong
- merge may fail
- primer detection may fail

### If barcode table is wrong
- barcode assignment may fail
- many reads may move to `barcode_not_in_table`

### If primer table is wrong
- primer detection may fail
- many reads may move to `primer_not_found`

---

## 8. Minimal checklist before running

Before starting the workflow, confirm:

- read files are paired correctly
- barcode file has `barcode,sample`
- primer file has `gene,forward,reverse`
- config file uses the correct barcode mode
- adapter length is correct
