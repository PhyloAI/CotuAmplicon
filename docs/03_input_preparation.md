# Input preparation

Everything the pipeline needs, the exact shape of each file, and where mistakes cost you. Get these four inputs right and most later "problems" disappear.

## 1. Read files

- Paired-end FASTQ: `…_R1.fastq.gz` / `…_R2.fastq.gz` (or `_1/_2`).
- Supported: `.fq`, `.fastq`, `.fq.gz`, `.fastq.gz` (gzip detected from the extension).
- The workflow merges the pairs first; read lengths must allow overlap for merging to work — check your FastQC report if merging produces nothing.
- In multi-lane mode each `--lane NAME:R1:R2` carries its own pair. `NAME` becomes a directory name: filesystem-safe, **no spaces, no colons** (colons separate the three fields).

## 2. Barcode table (`--barcode`)

CSV with header exactly:

```csv
barcode,sample
AGACCAGACC,S001
GAAATGAAAT,S002
GCTTAGCTTA,S003
```

Rules enforced at load time (a fatal error names the file):

- `barcode` is the **full barcode as it appears in the read**: with the default `5*2` mode that is the full 10-bp repeated structure — `AGACC` repeated twice is written `AGACCAGACC`, and the two repeats must be identical or the read is flagged `barcode_mode_wrong`.
- Values are normalized (stripped, upper-cased) before matching.
- Rows with empty fields are skipped; duplicate barcodes → `[WARN]`, last row wins.
- Extra columns are ignored. Standard DNA alphabet.
- A common mistake: putting the primer table here. The loader stops you: `must contain columns: barcode,sample`.

**Identifier rules — the `sample` column (and the `gene` column of the primer table, same policy).**
Identifiers name output files (`<sample>-<gene>.fastq`), so they are validated at
pre-flight against a strict, conservative policy — violations reject the run with one
`[ERROR]` per offending row and nothing is created; nothing is ever silently
trimmed, repaired, or renamed:

- allowed characters `A–Z a–z 0–9 _ - .`, first character alphanumeric, length 1–100;
- any whitespace anywhere (leading, trailing, internal, tab) is rejected; `/` or `\`,
  control characters, and a bare `.` / `..` are rejected;
- a row that ENDS before the column (no trailing comma) is malformed input → rejected;
- a genuinely EMPTY field (zero-length, e.g. the row `AGACCAGACC,`) stays the existing
  documented skip — the row is ignored;
- two rows whose `<sample>-<gene>` combination would write the SAME output file are
  rejected as a collision before the run starts.

## 3. Primer table (`--primer`)

CSV with header exactly:

```csv
gene,forward,reverse
Adecp_003,ATCGATCGATCG,CGTACGTACGTA
Adecp_039,GCTAGCTAGCTA,TTAATTAACTGA
```

- `gene` = locus name (appears in output file names `<sample>-<gene>.fastq`).
- `forward` required; `reverse` optional (empty allowed — reads are still searched for the forward primer).
- A row with empty `gene` or `forward` is skipped.

## 4. Configuration (optional, `--config`)

A YAML file with top-level sections. Precedence is always **command line > config file > code default**; the run echoes the effective value and its source for every parameter, so you never have to guess. Reference copy: `config/config.example.yaml`.

| Section | Key | Code default | Meaning |
|---|---|---|---|
| `divide` | `adapter` | 14 | linker/adapter length between barcode and primer |
| `divide` | `barcode_mode` | `"5*2"` | barcode unit length × repeats (`10*1` = single 10-bp barcode) |
| `divide` | `strict_barcode` | `false` | also require barcode consistency at read tail |
| `divide` | `barcode_required` | `false` | unbarcoded reads fail instead of going to `BARCODE-MISSING-GENE/` |
| `divide` | `max_primer_mismatch` | 4 | allowed primer errors (fuzzy match) |
| `divide` | `search_window_extra` | 8 | extra bases searched beyond the expected primer position |
| `trim` | `trim5` / `trim3` | 0 / 10 | bases removed from read start / end |
| `cluster` | `identity` / `strand` / `minsize` / `topn` | 0.97 / both / 5 / 1 | VSEARCH clustering, size filter, consensus picks |
| `curation` | `min_length` / `max_n_fraction` | 80 / 0.05 | flagging thresholds |

Unknown keys are reported (`[WARN]`) and ignored. These are scientific review parameters — set them from your protocol, not by guessing; the defaults are starting points, not biological truths.

## 5. Choosing `barcode_mode` and `adapter` correctly

`barcode_mode` must match how your library was built:

- `5*2`: a 5-bp barcode written twice at the read start (`XYZXYZ…`), total 10 bp.
- `10*1`: a single 10-bp barcode.

`adapter` is the fixed linker between barcode and primer. If these two are wrong you will see large counts of `barcode_mode_wrong` / `barcode_not_in_table` / `primer_not_found` in `divide_summary.tsv` — that is a table/structure mismatch, not a crash, and the tables tell you exactly which.

## 6. Pre-run checklist

- [ ] R1/R2 pairing is correct (same order, same sample).
- [ ] `barcode.csv` starts with `barcode,sample`; barcodes are full-length as they appear in reads.
- [ ] `primer.csv` starts with `gene,forward,reverse`; gene names contain no path-hostile characters.
- [ ] `--config` sections/keys match the table above (watch for `[WARN] unknown key` in the log).
- [ ] Multi-lane: each `NAME` unique, no `:`/spaces, paths point at existing readable files.
- [ ] `--outdir` points at a NEW (non-existing) or completely EMPTY directory — any directory holding content (completed or interrupted run, or other files) is refused untouched.
