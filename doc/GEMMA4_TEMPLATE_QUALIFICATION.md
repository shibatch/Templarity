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

Each row is independently checked for 29 exact UTF-8 cases, six structured
logical-error cases, and 46 complete Vulformer HF token sequences
(including 17 individual control-token atomicity checks). The original and
modified templates both run with no managed root (`NATIVE_ONLY`) and
against the real worker (`COMPARE_WITH_PYTHON`). An out-of-domain role
also verifies pre-render fallback to Python. The pinned Transformers Jinja
helper supplies the independent render reference, and Tokenizers 0.22.2
supplies the token ID reference.
The production Vulformer tokenizer probe used the exact CPU Release
library at `086524a9a4b7d81c04443c1e3da4b03cc5db15cd`.

The inventory includes text and structured text, system/developer roles,
thinking selection and historical reasoning, tool declarations, nested
arguments, pending calls, legacy and role-based results, and image/video/
audio marker occurrences. Both string and array tool arguments are
rejected as template-controlled errors. Boundary cases include Unicode
whitespace, continuation of text and structured content, generation tracking
conflicts, multiple tool calls, and the exact and one-over loop budgets.
A separate tool reply with a nonempty object must fail with
`UndefinedUse/UndefinedOperation`; an empty object renders an empty
value, unlike a legacy embedded response mapping.
The standard group appends an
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
No Python or other production dependency was added for native execution.
The two adaptations remain development fixtures and have their own exact
runtime dispatch identities. See [the native input domain](NATIVE_FORMATTERS.md).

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

## Vulformer host boundary

The optional [host probe](../qualification/t6/vulformer_gemma4_probe.cpp)
uses Vulformer's actual `TemplarityChatHost` at
`086524a9a4b7d81c04443c1e3da4b03cc5db15cd`. It checks startup readiness,
a first message, a subsequent turn, thinking, and a tool-result history with
a nonexistent managed worker. This does not exercise an HTTP service or
model inference. Compile the host source against the installed Templarity
headers and library, using the same external checkout and CPU build as the
tokenizer probe:

```sh
tools/run_with_deadline.sh 120 c++ -std=c++20 \
  -I"$TEMPLARITY_PREFIX/include" -I"$VULFORMER/include" \
  -I"$VULFORMER/src/libvulformer" -I"$VULFORMER/external/nlohmann-json/include" \
  -I"$HOST_BUILD/gen_include" qualification/t6/vulformer_gemma4_probe.cpp \
  "$VULFORMER/src/libvulformer/templarity_chat_host.cpp" \
  -L"$TEMPLARITY_PREFIX/lib" -L"$HOST_BUILD" \
  -Wl,-rpath,"$TEMPLARITY_PREFIX/lib:$HOST_BUILD" \
  -ltemplarity -lvulformer -pthread -o "$HOST_CHAT_PROBE"
tools/run_with_deadline.sh 15 env PATH=/nonexistent \
  "$HOST_CHAT_PROBE" "$INPUTS/12b/chat_template.jinja"
```

## Unsloth Gemma 4 31B GGUF template

The [exact Unsloth GGUF template member](../fixtures/t6/gemma4/UNSLOTH.md)
has its own native identity. Compared with the admitted Google standard
source, the embedded template changes tool argument rendering: mappings
still use the existing format, but strings can pass through with one
outer brace pair removed, without JSON parsing. Arguments of other types
emit an empty body. Google sources still reject these non-null types.
There is no change to Python fallback or worker provisioning.

Qualification covers the standard Gemma 4 rendering inventory and
Unsloth-specific string and other argument types, including Unicode
whitespace, nested braces, non-JSON content, and original unbraced bytes.
It checks exact UTF-8, generation spans, logical errors, and the selected
backend under `NATIVE_ONLY` with no worker, `ALLOW_PYTHON`, and
`COMPARE_WITH_PYTHON` with a real managed worker. A same-size modified
template remains ineligible for native rendering and falls back under
`ALLOW_PYTHON`. The existing Google-derived standard route still rejects
the string argument accepted by the Unsloth variant.

For an offline repeat, extract only `tokenizer.chat_template` from a
local GGUF with the recorded template identity. Supply its exact UTF-8
bytes without adding a newline or normalizing whitespace. Use the pinned
reference venv and installed shared library and managed worker as above:

```sh
tools/run_with_deadline.sh 120 "$REFERENCE_PYTHON" -I \
  qualification/t6/verify_gemma4_unsloth.py \
  --template "$EXTRACTED_TEMPLATE" --library "$TEMPLARITY_LIBRARY" \
  --managed-root "$MANAGED_ROOT"
```

This is a render-boundary qualification, not a claim about GGUF token IDs,
automatic processor handling, host startup or model inference. Templarity
does not read GGUF containers; the host still supplies the exact template.
