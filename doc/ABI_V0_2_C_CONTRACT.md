# ABI v0.2 public C contract

## 1. Status and authority

This document is the normative T4.5.3 definition of the public C ABI over the
frozen [T4.5.2 logical contract](ABI_V0_2_LOGICAL_CONTRACT.md). The standalone
candidate header is
[`templarity_v0_2_candidate.h`](../contracts/t4.5.3/templarity_v0_2_candidate.h).
No production library implements or exports these declarations yet. The
installed historical [`templarity.h`](../include/templarity/templarity.h), its
16 symbols, and current package behavior remain ABI v0.1 evidence.

The source API generation is numeric `2`, and the binary layout/calling
generation is independently numeric `2`:

```c
#define TEMPLARITY_V0_2_API_VERSION UINT32_C(2)
#define TEMPLARITY_V0_2_ABI_VERSION UINT32_C(2)
```

These values mean “second public generation.” They are not an encoding of the
Templarity software direction `0.2`, a package version, a stable-ABI level, a
SONAME, or a SOVERSION. T4.5.3 makes no long-term compatibility promise and
does not decide any package or shared-library identity.

The machine authorities are
[`api.json`](../contracts/t4.5.3/api.json),
[`logical-errors.json`](../contracts/t4.5.3/logical-errors.json), and
[`lifecycle.json`](../contracts/t4.5.3/lifecycle.json). The manifest retains
the exact T4.5.2 contract manifest as its only authenticated root rather than
copying or regenerating frozen logical artifacts.

## 2. Public objects and symbols

The ABI has three opaque owning objects:

- `templarity_v0_2_renderer` is mutable, thread-safe as specified below, and
  caller-owned;
- `templarity_v0_2_result` is one immutable successful observation; and
- `templarity_v0_2_logical_failure` is one immutable completed logical
  failure.

It defines exactly nine functions:

```text
templarity_v0_2_renderer_create
templarity_v0_2_renderer_render
templarity_v0_2_renderer_cancel
templarity_v0_2_renderer_close
templarity_v0_2_renderer_release
templarity_v0_2_result_get_info
templarity_v0_2_result_release
templarity_v0_2_logical_failure_get_info
templarity_v0_2_logical_failure_release
```

There is no public worker, process, environment, package, protocol, probe,
readiness, requirements, registry-candidate, profile, normalizer, processor,
media, capability, queue, PID, generation, interpreter, executable, endpoint,
or retry object. There are no callbacks and therefore no callback re-entry
contract.

Pointer and null behavior is closed per function. `renderer_create` requires
non-null configuration and renderer-output pointers. `renderer_render`
requires a non-null renderer and request plus non-null, distinct result and
failure output locations. For render, each non-null output location is set to
null before validating the locations; either null location returns
`INVOKE_NULL_POINTER`, while two aliased locations return
`INVOKE_INVALID_OUTPUT_LOCATIONS`. `renderer_cancel` and `renderer_close` require a
non-null renderer. `result_get_info` and `logical_failure_get_info` require
both their non-null immutable owner and non-null info output. A null renderer
passed to `renderer_release` is accepted and returns `INVOKE_OK`; null result
and logical-failure releases are no-ops because those two release functions
return `void`. Every other required null pointer returns `INVOKE_NULL_POINTER`.

## 3. C value and structure rules

Every enum storage typedef is exactly `int32_t`. Every count is `size_t`.
Operation time is `uint64_t` milliseconds. Generation-span endpoints are
`uint64_t` half-open rendered UTF-8 byte offsets. SHA-256 values are exactly 32
digest bytes, not NUL-terminated hexadecimal strings.

Structures use the target platform's ordinary C member layout and alignment,
with no packing directive. Functions use the target platform C calling
convention selected by `TEMPLARITY_V0_2_CALL`. Producer and consumer must use
compatible target C ABIs. `size_t` intentionally follows that ABI's unsigned
size type; every field requiring a contract-fixed width uses `<stdint.h>`.

`templarity_v0_2_byte_view` is a pointer and byte count. `{NULL, 0}` and a
non-null zero-length view are both structurally valid when the field permits
empty. `{NULL, nonzero}` is always
`TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW`. A view is never implicitly
NUL-terminated. A textual view is decoded as exact UTF-8 bytes with no
normalization, trimming, or line-ending conversion. Field-specific validation
then rejects invalid UTF-8, embedded NUL, empty mandatory text, or a byte-count
limit. Byte limits never count Unicode scalar values.

