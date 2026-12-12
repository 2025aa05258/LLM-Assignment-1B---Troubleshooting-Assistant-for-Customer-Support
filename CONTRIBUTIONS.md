# Individual contribution

**Contributor:** Shobhana  
**Use case:** V2 — Troubleshooting Assistant for Customer Support.  
**Domain:** Telecom / SaaS / Cloud Infrastructure.  
**Objective:** Support ticket deflection for documented routine Tier-1 issues.  
**Assigned scope:** Part A, Step 1 — domain PDF collection and corpus cleaning.

The current source set consists of five Red Hat Enterprise Linux 9 guides on
performance monitoring, networking, virtualization, Identity Management, and
system administration automation. The legal notices in the supplied PDFs
license documentation text and illustrations under CC BY-SA 3.0 Unported,
except as otherwise noted. Source URLs and license attribution are recorded in
`reports/source_manifest.json`; preserve attribution and share-alike terms
when reusing the source documents or extracted corpus.

This set grounds Linux and infrastructure support scenarios under the broader
V2 use case. It does not by itself cover telecom carrier systems or
SaaS-product-specific support issues.

The pipeline uses PyMuPDF for page-by-page extraction, conservative whitespace
cleanup, character-count filtering, SHA-256 exact duplicate detection,
five-word-shingle Jaccard near-duplicate detection, and `langdetect` English
detection. Thresholds are configurable from the command line. Pages without
extractable text are explicitly marked as requiring OCR, and all removed units
are listed with their source and reason in the corpus statistics report.

Run the manifest, cleaning pipeline, and tests from the repository root using
the instructions in `README.md`. Corpus statistics below come from the latest
verified run; rerun the pipeline after replacing any source PDFs.
