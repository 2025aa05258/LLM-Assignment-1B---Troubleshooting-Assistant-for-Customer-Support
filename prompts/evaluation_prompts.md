# Shared evaluation prompts

Use the prompts below verbatim for baseline inference, fine-tuned evaluation,
and inference benchmarking. Keep system instructions, decoding settings,
and any supplied context identical across runs; record them with benchmark
results. The questions target procedures represented in the current cleaned
RHEL corpus.

1. **System performance:** A RHEL 9 server is responding slowly. Which built-in
   command can I run to get a broad view of process, memory, paging, I/O, and
   CPU activity?
2. **Disk I/O:** A customer reports slow disk I/O on a RHEL 9 host. Which
   documented utility focuses on block-device I/O, and what package provides
   it?
3. **Performance profile:** How can an administrator ask TuneD for a profile
   recommendation, apply a profile, and verify which profile is active?

These are fixed comparison prompts, not additional training examples. The
current corpus does not support broad claims about telecom carrier networks
or SaaS products outside the documented RHEL topics.
