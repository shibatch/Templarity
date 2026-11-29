# C API v0.2

Include `<templarity/templarity_v0_2.h>` and link
`Templarity::templarity`. Both static and shared builds use this header.
The [minimal C example](../examples/render.c) includes error handling and
cleanup. See [installation](INSTALL.md) for creating the worker and passing
its root. For the separate legacy generation, see [C API v0.1](C_API.md)
and the [compatibility policy](ABI_COMPATIBILITY.md).

## Create and render

1. Zero-initialize `templarity_v0_2_renderer_config`, set
   `struct_size = sizeof(config)` and `abi_version = TEMPLARITY_V0_2_ABI_VERSION`.
   To enable Python, set `managed_fallback_root` to `VIEW_PRESENT` and
   provide the absolute installed root as a UTF-8 byte view (maximum
   4,096 bytes). Otherwise leave it absent. Creation copies this input;
   it does not open the root or start a worker.
2. Fill a zero-initialized, size-tagged `templarity_v0_2_render_request`.
   Supply a nonempty `operation_id`, exact `template_source` for
   `TEMPLATE_SINGLE` or the members and exact selected name for
   `TEMPLATE_BUNDLE`, a JSON object as `context_json`, a nonempty
   `tokenizer_identity`, the host's `add_special_tokens` choice,
   a fallback policy, and the operation timeout. Bundle keys are exact,
   in-memory names: includes, imports and inheritance cannot read files.
3. Call `templarity_v0_2_renderer_render` with distinct result and failure
   output locations. Read the owned observation with its `get_info`
   function. Release it with the matching release function, then close
   and release the renderer when finished.

Set the exact `sizeof` and numeric version 2 on all four size-tagged
structures, including getter outputs. Smaller sizes, larger sizes,
nonzero reserved fields, malformed views, and unknown enum values are
rejected. No extension-tail or unknown-bit behavior is implied.
Text views are exact UTF-8 bytes, not NUL-terminated strings;
`{NULL, 0}` is an empty view. A null pointer with a nonzero count is
a call-level error. Keep request views and the bundle array alive and
unchanged until the synchronous call returns.

The context is strict ordered JSON: duplicate keys, invalid UTF-8, embedded
NUL, and non-finite numbers are rejected. Integer syntax is bounded to
signed 64-bit and excludes bare `-0`. Standard finite decimal/exponent
spellings, including `1.0`, `-0.0`, and `1e-7`, produce bounded binary64
values; nonzero underflow to zero is rejected. The application may pass
`messages`, `tools`, `documents`, and other template data. When absent,
`messages` defaults to `[]`; `tools` and `documents` default to null.
The wrapper owns `add_generation_prompt`; set its request field rather
than putting it in the context.

Continuation can select the final message's `content` or a named field.
It conflicts with either a true generation prompt or enabled generation
tracking. With tracking enabled, a result's spans are ordered, half-open
UTF-8 byte offsets, not characters or tokens. The result also contains the
operation ID, selected template identity, rendered digest, backend, and
the supplied tokenization metadata. The library never tokenizes.

## Policy and errors

- `ALLOW_PYTHON` prefers an eligible native formatter; otherwise it
  requires a usable installed v0.2 worker. A native error is not retried.
- `NATIVE_ONLY` does not start a worker. An ineligible source or input
  returns `FallbackDisabled/DisabledByPolicy`.
- `COMPARE_WITH_PYTHON` compares one native and one Python observation
  under the same deadline. If no native formatter is eligible it fails
  before worker startup.

See [native formatter identities and scope](NATIVE_FORMATTERS.md).

Call-level `INVOKE_OK` publishes one result; `INVOKE_LOGICAL_FAILURE`
publishes one logical failure with a stable numeric category/detail and
optional diagnostic. All other invocation statuses publish neither.
No string diagnostic or process state is a public error selector. Generic
context decoding, operation ID, source selection and bounds, and context
projection precede backend selection. Backend-dependent Jinja syntax,
environment and graph checks run only if a backend can evaluate them.

## Ownership, concurrency, and timeouts

The application owns all three handle types. Result and failure views are
borrowed from their immutable owner; they survive renderer close or release
but not release of their owner. Concurrent getters are allowed; do not
race release against any use or another release.

Render, cancel and close can run concurrently on a live renderer. An
operation ID must be unique among active renders on that renderer.
Successful cancellation of an active operation commits a
`Cancelled/HostCancellation` observation. Close stops new admissions,
drains admitted calls under their own deadlines, and performs bounded
cleanup. Concurrent and subsequent close calls observe the finalized
status. Cleanup failure still closes the renderer and is reported as an
invocation failure. Release drains if needed and consumes the handle even
on cleanup error; the caller must synchronize release with all other use.
The render timeout is a single monotonic budget from public entry,
including startup and worker execution; zero is already expired.

## Environment and limits

The worker supports the bounded Jinja environment documented in the
[logical specification](ABI_V0_2_LOGICAL_CONTRACT.md). It includes
`raise_exception`, the compatibility `tojson` filter, the `generation`
block, and [`strftime_now(format)`](STRFTIME_NOW_AMENDMENT.md), which uses
local time at each call. Use a fixed timezone and locale when comparing
date-bearing outputs. No arbitrary objects, external loaders, Python
callbacks, model downloads, or runtime dependency acquisition are exposed.

Selected maxima are 1 MiB of raw context, 64 JSON levels, 768 bytes per
number token (before conversion), 512 KiB per template, 64 bundle members
and 2 MiB total bundle source, 8 MiB output, 8,192 spans, and 600,000 ms per
operation. The renderer configuration does not lower these logical maxima.
See the [complete bounds](../contracts/t4.5.2/bounds.json), [numeric statuses
and field contracts](ABI_V0_2_C_CONTRACT.md), and [effective precedence
amendment](../contracts/t4.5.4/precedence-amendment.json).
Those frozen definitions describe their original snapshots; apply the
[time helper](../contracts/time-helper-v1/contract.json) and [finite
number](../contracts/json-number-v1/contract.json) successors to current use.
