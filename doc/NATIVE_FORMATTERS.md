# Native chat-template formatters

ABI v0.2 can render the [qualified Gemma 4 sources](GEMMA4_TEMPLATE_QUALIFICATION.md)
without a Python environment. This is compiled, model-template-specific
formatting over validated JSON, not a Jinja interpreter. The ABI, public
structures, and the legacy v0.1 registry are unchanged.

## Selection and policies

The dispatcher takes the exact bytes of the single template supplied by the
host. The byte count is a fast rejection check; SHA-256 establishes identity.
Neither a model name, a guessed family, a tokenizer label, a shared prompt
prefix, nor filename is a selector. Bundles still use the generic Jinja
worker. The four accepted identities are distinct:

| Source | UTF-8 bytes | SHA-256 |
|---|---:|---|
| Google Gemma 4 standard, 12B / 31B / 26B-A4B | 18683 | `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` |
| Google Gemma 4 edge, E2B / E4B | 18569 | `0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5` |
| Templarity standard adaptation | 18024 | `cb42c167ccc2039c46fd8b2c1cafe906ab84ed2acefbcd7df2e95b74af70dcdc` |
| Templarity edge adaptation | 17910 | `472791ebcfde2384b8550de09ee5a6286fceb90b30b42bb4fdebf65c1f4fe3a6` |

The exact origin commits, immutable admission evidence, and variant-specific
tokenizer checks remain independent of runtime selection. The formatter does
not use the tokenizer identity to format; the result returns the caller's
exact identity and special-token policy. No host token-ID support is inferred
for an untested revision or tokenizer.

- `NATIVE_ONLY` uses the eligible formatter with or without a worker root.
  An ineligible source or value shape returns `FallbackDisabled/DisabledByPolicy`.
- `ALLOW_PYTHON` also prefers the eligible native formatter, even when a
  worker root is configured. Otherwise it uses the existing worker if
  available. A native render's logical error is never retried in Python.
- `COMPARE_WITH_PYTHON` requires native eligibility and a usable worker.
  Both arms run under the same operation deadline. Matched successful
  bytes and spans return `BACKEND_COMPARED_NATIVE_AND_PYTHON`;
  matching logical errors return the error. Mismatched output, errors,
  or success versus error produce their distinct comparison details.
  An unavailable worker is reported as unavailable, not as a template
  mismatch. An ineligible native side does not start a worker.

Generic validation, projection accounting, and outer template selection
retain their precedence. Model-specific eligibility uses the already
decoded ordered JSON; native execution does not parse JSON again. Bounded
output, logical loop work, cancellation, deadline and result publication
remain within the existing v0.2 entry and completion boundary. No partial
bytes or spans escape on error.

## Gemma 4 input scope

- Missing messages default to an empty array. Messages are objects with
  user, assistant, system, developer or tool roles. Text may be absent,
  null, or UTF-8; structured content uses arrays of objects with string
  text for text parts. Image, video and audio parts only emit their model
  markers. A first system/developer turn may use text parts; it is not a
  media turn.
- The formatter handles the separate standard/edge generation suffixes,
  `bos_token`, boolean or null thinking options, explicit/history
  reasoning, and same-model-turn continuation. Final-message continuation
  supports `content` (Boolean or named), including the last structured
  text block, reference whitespace semantics and conflicts with generation
  prompting or tracking. These exact sources contain no generation blocks
  so tracked spans are empty.
- Tools use function declarations and bounded JSON properties, object
  arguments, call IDs, separate results, and legacy embedded results.
  Nested JSON, Unicode values, and finite numbers are supported. Mapping
  keys that the template sorts and schema types it uppercases are restricted
  to ASCII; this preserves the qualified case-insensitive order without a
  Unicode case-mapping dependency. The known non-object call-argument
  rejection occurs in native rendering, with the same logical error.
- Other roles, shapes, continuation fields and bundle modes are outside
  this native domain and are routed before rendering. Templarity does not
  load media, expand soft tokens, execute tools, tokenize, or run models.

Use the [installed native example](INSTALL.md#render-without-python) or
the [qualification commands](GEMMA4_TEMPLATE_QUALIFICATION.md#repeat-offline).
SmolLM3, Qwen2.5, Mistral/Mixtral and Qwen3 remain on the generic worker.
Qwen3 coverage requires exact official revisions and template evidence
for the host's intended variants; do not infer coverage from its model
family name or from a deployment's GGUF filename.
