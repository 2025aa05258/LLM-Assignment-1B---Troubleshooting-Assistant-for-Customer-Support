# Dataset curation method

No external LLM was used to generate the instruction-response dataset, so no
LLM generation prompt was executed. The 40-50 pairs in
`datasets/curated_examples.jsonl` were manually authored using only
`data/domain_corpus/*.txt`.

## Reproducible curation rubric

For each candidate pair:

1. Write a realistic support question about a symptom, operational task, or
   documented diagnostic procedure in the available RHEL 9 guides.
2. Answer only with facts and commands present in the cleaned source text.
   Preserve command spelling and placeholders. Do not fill gaps with outside
   knowledge; omit an unsupported detail instead. Use a concise answer of 30
   or more words in your own words, rather than copying source text verbatim.
3. Check every answer against one or more surviving `[Page N]` blocks in the
   cleaned TXT files. Record the source PDF filename, page number(s), and
   exact evidence fragments in the curation JSONL.
4. Ensure the answer addresses the question, is actionable where the source
   supports action, and does not repeat another question.
5. Run the generator and validator. A pair is not accepted unless all
   evidence fragments occur on the cited cleaned page(s), citations are
   generated from the source manifest, the two-field JSONL schema is valid,
   and duplicate/quality checks pass.

The generator is deterministic with respect to the curated input. It creates
the final `instruction` and `response` fields and stores traceability,
including source URL, license, page numbers, and evidence, in a separate
provenance JSONL file.

## Scope and size

This is a 40-50-example manually curated dataset, not a claim of
production-scale coverage. It is intentionally small for the current
five-document corpus and can be inspected end-to-end before any downstream
fine-tuning. Suitability for a particular model or GPU should be reassessed by
the training owner. The validator requires at least 40 and at most 50 records,
at least 30 words in every response, and no instruction template representing
more than 20% of the dataset.
