# Qwen3 native template qualification

The project owner approved these exact `tokenizer_config.json`
`chat_template` members as the basis for Apache-2.0 native adaptations.
Admission uses the pinned repositories' actual Apache-2.0 `LICENSE` files.
The mutable model-card license links are not admission authority and do not
prevent the in-tree route. The complete Git trees and file identities were
checked, and no alternate license or upstream NOTICE candidate was present
in the assessed trees. The [attribution](../LICENSES/ChatML-NOTICE.txt)
preserves the publishers' copyright notices and official source links.

| Official Qwen revision | Formatter | Render and span cases | Logical errors | Host token sequences |
|---|---|---:|---:|---:|
| [Qwen3-0.6B `c1899de`](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca) | hybrid | 21 | 5 | 23 |
| [Qwen3-14B `40c0698`](https://huggingface.co/Qwen/Qwen3-14B/tree/40c069824f4251a91eefaf281ebe4c544efd3e18) | hybrid | 21 | 5 | 23 |
| [Qwen3-30B-A3B-Instruct-2507 `0d7cf23`](https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507/tree/0d7cf23991f47feeb3a57ecb4c9cee8ea4a17bfe) | Instruct-2507 | 21 | 5 | 23 |

The two hybrid revisions share exact source bytes, but run the full input
and tokenizer checks independently. The hybrid variant consumes
`reasoning_content` or inline thinking delimiters according to the last
real user message, and its generation prompt distinguishes explicit
`enable_thinking: false` from null or absence. Instruct-2507 has neither
of those behaviors. Cases include missing and null content, multiple
tools and tool replies, exact JSON spelling including Unicode and decimal
values, generation-prompt variants, and continuation whitespace.

Qualification checks `NATIVE_ONLY` with no managed root and
`COMPARE_WITH_PYTHON` with the real worker, plus rendered UTF-8 and
logical error parity against the pinned Transformers helper and
Vulformer HF token-ID parity. It does not establish a GGUF, processor,
Web/HTTP, model-loading, or inference claim. No weights, tokenizer assets,
or original template are retained for these three releases.

## Reproduce offline

From each exact revision, place `LICENSE`, `README.md`,
`tokenizer_config.json`, `tokenizer.json`, and `generation_config.json`
in its lowercase slug directory in `~/tmp/`. Copy the corresponding
retained `tree-evidence.json` into each directory. The
[manifest](../fixtures/t6/qwen3/manifest.json) pins both Git and payload
identities. A Git checkout can authenticate the tree and regular blobs
without checking out weights, and its tokenizer LFS pointer pins the
tokenizer payload SHA-256.

Use the [shared ABI library and Vulformer tokenizer probe](LEGACY_TEXT_QUALIFICATION.md),
the managed worker, and the pinned development reference venv:

```sh
tools/run_with_deadline.sh 220 "$REFERENCE_PYTHON" -I \
  qualification/t6/verify_qwen3.py \
  --reference-inputs "$INPUTS" --host-tokenizer-probe "$HOST_PROBE" \
  --library "$TEMPLARITY_LIBRARY" --managed-root "$MANAGED_ROOT"
```