`templarity_v0_2_template_member_view` follows the same shape rule:
`{NULL, 0}` and `{non-NULL, 0}` are structurally valid, while `{NULL, nonzero}`
is `TEMPLARITY_V0_2_INVOKE_INVALID_ARRAY_VIEW`. The bundle contract later
requires one through 64 elements. The array and every byte view it reaches are
borrowed for the complete synchronous render call.

Renderer configuration, render request, result-info output, and
logical-failure-info output have the exact current T4.5.3 size and begin with:

```c
size_t struct_size;
uint32_t abi_version;
uint32_t reserved_zero;
```

The pointer is checked before the prefix is read. `struct_size` must equal the
candidate header's exact `sizeof` value; smaller is `STRUCT_TOO_SMALL`, and
larger is `UNSUPPORTED_ABI_VERSION` because T4.5.3 defines no extension tail.
`abi_version` must be numeric 2. Every named reserved scalar and every element
of a reserved array must be zero. Every enum must be a named value. Unknown
enum values and nonzero reserved storage are invocation failures, never
forward-compatible guesses. A later ABI may define a different size or
extension rule without changing this one.

Getter callers zero-initialize the complete output, then set `struct_size` and
`abi_version`. Once that safe prefix is accepted, a getter clears the entire
known output before it validates the source object. It publishes borrowed
views only on `INVOKE_OK`.

## 4. Renderer configuration and native-only construction

`templarity_v0_2_renderer_config` contains only an optional opaque managed
fallback root. `VIEW_ABSENT` requires an empty view and creates a renderer with
no configured Python fallback. `VIEW_PRESENT` requires non-empty valid UTF-8,
no NUL, and at most 4,096 bytes. The root is trusted application-installation
configuration, is deep-copied before renderer publication, and identifies
only one opaque installation root. It cannot identify a package, interpreter,
executable, module, command, argument, environment value, protocol, endpoint,
or network resource.

Creation never opens that root, starts a process, inspects an environment, or
uses filesystem, environment-variable, or network authority. An absent root
fully supports renderer construction and `NativeOnly` use with only the C
header and native library. It requires no Python headers, `libpython`, Python
interpreter, Jinja2, MarkupSafe, Transformers, worker, process, or pipe
support. Root availability and later private environment handling belong to
T4.5.4 and later sessions and add no new public object.

The 4,096-byte root maximum is a C configuration/admission bound, not a second
logical render limit and not a caller-lowered copy of the 26 frozen maxima.
After the optional-state enum and view shape have passed their general checks,
an absent non-empty value or a present value that is empty, invalid UTF-8,
contains NUL, or exceeds that bound returns `INVOKE_INVALID_CONFIGURATION`.

`renderer_create` requires non-null configuration and output pointers. When
the output location is non-null it is set to null before configuration
validation. Success publishes exactly one renderer. Every failure leaves it
null.

## 5. Render request

`templarity_v0_2_render_request` represents the logical request directly. It
does not wrap the structure in a second JSON envelope and contains no
historical per-message, tool, document, special-token, processor, media,
profile, normalizer, or capability fields.

| C field | Frozen logical meaning |
|---|---|
| `operation_id` | Non-empty exact UTF-8 operation correlation ID |
| `template_kind` | `single` or `bundle` discriminator |
| `template_source` | Exact single source; empty is valid |
| `template_members` | Closed ordered bundle of exact name/source pairs |
| `selected_template_name` | Exact selected bundle member name |
| `context_json` | One strict ordered-JSON UTF-8 byte view; empty bytes are structurally valid but fail logical JSON decoding |
| `add_generation_prompt` | Absent, null, false, or true |
| `continuation` | Absent, null, false, true, or named final-message field |
| `continuation_field_name` | Used only by `CONTINUATION_FIELD` |
| `track_generation` | Absent, false, or true |
| `tokenizer_identity` | Exact non-empty host-owned tokenizer identity |
| `add_special_tokens` | Exact host-tokenization Boolean |
| `fallback_policy` | `NativeOnly`, `AllowPython`, or `CompareWithPython` |
| `operation_timeout_ms` | One 0–600,000 ms operation timeout |

