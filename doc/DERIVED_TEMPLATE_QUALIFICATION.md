# SmolLM3 and Qwen2.5 template adaptations

Phase T6 retains Apache-2.0 adaptations of two exact approved sources.
The [redistribution record](../fixtures/t6/derived/THIRD_PARTY.md) describes
the changes and applicable notices. The
[SmolLM3](../fixtures/t6/derived/smollm3/admission-record.json) and
[Qwen2.5](../fixtures/t6/derived/qwen25/admission-record.json) admission
records identify the official sources, commits, trees, and licenses. The
[manifest](../fixtures/t6/derived/manifest.json) pins the changed bytes
and the external tokenizer inputs. We do not retain the original
templates or tokenizer assets.

The adaptations reorganize the Jinja structure but preserve the actual
model input where qualified. This includes special tokens, default prompt
wording, spaces, and newlines. The upstream template remains the reference;
the adaptation is not an authenticated substitute for its source identity.
These are development fixtures. Templarity does not install or fetch them;
Vulformer continues to supply its host-selected template. The original and
adapted exact source identities each dispatch natively within the documented
[native input scope](NATIVE_FORMATTERS.md#text-formatter-scope).

| Approved source | Exact UTF-8 results and generation-span matches | Logical errors | Complete host token sequences |
|---|---:|---:|---:|
| SmolLM3-3B `a07cc9a04f16550a088caea529712d1d335b0ac1`, `chat_template.jinja` | 21 | 3 | 23 |
| Qwen2.5-7B-Instruct `a09a35458c702b33eeacc393d103063234e8bc28`, `tokenizer_config.json` → `chat_template` | 16 | 6 | 18 |

Both official and modified sources run with `NATIVE_ONLY` and no managed
root, and with the actual worker through `COMPARE_WITH_PYTHON`.
Render cases use the exact official source in the pinned Transformers Jinja
helper as the reference for rendered bytes and generation spans; the ABI
checks also compare result identities. Error cases check the qualified
logical category and detail. The host check feeds the actual ABI result into
Vulformer's production HF tokenizer, compares all token IDs with
Tokenizers 0.22.2, and checks both turn delimiters for atomicity.

Both models exercise `continue_final_message` on a final assistant message
ending in spaces, a tab, and a newline. The render preserves that suffix
without generation spans. SmolLM3 uses the boolean form and Qwen2.5 names
the `content` field. A separate ABI-only case per model verifies that
continuation with generation tracking enabled returns
`ContinuationFailure/ConflictWithGenerationTracking`.

Six additional SmolLM3 cases per source check context instructions against
each identity's own reference. They cover normal and whitespace-sensitive
`custom_instructions`, null and invalid types, shadowing by a leading system
turn, and pre-render fallback for an unshadowed official `system_message`.
These cases are separate from the shared render and host-token inventory.

The cases cover text CHAT, generation prompts, state and role differences,
SmolLM3 thinking selection and date-bearing preambles, and selected tool
schemas and transcript formatting. They do not establish tool execution
support, host-side tool lowering, GGUF parity, media, model loading,
or inference.

## Reproduce offline

1. Prepare `smollm3/` and `qwen25/` under a scratch input directory in
   `~/tmp/`. From the official pinned revisions above, supply
   `tokenizer.json`, `tokenizer_config.json`, and
   `generation_config.json` for each. Also supply SmolLM3's
   `chat_template.jinja` and `README.md`, and Qwen2.5's `LICENSE`.
   Copy the matching tracked `tree-evidence.json` into each directory.
   The verifier checks these external files before use. It does not
   fetch anything or accept a replacement Qwen2.5 template override.
2. Prepare the installed Templarity shared library and managed root
   with the current release lock. Build the Vulformer tokenizer probe
   from commit `086524a9a4b7d81c04443c1e3da4b03cc5db15cd` against that
   revision's CPU Release `libvulformer.so`, as in the
   [legacy text qualification](LEGACY_TEXT_QUALIFICATION.md).
3. Run the verifier with the development reference venv. It authenticates
   the Transformers helper bytes and relevant package versions; this is
   not a rerun of the historical T1.2 platform-qualified capture. The
   date check uses the ABI worker's actual clock under UTC and C locale.
   Run both arms on the same UTC date.

```sh
env TZ=UTC LC_ALL=C tools/run_with_deadline.sh 150 "$REFERENCE_PYTHON" -I \
  qualification/t6/verify_derived.py \
  --reference-inputs "$INPUTS" --host-tokenizer-probe "$HOST_PROBE" \
  --library "$TEMPLARITY_LIBRARY" --managed-root "$MANAGED_ROOT"
```
