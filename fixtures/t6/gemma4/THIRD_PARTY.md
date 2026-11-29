# Gemma 4 Apache-2.0 template adaptations

The two modified templates are derived from the official Google Gemma 4
templates attributed to the **Google Gemma Engineering Team**. They are
distributed under the [Apache License, Version 2.0](../../../LICENSES/Apache-2.0.txt),
not under the Templarity project's Boost license. The source headers
identify the modifications.

- `standard.jinja`: 12B, 31B, and 26B-A4B, at the exact commits in their
  separate `admission-record.json` files.
- `edge.jinja`: E2B and E4B, at the exact commits in their separate
  `admission-record.json` files.

The rewrites factor common named-field and media marker formatting and
simplify delimiter insertion and reasoning removal. They keep the
upstream-visible prompt text, marker spelling and variant whitespace.
The records identify the exact original file hashes and the verified
[Google Apache-2.0 license text](https://ai.google.dev/gemma/docs/gemma_4_license).
None of the five authenticated trees has a root `NOTICE` candidate.
Original template bytes, publisher cards, and tokenizer input files are
supplied externally for qualification and are not distributed here.