The C type makes null, string, Boolean, and negative timeout values
unrepresentable. A value above 600,000 produces the logical
`ResourceLimit/OperationTimeoutMaximum` before a deadline endpoint exists.
Zero is the only valid already-expired timeout.

The operation ID is a logical field and, only after it passes its logical
rules, an active-operation correlation key. The C boundary classifies the
submitted view once before active publication, but does not emit that
classification until its frozen T4.5.2 position: complete strict context
decoding precedes operation-ID validation, while operation-ID validation
precedes template selection. Within operation-ID classification, empty or any
NUL-containing view first produces `InvalidRequest/SemanticViolation`. Of the
remaining views, a byte count above 256 next produces
`ResourceLimit/OperationId`, including when the over-limit bytes are also
invalid UTF-8. At or below 256 bytes, invalid UTF-8 produces
`InvalidRequest/InvalidUtf8`. The over-limit-plus-invalid-UTF-8 ordering is the
explicit C-ingress decision because that byte sequence has no direct T4.5.2
JSON-string representation. Each failure is published with
`INVOKE_LOGICAL_FAILURE`, no result, and a failure whose operation-ID state is
`FAILURE_OPERATION_ID_REJECTED`.

Both `{NULL,0}` and `{non-NULL,0}` are structurally valid byte views. For
`context_json`, either empty representation reaches strict JSON decoding and
produces `InvalidRequest/JsonSyntax`; it is not an ABI shape failure. A null
pointer with a nonzero byte count remains `INVOKE_INVALID_BYTE_VIEW` and
publishes neither result nor logical failure.

Context decoding uses the exact retained T4.5.2 strict decoder and bounds, not
the permissive defaults of a general JSON library. In particular, duplicate
members produce `InvalidRequest/DuplicateMember`; `NaN`, exponent notation,
negative zero, and the other numeric forms assigned that frozen detail produce
`InvalidRequest/InvalidNumber`. These outcomes precede operation-ID logical
classification even when the submitted ID is itself invalid.

All other valid-shape request bytes are logical input. Invalid template or
context UTF-8, NUL, JSON, schema, selection, semantics, and hard maxima map to
the frozen logical vocabulary. An ABI shape error such as a null pointer with
a nonzero size, unknown option enum, or nonzero reserved field is an invocation
failure and publishes no logical object.

## 6. Single source and closed bundle

For `TEMPLATE_SINGLE`, `template_source` may be empty,
`template_members.count` is zero, and `selected_template_name` is empty. For
`TEMPLATE_BUNDLE`, `template_source` is empty, the ordered member count is one
through 64, and the selected name is non-empty. Every member name is non-empty
valid UTF-8 without NUL and at most 256 bytes. Names are byte-exact and unique.
Every source is valid UTF-8 without NUL, may be empty, and is at most 524,288
bytes. Total source bytes are at most 2,097,152. Selection must match exactly
one member.

Names that resemble relative or absolute filesystem paths remain inert
in-memory keys. Includes, imports, inheritance, and macro lookup use only the
supplied bundle. No filesystem, package, URL, environment, callback, or
network loader exists.

## 7. Invocation status and logical-failure separation

`templarity_v0_2_invocation_status` describes whether the C call itself was
well-formed and whether an owned logical observation was published. It has
closed values for success, completed logical failure, null pointers, malformed
views/arrays/structures, unknown enums, allocation failure, renderer state,
active-ID collision, unknown cancellation target, and internal failure.

Its values are a newly assigned closed dense range from 0 through 16 in the
v0.2 declaration order. The overlap of small integers with any historical
status has no compatibility meaning; no invocation or logical numeric value
is inherited from ABI v0.1.

`renderer_render` requires non-null, distinct `out_result` and `out_failure`
locations. Each non-null location is set to null before output-location,
renderer, or request validation.

- `INVOKE_OK` publishes exactly one complete immutable result and no failure.
- `INVOKE_LOGICAL_FAILURE` publishes exactly one complete immutable logical
  failure and no result.
- Every other invocation status publishes neither.
- If allocation of either owned observation fails, the call returns
  `INVOKE_OUT_OF_MEMORY` and publishes neither.

