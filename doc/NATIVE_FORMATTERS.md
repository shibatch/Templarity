# Native chat-template formatters

ABI v0.2 can render qualified templates for Gemma 4, SmolLM3, Qwen2.5,
legacy Mistral/Mixtral, and Qwen3 without a Python environment. This is compiled, model-template-specific
formatting over validated JSON, not a Jinja interpreter. The ABI, public
structures, and the legacy v0.1 registry are unchanged.

## Selection and policies

The dispatcher takes the exact bytes of the single template supplied by the
host. The byte count is a fast rejection check; SHA-256 establishes identity.
Neither a model name, a guessed family, a tokenizer label, a shared prompt
prefix, nor filename is a selector. Bundles still use the generic Jinja
worker. The accepted identities are exact:

| Source | UTF-8 bytes | SHA-256 |
|---|---:|---|
| Google Gemma 4 standard, 12B / 31B / 26B-A4B | 18683 | `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` |
| Google Gemma 4 edge, E2B / E4B | 18569 | `0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5` |
| [Unsloth Gemma 4 31B GGUF template](GEMMA4_TEMPLATE_QUALIFICATION.md#unsloth-gemma-4-31b-gguf-template) | 18924 | `845f1ee48e39fc942fe190da9df6a1c5db229e17a96ea08966ad1c9274e73d1b` |
| Templarity standard adaptation | 18024 | `cb42c167ccc2039c46fd8b2c1cafe906ab84ed2acefbcd7df2e95b74af70dcdc` |
| Templarity edge adaptation | 17910 | `472791ebcfde2384b8550de09ee5a6286fceb90b30b42bb4fdebf65c1f4fe3a6` |
| SmolLM3-3B official | 5598 | `3e0e275a527f249670056e0078e474eadbdd007c134b4fdfae5a7b3089702814` |
| Templarity SmolLM3 adaptation | 4752 | `607b396c2882291eeae085ad80dff1e9b9cbbb9c15b82e89ee2d40198dfe5873` |
| Qwen2.5-7B-Instruct official | 2507 | `cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f` |
| Templarity Qwen2.5 adaptation | 2612 | `29d0919b085f8819921c21c1e79d5de334509b2c834084abf2148b0f9eaa085e` |
| Legacy Mistral v0.1/v0.2 and Mixtral v0.1 | 1058 | `796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596` |
| Qwen3 hybrid, 0.6B and 14B | 4168 | `a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8` |
| Qwen3-30B-A3B-Instruct-2507 | 2630 | `64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326` |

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
  For a separate `role: "tool"` reply, an object in `content` is treated
  as a sequence by the source template: a nonempty object produces
  `UndefinedUse/UndefinedOperation`, while an empty object renders an
  empty text value. Objects in legacy embedded responses remain mappings.
  Nested JSON, Unicode values, and finite numbers are supported. Mapping
  keys that the template sorts and schema types it uppercases are restricted
  to ASCII; this preserves the qualified case-insensitive order without a
  Unicode case-mapping dependency. Google sources and their Templarity
  adaptations reject non-null, non-mapping call arguments with a
  template-controlled error.
- The exact Unsloth template uses the standard suffix and the same mapping
  formatting. It accepts string arguments without parsing them: if the
  trimmed string starts with `{` and ends with `}`, it inserts the
  interior of that one brace pair; otherwise it inserts the original
  string verbatim, including its whitespace. Other non-mapping types
  contribute no argument bytes. This rule is selected only by the exact
  template identity; it does not change worker provisioning.
- Other roles, shapes, continuation fields and bundle modes are outside
  this native domain and are routed before rendering. Templarity does not
  load media, expand soft tokens, execute tools, tokenize, or run models.

## Text formatter scope

The formatters consume arrays of JSON message objects. No format infers a
template from a model or deployment filename. They share bounded loop
accounting, local cancellation/deadline observation, and Boolean or named
`content` continuation. Unqualified shapes are selected for fallback before
rendering, not after a native error.

- [SmolLM3](DERIVED_TEMPLATE_QUALIFICATION.md) handles the thinking-mode
  directives, custom or overridden system preamble, local date in the
  worker's C-locale English format, XML and Python tool descriptions, and
  generation byte spans for completed assistant turns. Only the template's
  existing text or signature formatting is performed; tools are not executed.
  Without a leading system turn, the official source uses a nonempty
  context `custom_instructions` string verbatim; the adaptation ignores
  that variable. An unshadowed `system_message` is outside the native
  domain for the official source and requires the generic worker.
- [Qwen2.5](DERIVED_TEMPLATE_QUALIFICATION.md) handles the default or provided
  system turn, tool declarations, ordered JSON arguments, and grouped tool
  replies. Qwen2.5 and SmolLM3 preserve Python's container string conversion
  within an explicitly bounded ASCII/Latin-1 domain for *nested*
  strings/keys where the templates request Python repr. Normal text and
  Qwen JSON values retain unrestricted UTF-8.
- [Legacy Mistral/Mixtral](LEGACY_TEXT_QUALIFICATION.md) handles the optional
  initial system message or context `system_message`, alternating turns,
  BOS/EOS, and exact logical errors for content and role violations. A
  leading system turn shadows the context variable, even if its content is
  missing. These inputs do not define tools,
  thinking, generation spans, or media behavior.
- [Qwen3](QWEN3_TEMPLATE_QUALIFICATION.md) distinguishes hybrid instructions
  from Instruct-2507. It handles tool definitions, raw string or structured
  JSON arguments, grouped replies, and the hybrid reasoning placement and
  Boolean-false generation suffix. These templates have no generation blocks.

Use the [installed native example](INSTALL.md#render-without-python) or
the [per-model qualification commands](VERIFICATION.md#exact-template-and-feature-qualification).
