# Assignment 1B — Troubleshooting Assistant for Customer Support

This repository contains the reproducible data-collection and preprocessing
work for **Variant V2: Troubleshooting Assistant for Customer Support**.
The target domain is **Telecom / SaaS / Cloud Infrastructure**, and the goal is
**support ticket deflection**: turn a customer's reported symptom into accurate,
source-grounded troubleshooting steps for routine Tier-1 issues. The current
source set is five Red Hat Enterprise Linux 9 administration guides covering
system performance, network configuration, virtualization, Identity
Management, and automation. Base model inference and QLoRA training are
outside this repository's current scope.

This source selection supports enterprise Linux and infrastructure support
scenarios within the broader V2 domain; it is not a telecom carrier or
SaaS-product-specific knowledge base.

## Project layout

- `data/raw_pdfs/`: original domain-source PDFs
- `data/domain_corpus/`: extracted, cleaned text, one file per retained PDF
- `src/`: reusable extraction and preprocessing modules
- `notebooks/`: short, reproducible walkthroughs
- `reports/`: machine-readable corpus statistics and run reports
- `tests/`: focused pipeline tests

## Acquired sources and attribution

The five source PDFs and their extracted corpus TXT files are included in this
repository. The legal notice in each PDF states that its documentation text and
illustrations are licensed under **Creative Commons Attribution-ShareAlike 3.0
Unported (CC BY-SA 3.0)**, except as otherwise noted. See the [license terms](https://creativecommons.org/licenses/by-sa/3.0/).
Red Hat names and logos, and other third-party marks, remain subject to their
owners' separate trademark terms; inclusion does not imply endorsement.

| File in `data/raw_pdfs/` | Official source | Corpus relevance |
| --- | --- | --- |
| `red_hat_enterprise_linux-9-monitoring_and_managing_system_status_and_performance-en-us.pdf` | [RHEL 9 Monitoring and managing system status and performance](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/monitoring_and_managing_system_status_and_performance/index) | Performance, system status, and resource diagnosis |
| `Red_Hat_Enterprise_Linux-9-Automating_system_administration_by_using_RHEL_system_roles-en-US.pdf` | [RHEL 9 Automating system administration with system roles](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/automating_system_administration_by_using_rhel_system_roles/index) | Repeatable administration and configuration automation |
| `red_hat_enterprise_linux-9-configuring_and_managing_networking-en-us.pdf` | [RHEL 9 Configuring and managing networking](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_networking/index) | Network interface, connection, and routing support |
| `red_hat_enterprise_linux-9-configuring_and_managing_virtualization-en-us.pdf` | [RHEL 9 Configuring and managing virtualization](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_virtualization/index) | Virtualization host and VM operations |
| `red_hat_enterprise_linux-9-managing_idm_users_groups_hosts_and_access_control_rules-en-us.pdf` | [RHEL 9 Managing IdM users, groups, hosts, and access control rules](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_idm_users_groups_hosts_and_access_control_rules/index) | Identity and access administration |

The extracted text is a modified version for corpus preparation (page labels,
whitespace normalization, filtering, and duplicate removal). It is distributed
under the same CC BY-SA 3.0 terms with attribution to Red Hat and the original
documentation URLs. The per-document source URL, PDF title, page count, size,
SHA-256, license, and attribution are recorded in
`reports/source_manifest.json`.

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
| Extraction | 5 | 1,989 | 4,188,534 | 0 | 0 |
| Length filter | 5 | 1,979 | 4,188,229 | 10 | 305 |
| File deduplication | 5 | 1,979 | 4,188,229 | 0 | 0 |
| Page deduplication | 5 | 1,955 | 4,134,012 | 24 | 54,217 |
| Section deduplication | 5 | 1,955 | 3,945,545 | 0 | 188,467 |
| English-language filter | 5 | 1,953 | 3,938,081 | 2 | 7,464 |

All five source PDFs were processed (1,989 total pages), with five TXT files
retained. In total 36 pages and 250,453 characters were removed. Five blank
pages (one in each PDF) were explicitly flagged as requiring OCR; they were
removed from the text corpus, not OCR'd. Section deduplication produced the
largest reduction (188,467 characters). The complete per-item removal and OCR
audit is in the machine-readable report. Rerun the pipeline after changing the
source PDFs; these counts describe only the current source versions.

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

The raw Red Hat PDFs and extracted TXT corpus are included in the repository
for the assignment handoff under the license and attribution described above.
Review each source PDF's legal notice and retain its attribution and
share-alike terms when reusing or adapting the corpus.
