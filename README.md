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
- `datasets/`: manually curated SFT records, provenance, and fixed-seed splits
- `prompts/`: curation method and shared evaluation prompts
- `notebooks/`: one executed Part A/B handoff notebook, with a marked Part C
  integration section for Gyanendra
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

## Part B — instruction dataset

The current dataset contains **43 manually curated instruction-response
pairs**, authored only from the cleaned TXT files in `data/domain_corpus/`.
No external LLM was used. The dataset is a small, auditable starter set for
this five-document corpus; it is not production-scale coverage, and the
training owner should reassess the data volume against the selected model,
GPU memory, and training configuration before fine-tuning.

Each line of `datasets/instruction_dataset.jsonl` has exactly two fields:
`instruction` and `response`. Responses include PDF page citations. The
separate `datasets/instruction_dataset_provenance.jsonl` maps every
instruction to its source document, URL, license, cited page(s), and evidence
fragments. Generation fails if cited pages or evidence do not match the
cleaned corpus. `datasets/curated_examples.jsonl` contains the reviewable
curation input. `reports/dataset_statistics.json` records the measured
generation and validation result.

Generate, validate, and split from the repository root:

```bash
python -m src.dataset.generate_dataset
python -m src.dataset.validate_dataset
python -m src.dataset.split_dataset
python -m pytest -q
```

The default split uses seed `42` and an 80:20 ratio: **34 training examples**
in `datasets/train.jsonl` and **9 evaluation examples** in
`datasets/eval.jsonl`. Matching `train_provenance.jsonl` and
`eval_provenance.jsonl` sidecars preserve traceability. The measured counts
and split settings are in `reports/dataset_split_statistics.json`. Re-running
with the same inputs and seed reproduces the same records in each split.

The additional assignment instructions require 40–50 pairs, at least 300
PDF pages of source material, concise source-grounded answers, and varied
question types. The five PDFs provide 1,989 extracted pages. Validation now
requires 40–50 records, at least 30 words per response, and no instruction
template representing more than 20% of the dataset. No external LLM was used,
so every pair is manually curated and evidence-checked rather than generated
verbatim.

Five examples from the generated dataset:

1. **Q:** A RHEL 9 server is responding slowly. Which built-in command can I
   run to get a broad view of process, memory, paging, I/O, and CPU activity?
   **A:** Run `vmstat` for an instant report covering processes, memory,
   paging, block I/O, traps, and CPU activity. The guide also notes that
   `vmstat -a` displays active and inactive memory.
   **Source:** Monitoring and managing system status and performance, PDF
   pages 16 and 178.
2. **Q:** A customer reports slow disk I/O on a RHEL 9 host. Which documented
   utility focuses on block-device I/O, and what package provides it?
   **A:** Use `iostat` to monitor and report loading of system I/O devices;
   the guide describes it as monitoring I/O on block devices with more
   detailed statistics than `vmstat`. The `iostat` utility is provided by
   the `sysstat` package.
   **Source:** Monitoring and managing system status and performance, PDF
   pages 16 and 178.
3. **Q:** The process-level CPU view is not enough; how can an administrator
   inspect which functions are using CPU time in real time on RHEL 9?
   **A:** With the `perf` user-space tool installed and root access, run
   `perf top`. The guide says it profiles CPU usage in real time and shows
   CPU time used by specific functions; by contrast, `top` generally shows
   CPU time used by a process or thread.
   **Source:** Monitoring and managing system status and performance, PDF
   page 189.
4. **Q:** How can an administrator ask TuneD for a profile recommendation,
   apply a profile, and verify which profile is active?
   **A:** First ensure the TuneD service is running. Run `tuned-adm recommend`
   to display a recommendation, apply the chosen profile with
   `tuned-adm profile <profile-name>`, and check the active profile with
   `tuned-adm active`. The guide also shows
   `tuned-adm profile virtual-guest powersave` as an example combination.
   **Source:** Monitoring and managing system status and performance, PDF
   page 29.
5. **Q:** I need to distinguish active from inactive memory while investigating
   a RHEL system. What command does the RHEL guide identify?
   **A:** Run `vmstat -a` to display active and inactive memory. The guide
   points to the `vmstat` man page for additional options.
   **Source:** Monitoring and managing system status and performance, PDF
   page 178.

These are source-grounded pairs, not assertions that the full V2 telecom and
SaaS use case is covered. The included corpus currently grounds Linux and
infrastructure troubleshooting only. The curation procedure and exact
evidence checks are documented in
[`prompts/dataset_generation_prompt.md`](prompts/dataset_generation_prompt.md).

Use the three unchanged comparison questions in
[`prompts/evaluation_prompts.md`](prompts/evaluation_prompts.md) for baseline,
fine-tuned, and inference-benchmark runs. The notebook
[`notebooks/assignment_1b_handoff.ipynb`](notebooks/assignment_1b_handoff.ipynb)
is the single handoff notebook: it executes Parts A and B and shows their
measured outputs. Its Part C section is reserved for Gyanendra; the final
all-parts notebook and HTML export are pending that integration. Dataset
validation covers JSONL parsing, exact record shape, nonempty content,
minimum lengths, duplicate and near-duplicate instructions, page citations,
and evidence traceability. `tests/test_dataset.py` also checks that invalid
evidence is rejected and that the split is deterministic and keeps
provenance aligned.

Another group member can reproduce the deliverables by pulling the repository,
installing `requirements.txt`, and running the commands above. Downstream
training should consume only `datasets/train.jsonl` and evaluation should
consume `datasets/eval.jsonl`; use the sidecars for attribution and trace
checks, not as model input. Keep the source URLs and CC BY-SA 3.0 attribution
with any redistributed source-derived material.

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
