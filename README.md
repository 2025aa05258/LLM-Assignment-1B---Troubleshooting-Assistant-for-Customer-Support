# Assignment 1B — Troubleshooting Assistant for Customer Support

This repository contains the reproducible data-collection and preprocessing
work for **Variant V2: Troubleshooting Assistant for Customer Support**.
The target domain is **Telecom / SaaS / Cloud Infrastructure**, and the goal is
**support ticket deflection**: turn a customer's reported symptom into accurate,
source-grounded troubleshooting steps for routine Tier-1 issues. Part A, Step 1
currently extracts and cleans five acquired vendor PDFs. Base model inference
and QLoRA training are outside this repository's current scope.

The current source set covers Cisco VPN/client support and AWS cloud networking,
load balancing, and firewalls. It does not yet provide carrier/mobile-network
or SaaS-application-specific troubleshooting guidance; don't generate examples
for those areas unless matching source documents are added.

## Project layout

- `data/raw_pdfs/`: original domain-source PDFs
- `data/domain_corpus/`: extracted, cleaned text, one file per retained PDF
- `src/`: reusable extraction and preprocessing modules
- `notebooks/`: short, reproducible walkthroughs
- `reports/`: machine-readable corpus statistics and run reports
- `tests/`: focused pipeline tests

## Acquired sources

The source PDFs and their extracted full-text copies remain local and are
excluded from Git. Obtain each document from its official publisher and save
it under the exact filename shown:

| File in `data/raw_pdfs/` | Official source | Relevance to V2 |
| --- | --- | --- |
| `asa-920-vpn-config.pdf` | [Cisco Secure Firewall ASA VPN CLI Configuration Guide 9.20](https://www.cisco.com/c/en/us/td/docs/security/asa/asa920/configuration/vpn/asa-920-vpn-config.pdf) | Enterprise VPN configuration and troubleshooting |
| `b-cisco-secure-client-admin-guide-5-1.pdf` | [Cisco Secure Client Administrator Guide 5.1](https://www.cisco.com/c/en/us/td/docs/security/vpn_client/anyconnect/Cisco-Secure-Client-5/admin/guide/b-cisco-secure-client-admin-guide-5-1.pdf) | Remote-access client administration and diagnostics |
| `elb-ag.pdf` | [AWS Application Load Balancers Guide](https://docs.aws.amazon.com/pdfs/elasticloadbalancing/latest/application/elb-ag.pdf) | Listeners, target groups, health checks, diagnostics |
| `network-firewall-developer-guide.pdf` | [AWS Network Firewall Developer Guide](https://docs.aws.amazon.com/pdfs/network-firewall/latest/developerguide/network-firewall-developer-guide.pdf) | Firewall policy, rules, logging, and diagnostics |
| `vpc-ug.pdf` | [Amazon VPC User Guide](https://docs.aws.amazon.com/pdfs/vpc/latest/userguide/vpc-ug.pdf) | Routes, security groups, flow logs, connectivity |

`reports/source_manifest.json` records the source URL, embedded document title,
page count, file size, and SHA-256 of each locally supplied PDF. The manifest
builder verifies the exact expected PDF set and does not download, rename, or
modify any source file. Review publisher terms before redistributing source
documents.

## Run the Part A pipeline

From the repository root with `.venv` active:

```bash
python -m src.data_collection.source_manifest
python -m src.preprocessing.run_pipeline
python -m pytest -q
```

The pipeline writes page-labelled TXT files into `data/domain_corpus/` and an
audited, stage-by-stage report to `reports/corpus_statistics.json`. It records
extraction failures, identifies pages with no extractable text for OCR, and
audits every file/page/section removal. Cleaning thresholds and paths can be
overridden with command-line options; run either module with `--help` to see
the available settings. Each rerun replaces obsolete generated TXT files in
`data/domain_corpus/` so outputs from a previous source set cannot be mistaken
for current corpus content.

## Latest verified corpus run

These are measured results for the five PDFs currently catalogued in
`reports/source_manifest.json`:

| Cleaning stage | Files retained | Pages retained | Characters retained | Pages removed | Characters removed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Extraction | 5 | 2,517 | 5,878,131 | 0 | 0 |
| Length filter | 5 | 2,517 | 5,878,131 | 0 | 0 |
| File deduplication | 5 | 2,517 | 5,878,131 | 0 | 0 |
| Page deduplication | 5 | 2,509 | 5,848,903 | 8 | 29,228 |
| Section deduplication | 5 | 2,509 | 5,760,113 | 0 | 88,790 |
| English-language filter | 5 | 2,508 | 5,758,558 | 1 | 1,555 |

All five source PDFs were processed (2,517 total pages). Five TXT files were
retained; no source files were removed, nine duplicate/non-English pages were
removed, and no pages required OCR. Section deduplication produced the largest
character reduction (88,790 characters), because the manuals share repeated
paragraph-like sections. The exact decisions and complete removal audit are
in the machine-readable report. These results describe the current local
source set only and should be regenerated if any PDFs change.

Defaults are intentionally conservative and configurable: pages below 100
characters and documents below 1,000 characters are filtered; exact equality
uses SHA-256 after whitespace/case normalization; near duplicates use
five-word-shingle Jaccard similarity thresholds of 0.985 (files), 0.92 (pages),
and 0.94 (sections). Sections shorter than 250 characters are not deduplicated.
English classification requires probability 0.80; text too short to classify
is retained as uncertain. Removed items and reasons are recorded, not silently
discarded.

The source-manifest and cleaning report are generated outputs and should be
reviewed after each change to `data/raw_pdfs/`. The report contains measured
statistics from the most recent pipeline run; do not copy old totals after
changing source documents.

## Environment setup

Use Python 3.10 or newer. From the repository root in VS Code:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

In VS Code, select `.venv/bin/python` as the workspace interpreter and install
the Microsoft Python and Jupyter extensions if they are not already available.

No GitHub remote is configured. Review the files and generated report before
creating or pushing to the group repository. Both the raw vendor PDFs and the
extracted full-text TXT files are intentionally gitignored to avoid
redistributing copyrighted documentation. Provide teammates the official
source URLs and have them acquire the PDFs into `data/raw_pdfs/` using the
filenames above, then run the manifest and pipeline commands locally.
