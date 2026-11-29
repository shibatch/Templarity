# Gemma 4 template qualification

Gemma 4 is the priority family for T6 follow-up. Five official instruction
revisions passed exact-file admission via the [linked Apache-2.0 v3
route](LINKED_APACHE_ADMISSION.md). The approved scope is their
`chat_template.jinja` only. The
[Apache-2.0 adaptation record](../fixtures/t6/gemma4/THIRD_PARTY.md)
retains upstream attribution and modification notices; the
[manifest](../fixtures/t6/gemma4/manifest.json) pins the two modified
files and all external tokenizer and configuration inputs.

| Exact upstream source | Adaptation | Upstream processor named by the tokenizer |
|---|---|---|
| [12B `707f0a3`](https://huggingface.co/google/gemma-4-12B-it/blob/707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7/chat_template.jinja) | standard | Gemma4UnifiedProcessor |
| [31B `842da37`](https://huggingface.co/google/gemma-4-31B-it/blob/842da3794eaa0b77d5f08bae87a17459d91ff475/chat_template.jinja) | standard | Gemma4Processor |
| [26B-A4B `4d7ae49`](https://huggingface.co/google/gemma-4-26B-A4B-it/blob/4d7ae4984b7db7de8f8457170b3f1a419ee76d52/chat_template.jinja) | standard | Gemma4Processor |
| [E2B `3e22461`](https://huggingface.co/google/gemma-4-E2B-it/blob/3e22461f65e89153144f8adb70e3b8c2cc9845a7/chat_template.jinja) | edge | Gemma4Processor |
| [E4B `ee0ef60`](https://huggingface.co/google/gemma-4-E4B-it/blob/ee0ef6023621cff504d758262d4e04895a5af4a2/chat_template.jinja) | edge | Gemma4Processor |

Each row independently passed 23 exact UTF-8 cases, two structured
logical-error cases, and 40 complete Vulformer HF token sequences
(including 17 individual control-token atomicity checks). These are
115 output, 10 error, and 200 token sequence checks in all. Both the
original and modified templates went through the actual ABI v0.2 managed
worker. The pinned Transformers Jinja helper supplied the independent
render reference, and Tokenizers 0.22.2 supplied the token ID reference.
The production Vulformer tokenizer probe used the exact CPU Release
library at `086524a9a4b7d81c04443c1e3da4b03cc5db15cd`.

The inventory includes text and structured text, system/developer roles,
thinking selection and historical reasoning, tool declarations, nested
arguments, pending calls, legacy and role-based results, and image/video/
audio marker occurrences. Both string and array tool arguments are
rejected as template-controlled errors. The standard group appends an
empty thought channel to the default non-thinking generation prompt;
the edge group does not. Sharing a template or tokenizer hash does not
substitute for testing an exact revision.

This qualifies the supplied Jinja inputs and pre-expansion HF
tokenization. It does not qualify automatic processor input
normalization, media-dependent soft-token expansion, media loading or
tensors, GGUF, model loading, inference, tool execution, or response
parsing. An exploratory offline `AutoProcessor` load could not instantiate
Gemma4UnifiedProcessor in the pinned renderer reference venv because
Pillow was absent. The Unified and standard processor configurations
are recorded separately for the next processor/host qualification.
No production dependency was added. The adaptations are development
fixtures, not a native registry or runtime replacement.

## Repeat offline

For each tag in the manifest, prepare a directory under `~/tmp/` with
the corresponding exact upstream `README.md`, `chat_template.jinja`,
`config.json`, `generation_config.json`, `processor_config.json`,
`tokenizer_config.json`, and `tokenizer.json`. Copy its retained
`tree-evidence.json` into the directory. Supply the [verified publisher
license text snapshot](https://gemma.ai/resources/apache-2.md.txt) as
`linked-license.md` in each directory. Authenticate each upstream file
against its Git blob, or against its Git LFS pointer hash for the shared
tokenizer JSON. Do not fetch model weights. The verifier checks the
source and these files against the reviewed identities before use.

Build and install the Templarity ABI v0.2 shared library with the
locked managed worker and build the production Vulformer HF tokenizer
probe as described in the [legacy text
qualification](LEGACY_TEXT_QUALIFICATION.md). Run:

```sh
tools/run_with_deadline.sh 220 "$REFERENCE_PYTHON" -I \
  qualification/t6/verify_gemma4.py \
  --reference-inputs "$INPUTS" --host-tokenizer-probe "$HOST_PROBE" \
  --library "$TEMPLARITY_LIBRARY" --managed-root "$MANAGED_ROOT"
```

Use the renderer development reference venv. Its helper and relevant
distribution identities are checked. Run with networking disabled;
the verifier has no acquisition step.