Before a valid operation ID becomes visible to cancel, admission allocates its
copy and minimum owned logical-failure storage needed to publish a
category/detail without a diagnostic. An invalid submitted ID instead
requires only the minimum failure storage and never becomes cancellable.
Failure of this preparation returns `INVOKE_OUT_OF_MEMORY` before registry
publication. This is why a cancel call that has returned `INVOKE_OK` can
guarantee a subsequent owned `Cancelled/HostCancellation` observation even
under later allocation pressure. Optional diagnostic allocation may fail
closed to absence.

There is no global or thread-local last error, and call-level failures do not
acquire an operation ID, category, detail, or diagnostic. Worker startup,
protocol, interpreter, environment, package, process, path, and OS diagnostics
do not become public logical details. The public fallback observation remains
exactly `FallbackUnavailable/QualifiedFallbackUnavailable`.

`INVOKE_INTERNAL_FAILURE` is limited to an ABI-object, lifecycle, or other
call-level invariant that prevents publication of a completed logical
observation, including private close cleanup. After render admission, an
invariant in the logical render pipeline publishes
`InternalInvariant/InvariantViolation`; it is not silently converted to a
call-level failure. Allocation failure while constructing either complete
owned observation remains the explicit all-or-nothing
`INVOKE_OUT_OF_MEMORY` exception.

The 16 logical categories and every category-specific detail have unique
public `int32_t` values in
[`logical-errors.json`](../contracts/t4.5.3/logical-errors.json). Category and
detail are always used as a valid pair from that closed mapping; numeric order
has no precedence meaning and no value is inherited from ABI v0.1.

## 8. Immutable logical failure

One logical failure owns the exact category/detail, an explicit operation-ID
availability state, and an optional diagnostic. When
`operation_id_state == FAILURE_OPERATION_ID_AVAILABLE`, `operation_id` owns
the exact submitted non-empty valid UTF-8 ID without NUL and of at most 256
bytes. When the submitted operation ID itself failed any of those logical
rules, `operation_id_state == FAILURE_OPERATION_ID_REJECTED` and
`operation_id` is the canonical `{NULL,0}` view. This C-only representation
preserves the frozen category/detail and precedence when the invalid submitted
ID cannot satisfy the T4.5.2 JSON logical-failure schema; it does not alter
that frozen schema or make the rejected bytes a correlation identity.

Diagnostic `VIEW_ABSENT` carries an empty view.
`VIEW_PRESENT` may carry empty text or at most 4,096 valid UTF-8 bytes. When
internal prose is longer, it is truncated only at a UTF-8 code-point boundary.
Absence, presence, wording, and truncation do not change category/detail
identity. A diagnostic never exposes Python/Jinja exception class, traceback,
module or dependency prose, path, OS error, worker message, or protocol fact as
a stable observation.

All returned views are borrowed from the immutable failure and remain valid
until it is released. They do not depend on the renderer, caller input, or a
private worker buffer. `logical_failure_release(NULL)` is a no-op. A non-null
release must not race a getter or another release.

## 9. Immutable success and correlation

One result owns and exposes:

- exact rendered UTF-8 and exact admitted operation ID;
- `TEMPLATE_SINGLE` with absent selected name, or `TEMPLATE_BUNDLE` with the
  exact non-empty selected name;
- SHA-256 over exact selected-source UTF-8 bytes;
- `BACKEND_NATIVE`, `BACKEND_PYTHON_FALLBACK`, or
  `BACKEND_COMPARED_NATIVE_AND_PYTHON`;
- an ordered array of zero through 8,192 generation spans;
- exact tokenizer identity and `add_special_tokens`; and
- SHA-256 over exact rendered bytes.

Every generation span is `[start_byte,end_byte)` using `uint64_t` UTF-8 byte
offsets. Endpoints are at most the rendered byte count, lie on UTF-8 code-point
boundaries, are ordered, and do not overlap. Equal endpoints represent an
empty emitted region. Character and token offsets are never published.

The result is published only after exact correlation with operation ID,
selection/name, selected-source digest, backend policy, generation spans,
tokenizer identity, special-token choice, and rendered digest. It owns all
bytes and spans. Views remain valid until result release and survive renderer
close/release and caller-storage mutation after render returns.
`result_release(NULL)` is a no-op. A non-null release must not race a getter or
another release.

## 10. Deadline, cancellation, concurrency, close, and release

