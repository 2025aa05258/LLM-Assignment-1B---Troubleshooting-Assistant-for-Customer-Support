# Individual contribution

**Contributor:** Shobhana  
**Use case:** V2 — Troubleshooting Assistant for Customer Support.  
**Domain:** Telecom / SaaS / Cloud Infrastructure.  
**Objective:** Support ticket deflection for documented routine Tier-1 issues.  
**Assigned scope:** Part A, Step 1 — domain PDF collection and corpus cleaning.

The current source slice consists of Cisco ASA VPN and Cisco Secure Client
guides, plus AWS Application Load Balancer, Network Firewall, and VPC guides.
It supports VPN/client and cloud-infrastructure troubleshooting. It does not
yet cover carrier/mobile-network or SaaS-application-specific issues. Official
source URLs, local filenames, file hashes, PDF titles, and page counts are
recorded in `reports/source_manifest.json`.

The pipeline uses PyMuPDF for page-by-page extraction, conservative whitespace
cleanup, character-count filtering, SHA-256 exact duplicate detection,
five-word-shingle Jaccard near-duplicate detection, and `langdetect` English
detection. Thresholds are configurable from the command line. Pages without
extractable text are explicitly marked as requiring OCR, and all removed units
are listed with their source and reason in the corpus statistics report.

Run the manifest, cleaning pipeline, and tests from the repository root using
the instructions in `README.md`. Corpus statistics below come from the latest
verified run; rerun the pipeline after replacing any source PDFs.
