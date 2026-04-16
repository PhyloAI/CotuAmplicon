# CotuAmplicon v0.1.0

## Summary

This is the first public draft release of CotuAmplicon.

CotuAmplicon is a Linux-first workflow for processing tagged Illumina paired-end amplicon data under the Cotu framework. The project is designed not only as a code repository, but also as a documentation-rich, community-facing workflow package.

This initial release establishes the core repository structure, workflow scripts, documentation pages, and Wiki framework.

---

## Main additions in v0.1.0

### Repository structure
- Initial project structure for a public CotuAmplicon repository
- Core environment, config, workflow, script, and docs directories

### Workflow scripts
- environment check
- read QC
- paired-end merge
- trimming
- barcode and primer division
- consensus extraction
- curation flagging

### Documentation
- installation
- quick start
- input format
- full step-by-step guide
- troubleshooting

### Wiki framework
- start pages
- workflow pages
- output interpretation pages
- troubleshooting pages
- decision trees
- parameter reference
- barcode/linker logic
- consensus/curation logic
- BLAST/reference-database pages
- case studies
- known limitations

---

## Intended use

This release is intended as a **first public draft** for:
- internal team standardization
- collaborator onboarding
- community testing
- documentation-centered workflow refinement

It should be read together with the repository docs and Wiki.

---

## Important note

This release does **not** claim that the workflow is fully universal or fully automatic for all possible amplicon datasets.

CotuAmplicon is currently intended primarily for:
- tagged Illumina paired-end amplicon reads
- barcode- and primer-aware workflows
- Linux-based step-by-step execution

Biological interpretation still requires informed review.

---

## Known limitations

Current limitations include:
- workflow assumptions about barcode, linker, and primer structure
- dataset dependence of barcode-mode interpretation
- parameter sensitivity in clustering and curation
- the need for review-oriented interpretation of outputs

Please read the Wiki page:

- `21.-Known-limitations`

---

## Next priorities after v0.1.0

Recommended next development directions include:
- example demo data integration
- example output integration
- BLAST shell workflow support
- reference-database build workflow support
- more case studies from real runs
- tighter release/version synchronization between repository docs and Wiki