A renderer accepts concurrent renders while Open. There is no public queue
size, concurrency limit, lowered logical-limit structure, or worker session
state. After call-level validation, a render accepted while Open is counted as
an in-flight synchronous call for close/drain even when its submitted
operation ID later fails logically. Allocation or private admission failure
before a logical observation exists is an invocation failure. Each valid
operation ID is unique among active operations in one renderer. A collision
returns `OPERATION_ID_IN_USE` with no result or logical failure.

The submitted operation ID is classified once into a bounded typed fact before
registry publication, without changing where its logical error is observed.
Minimum failure storage and any valid ID copy are prepared before publication.
Only a valid unique ID enters the cancellable registry. The renderer therefore
never exposes a cancellable operation that lacks the resources required for
the cancellation observation; an invalid-ID call remains drainable but is
never cancellable by ID.

For every call that reaches logical request processing, one monotonic start
timestamp is captured at public render entry. ABI pointer/structure safety and
timeout range validation occur before an endpoint may be constructed; after a
valid timeout is known, the endpoint is derived
from that original entry timestamp. The resulting one non-resetting interval
covers logical validation, unique-ID admission, backend work, any private queue or
lazy startup, compilation, rendering, IPC, comparison, correlation,
allocation, and publication. Exact-boundary completion fails as frozen in
T4.5.2.

Another thread may cancel one active operation by exact ID. Cancel first
validates only the byte-view pointer/size shape. Any structurally valid empty,
invalid-UTF-8, NUL-containing, over-limit, not-yet-published, or otherwise
nonmatching ID cannot identify an active valid key and returns
`OPERATION_NOT_FOUND`. Under one operation-registry linearization point a
matching call marks the active operation and returns `OK`. Once cancel returns
`OK`, the render publishes exactly `Cancelled/HostCancellation`; cancellation
wins over an uncommitted timeout or other logical outcome. If complete
publication removes the ID first, cancel returns `OPERATION_NOT_FOUND` and
cannot mutate the immutable observation. Cancel remains available for active
operations while Closing and returns `RENDERER_CLOSED` after Closed.

The first close changes Open to Closing, rejects later renders with
`RENDERER_CLOSING`, does not implicitly cancel admitted renders, drains them
under their own bounded operation deadlines, performs bounded private cleanup,
and then reaches Closed. Concurrent close calls join the same transition and
return its same final invocation status. Close on Closed is idempotent `OK`.
Render on Closed returns `RENDERER_CLOSED`. Close exposes no worker shutdown
timeout or process observation; T4.5.4 must define a private bounded cleanup
mechanism without expanding this ABI.

The logical results or failures of drained renders do not change the close
status. Successful bounded cleanup returns `OK`; a private cleanup invariant
returns `INTERNAL_FAILURE`, but the transition still publishes Closed. Those
are the only non-argument close outcomes.

`renderer_release(NULL)` returns `OK`. Non-null release performs the same
close-and-drain if necessary, destroys the renderer, and returns the final
invocation status. It consumes the renderer even if private cleanup reports
`INTERNAL_FAILURE`. Release must not race render, cancel, close, or another
release. A caller that needs an explicit synchronization point calls close and
then release.

Result and logical-failure getters are safe concurrently for immutable reads.
Their release functions must not race a getter or another release of the same
object. Renderer create calls on independent objects are safe; render, cancel,
and close have exactly the concurrency described above.

## 11. Singular frozen hard bounds

The ABI has no caller-configurable copy of logical limits. The following 26
T4.5.2 maxima are the single logical authority:

