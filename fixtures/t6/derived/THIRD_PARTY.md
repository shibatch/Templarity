# Apache-2.0 template adaptations

Templarity distributes these modified qualification templates under the
[Apache License, Version 2.0](../../../LICENSES/Apache-2.0.txt). They are not
relicensed under Templarity's Boost license.

- [SmolLM3-3B](https://huggingface.co/HuggingFaceTB/SmolLM3-3B/blob/a07cc9a04f16550a088caea529712d1d335b0ac1/chat_template.jinja),
  Hugging Face. The [fixed model card](https://huggingface.co/HuggingFaceTB/SmolLM3-3B/blob/a07cc9a04f16550a088caea529712d1d335b0ac1/README.md)
  declares Apache-2.0. Templarity reorganized the reasoning, system preamble,
  tool signature construction, and transcript formatting.
- [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/tokenizer_config.json),
  the `chat_template` member. **Copyright 2024 Alibaba Cloud.**
  The [fixed upstream LICENSE](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/LICENSE)
  is Apache-2.0. Templarity reorganized the system preamble, ordinary turns,
  and adjacent tool-response grouping.

Each file identifies its origin and modification. The accompanying
admission records pin the original source and license evidence and record
that neither exact upstream tree contains a root `NOTICE` candidate.
The official source files are external verification inputs, not included
here. The [fixture manifest](manifest.json) identifies the modified files
separately from their originals.
