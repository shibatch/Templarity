# T6 legacy Mistral/Mixtral text qualification

The T1.2 text corpus passes through production ABI v0.2 with
`NATIVE_ONLY` and no worker root and with `COMPARE_WITH_PYTHON` and a
real managed worker. The three exact sources share one native identity
and are qualified separately. This reuses the admissions, requests,
and Transformers reference captures from [T1.2](T1_REFERENCE_TOOLING.md);
it adds no new template bytes or admission decision.

| Official release and revision | Exact UTF-8 results | ABI logical errors | Host token sequences |
|---|---:|---:|---:|
| [Mistral-7B-Instruct-v0.1 at `ec5deb64`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.1/tree/ec5deb64f2c6e6fa90c1abf74a91d5c93a9669ca) | 17 | 10 | 19 |
| [Mistral-7B-Instruct-v0.2 at `63a8b081`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.2/tree/63a8b081895390a26e140280378bc85ec8bce07a) | 17 | 10 | 19 |
| [Mixtral-8x7B-Instruct-v0.1 at `eba92302`](https://huggingface.co/mistralai/Mixtral-8x7B-Instruct-v0.1/tree/eba92302a2861cdc0098cc54bc9f17cb2c47eb61) | 17 | 10 | 19 |

The ABI test preserves absent and null values, compares selected-source and
output identities, and checks the host tokenization handoff. The reference
`UndefinedError`, `TypeError`, and explicit template raises map respectively
to `UndefinedUse/UndefinedOperation`, `TemplateEvaluation/InvalidOperation`,
and `TemplateControlled/RaisedByTemplate`. ABI v0.2 does not promise the
reference exception class or message as a diagnostic.

Five additional ABI v0.2 cases per revision exercise the top-level
`system_message` context variable under `NATIVE_ONLY`, `ALLOW_PYTHON`
and `COMPARE_WITH_PYTHON`. Without a leading system turn, a string
(including an empty string) is included in the first instruction and
explicit null produces `TemplateEvaluation/InvalidOperation`. A leading
system turn shadows the context variable even when its content is missing.
These cases do not change the retained T1.2 capture or host-token inventory.

The host check passes the actual ABI result bytes to Vulformer's production
`HFTokenizer::encode_chat_template(text, false)`. It compares the complete
token sequence for each of the 17 results with Hugging Face Tokenizers 0.22.2,
and checks that `<s>` and `</s>` remain single tokens with IDs 1 and 2.
Vulformer CPU Release candidate `02c7110425e8da6bf0cf74acaded2e0f882e8bf6`
supplied the shared library; its separate local probe commit is
`086524a9a4b7d81c04443c1e3da4b03cc5db15cd`.

## Repeat the checks

Use the installed Templarity shared library and its provisioned worker.
Run the harness using the development reference Python with the T1.2
admission dependencies. The production worker runs in its own managed
environment. To run only the ABI comparison:

```sh
tools/run_with_deadline.sh 120 "$REFERENCE_PYTHON" -I \
  qualification/t6/verify_legacy_text.py \
  --library "$TEMPLARITY_LIBRARY" --managed-root "$MANAGED_ROOT"
```

For the host check, create one scratch directory per model slug under
`~/tmp/`. Place the corresponding retained `tokenizer_config.json` from
`fixtures/t1.2/sources` and the exact revisions' `tokenizer.json` and
`generation_config.json` there. The harness checks byte counts and SHA-256
for the external files before use. The three revisions share an official
`tokenizer.json` Git blob `1e9f59c515a01088e1f7f72b68ab99f92d15fb96`.
No tokenizer model, vocabulary, or generation configuration is retained in
this repository by T6.

Build `tools/templarity_tokenizer_probe.cpp` from the Vulformer probe
commit against the CPU Release shared library, including that checkout's
`include`, `src/libvulformer`, and `external/nlohmann-json/include`
directories. Then add `--tokenizer-inputs "$INPUTS"` (the parent of the
three input directories) and `--host-tokenizer-probe "$HOST_PROBE"` to the
harness command. Both the ABI and tokenizer comparisons were executed
with networking disabled.

This evidence covers the retained text cases and the HF tokenizer handoff.
It does not claim full model loading, inference, tools, media, GGUF tokenizer
parity, or other revisions. The original T1.2 reference capture was not
reproduced on the current host: the frozen capture runner requires its
exact Ubuntu 26.04 interpreter build and platform. The T6 comparison
revalidates the retained admissions and captured records and does not
change their authority.