| Name | Maximum | Unit and C boundary |
|---|---:|---|
| `raw_context_json` | 1,048,576 | raw `context_json` bytes before decode |
| `json_depth` | 64 | decoded levels, root object is one |
| `json_nodes` | 100,000 | decoded values, excluding names |
| `object_members` | 16,384 | members in one decoded object |
| `object_members_total` | 65,536 | checked members in projected context |
| `array_items` | 65,536 | items in one array |
| `array_items_total` | 99,994 | checked items in projected context |
| `object_key` | 1,024 | decoded UTF-8 bytes in one context key |
| `string_value` | 262,144 | decoded UTF-8 bytes in one context string |
| `number_token` | 768 | raw ASCII bytes before number conversion |
| `operation_id` | 256 | submitted UTF-8 bytes; logical `ResourceLimit/OperationId` above the maximum |
| `tokenizer_identity` | 512 | UTF-8 bytes in request/result correlation |
| `continuation_field_name` | 1,024 | UTF-8 bytes when continuation is named |
| `template_source` | 524,288 | UTF-8 bytes in one borrowed source view |
| `template_member_name` | 256 | UTF-8 bytes in one name/selection view |
| `template_members` | 64 | elements in the borrowed member array |
| `template_sources_total` | 2,097,152 | checked source bytes in one bundle |
| `template_ast_nodes` | 200,000 | parsed nodes across all members |
| `include_inheritance_depth` | 32 | active template frames |
| `loop_iterations` | 100,000 | checked total iterations |
| `range_items` | 100,000 | items in one range |
| `macro_template_recursion` | 128 | active calls |
| `generation_regions` | 8,192 | result span elements |
| `rendered_utf8` | 8,388,608 | owned result UTF-8 bytes |
| `diagnostic_utf8` | 4,096 | optional failure diagnostic UTF-8 bytes |
| `operation_timeout` | 600,000 | request milliseconds |

Every applicable byte-oriented ABI qualification uses multibyte UTF-8 at
exact fit and one byte over. Aggregates use unsigned 64-bit checked addition.
The removed decoded-context and result-metadata aggregates do not exist in the
header, mappings, lifecycle, or qualification model.

## 12. Validation and publication precedence

For render, call-level checks occur in this order: required distinct output
locations; renderer pointer; request pointer and exact structure contract;
and enum domains and pointer/count shapes. Both empty `context_json` view
representations pass these shape checks. The renderer must then be Open and
admits the call into its close/drain count. It classifies the operation ID once
without yet publishing a logical error, allocates minimum failure storage and
any valid ID copy, checks valid active-ID uniqueness, and atomically publishes
only a valid ID to the cancellable registry. Timeout maximum is classified
logically before deadline construction.

Logical processing then follows frozen T4.5.2 precedence. In particular, the
exact retained strict context decoder observes raw bounds, lexical failures,
duplicate members, canonical-number failures, schema rules, and context bounds
before the stored operation-ID classification; operation-ID validity and its
256-byte bound are observed before template selection. Thus invalid JSON plus
an invalid ID is `InvalidRequest/JsonSyntax`; duplicate context members plus
an invalid ID is `InvalidRequest/DuplicateMember`; and `NaN`, exponent
notation, or negative zero plus an invalid ID is
`InvalidRequest/InvalidNumber`. An invalid ID plus an invalid selection is the
operation-ID `InvalidRequest/SemanticViolation`. A NUL-bearing 257-byte ID is
also `InvalidRequest/SemanticViolation`, while a NUL-free 257-byte ID is
`ResourceLimit/OperationId` even when it also contains invalid UTF-8. Every one
of those outcomes returns
`INVOKE_LOGICAL_FAILURE`, publishes no result, and publishes exactly one
failure object.

Input is borrowed without mutation for the complete synchronous call. The
renderer copies a logically valid operation ID before active publication so
cancel never depends on caller storage. A caller must otherwise keep the
request, member array, and all referenced bytes readable and unchanged until
render returns. Renderer
creation similarly borrows configuration for that call and deep-copies its
optional root before return.

No partial result or logical-failure field becomes observable. A call-level
failure publishes no owned observation. No operation is automatically retried.
All private worker loss, restart, protocol, and environment behavior remains a
later implementation concern and cannot change these public rules.

## 13. Definition-only qualification boundary

T4.5.3 qualification compiles strict C11 and C++17 consumers in static,
shared-build, and shared-use macro states without linking an implementation.
It mechanically cross-checks every type, field, enum, mapping, declaration,
bound, state table, ownership rule, and retained-root identity. Its executable
contract model covers request option states, view/array validation,
publication atomicity, exact invocation status and result/failure publication
for operation-ID `M`, `M + 1`, empty, invalid-UTF-8, overlapping
NUL/UTF-8/bound, and strict-context precedence cases, both empty context-view
representations, cancellation races, close/drain behavior, and mutation
negatives. This defines the later implementation target; it is not fake
runtime behavior and exports no production symbol.

T4.5.4 is the next session: production Jinja2/MarkupSafe-only fallback worker
and private process integration. Provisioning, packaging, support matrices,
SONAME/SOVERSION, installer work, Vulformer integration, and Windows
qualification remain later work.
