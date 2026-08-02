# Templarity Logical Request and Result Contract v1

## Status and scope

This document is the normative T0.2 logical contract. The words **must**,
**must not**, **required**, and **rejected** are normative. It freezes logical
data and host/renderer responsibility; it does not define an implementation,
public C layout, worker protocol, error number, allocator, or transport.

The schema family uses JSON Schema Draft 2020-12:

| Logical identity | Schema `$id` | Repository file |
|---|---|---|
| `templarity.render-request.v1` | `https://schemas.templarity.dev/templarity.render-request.v1.schema.json` | `schemas/templarity.render-request.v1.schema.json` |
| `templarity.render-result.v1` | `https://schemas.templarity.dev/templarity.render-result.v1.schema.json` | `schemas/templarity.render-result.v1.schema.json` |
| `templarity.tokenization-contract.v1` | `https://schemas.templarity.dev/templarity.tokenization-contract.v1.schema.json` | `schemas/templarity.tokenization-contract.v1.schema.json` |
| `templarity.normalizer-contract.v1` | `https://schemas.templarity.dev/templarity.normalizer-contract.v1.schema.json` | `schemas/templarity.normalizer-contract.v1.schema.json` |

Every schema object is closed with `additionalProperties: false`. Arbitrary
template-visible data is permitted only through the typed ordered-value
containers defined below. A future field or block requires a new compatible
schema decision; it does not silently disappear under v1.

## 1. Strict JSON layer

Before JSON Schema evaluation, a v1 decoder must:

1. enforce the raw request byte limit;
2. accept exactly UTF-8 without a BOM, malformed sequences, decoded surrogate
   scalar values, or field-prohibited U+0000;
3. reject duplicate member names in every JSON object at every depth;
4. accept JSON objects and arrays only within the depth and node bounds;
5. reject `NaN`, positive or negative infinity, fractional syntax, exponent
   syntax, leading zeroes, and negative zero; and
6. accept number tokens only in canonical signed decimal integer form
   `0` or `-?[1-9][0-9]*`, followed by the field-specific range check.

JSON Schema cannot enforce duplicate source keys, raw UTF-8 byte lengths,
surrogate validity after escape decoding, lexical number spelling, aggregate
checked addition, or authenticated identity. Passing a schema never bypasses
these strict-decoder and semantic gates.

### Ordered objects and numbers

Ordinary JSON object order in the envelope is not template-visible and has no
semantic meaning. Every arbitrary object that can be observed by a template,
including tool parameter schemas, object-form tool arguments, documents,
media metadata, and built-in-tool configuration, uses:

```json
{
  "kind": "object",
  "members": [
    {"name": "first", "value": 1},
    {"name": "second", "value": "x"}
  ]
}
```

Member order is semantic and is preserved when constructing the profile's
mapping. Member names are non-empty UTF-8 strings, are unique by exact decoded
UTF-8 bytes, and are never sorted. Ordered values are null, Boolean, signed
64-bit integer, non-NUL string, ordered array, or ordered object. Floating
point and decimal values are deliberately absent from v1. This restriction
avoids promising Python `json.dumps` byte parity across unrestricted native
floating-point formatting. JSON-text tool arguments preserve their original
string bytes and must independently contain one strict JSON value; they are not
coerced into object form.

Missing members, explicit null, empty strings, empty arrays, and empty ordered
objects remain distinct through validation and rendering.

## 2. Outer call and request envelope

The future typed renderer call supplies these values outside `request_json`:

- `compatibility_profile`;
- `fallback_policy`; and
- the bounded UTF-8 JSON bytes conforming to `templarity.render-request.v1`.

The JSON envelope does not duplicate the compatibility profile or fallback
policy. The normalizer, processor, and tokenizer identities remain inside JSON
because they bind the logical input and returned host-tokenization contract.
`processor_identity` is always present and nullable. It must be an
authenticated non-null identity if any message contains a media block, and it
must be null when no media block is present. T0.3 maps the outer fields to the
public C ABI and freezes error/status behavior.

Caller-provided capability names, bits, raw hashes, canonical hashes,
placeholder occurrences, emitted literals, output spans, or expansion counts
are not request fields.

## 3. Template bundle and selection

`template.owner` is `tokenizer` or `processor`. `template.bundle` is exactly
one non-NUL source (`kind: single`) or a non-empty ordered candidate list
(`kind: named`). A named candidate has an exact non-empty name and exact
source. Candidate names are unique. Candidate array order is retained for
diagnostics but is not exposed to templates, does not break a selection tie,
and never authorizes dispatch.

`template.selection` is one of:

- `profile_default` for the pinned owner-specific reference rule;
- `named` with one exact candidate name; or
- `inline_source` with the exact explicit non-name source accepted by the
  pinned reference API.

For the first profile, explicit inline source wins. Explicit named selection
requires that exact candidate. Processor profile-default selection requires
`default`. Tokenizer profile-default selection uses `tool_use` when the
`tools` member is present, including an empty array, and that candidate exists;
otherwise it requires `default`. A single bundle with profile-default selects
its source. Other bundle/selection combinations fail. No architecture, family,
delimiter, structural similarity, or caller hash participates.

After selection, the renderer computes `raw_hash` over the selected source's
exact decoded UTF-8 bytes. No Unicode normalization, line-ending conversion,
whitespace trimming, BOM insertion/removal, or NUL repair occurs. Embedded NUL
and invalid Unicode are rejected. The host owns and authenticates acquisition;
the renderer owns selection, hashing, and an implementation-required deep copy
before caller storage can cease to be valid.

## 4. Messages and structured content

Messages remain in request order. Roles are the closed v1 set `system`,
`developer`, `user`, `assistant`, and `tool`; unknown roles fail instead of
being coerced. A profile or formatter may support only a subset and must fail
capability/profile gating for the rest.

`content` may be absent, null, a string, or an ordered array. An array contains
only `text` and `media` blocks. Empty string and empty array are valid distinct
values. Every block has an explicit discriminator, and unknown block types are
schema failures.

A media block carries `media_kind` (`image`, `video`, or `audio`), an opaque
`mid:` identifier, a source-shape discriminator, and optional ordered metadata.
It grants no authority to open a path, URL, base64 payload, stream, device,
environment variable, or network resource. A field named `url`, path, payload,
literal, occurrence, span, or expansion count is not accepted. The renderer
does not test whether the opaque identifier names a real resource.

Media annotations refer to original request `message_index` and
`content_block_index`, before normalizer projection. Normalization may change
the profile-visible shape but never these indices or occurrence order.
Every media request requires the authenticated top-level processor identity;
individual blocks never select or override it.

## 5. Reasoning and options

Reasoning absence is represented by an absent message member. Present
reasoning is a discriminated object:

- `source` is `reasoning`, `reasoning_content`, or
  `tagged_assistant_content`;
- `state: null` represents an explicit null for that exact source field; and
- `state: value` carries `content`, where `""` remains an empty value.

This closed source vocabulary cannot authorize access to an arbitrary message
property. Profile projection reconstructs only the named reference field.
Tagged assistant content is input representation for a formatter that has
qualified tagged-history recovery; response parsing remains outside rendering.

All option members are optional. A present null, false, or empty value remains
present for capability derivation and profile behavior; schemas do not invent
defaults. The options are:

- nullable `add_generation_prompt`;
- nullable `continue_final_message`, otherwise `{enabled, final_field}` where
  `final_field` is `content`, `reasoning`, or `reasoning_content`;
- nullable `enable_thinking` and `preserve_thinking`;
- nullable `reasoning_effort` from `low`, `medium`, or `high`;
- nullable authenticated `model_identity`;
- nullable strict calendar `current_date`; and
- nullable ordered data-only `builtin_tools`.

`add_generation_prompt: true` and an enabled continuation are mutually
exclusive. Explicit date is bounded request data only for a template that
directly consumes it. It is not equivalent to `strftime_now`; templates using
that helper remain rejected by the first profile.

## 6. Tools, calls, results, and documents

Tool definitions are data-only function records containing name, nullable or
absent description, and an ordered-object parameter schema. Python callables,
module names, source code, executable handles, and callbacks are not logical
request types.

Assistant tool calls retain request order, a bounded opaque call ID, `function`
type, name, and arguments. Arguments are a discriminated union of ordered
object or exact strict-JSON text. Neither form is coerced into the other. Call
IDs are unique within a request. The universal envelope does not impose a
model-specific length such as nine characters; each profile/formatter applies
its qualified rule after the universal 512-byte bound.

Tool results use role `tool`, `tool_call_id`, optional name, and the normal
content representation. Profile semantic validation requires the ID where the
selected template does and correlates it without reordering. Documents are
ordered objects. The first profile preserves the T0.1 rule that each document
must be a mapping while title/text requirements remain formatter-specific.

## 7. Special tokens and tokenizer identity

`special_tokens` is an ordered array of unique names and exact nullable values.
Absence of a name, a present null value, and an empty value are distinct. The
renderer validates formatter-required names and returns the exact required
name/value/atomicity set in the tokenization contract.

`tokenizer_identity` has syntax
`urn:templarity:tokenizer:sha256:<64 lowercase hex digits>` and is authenticated
by the host. It identifies the tokenizer contract; it does not expose token
IDs, vocabulary, files, added-token tables, or loading authority to Templarity.
The result tells the host whether ordinary special tokens are added, whether
the template owns BOS/EOS, and which literals must be atomic. The host executes
the tokenizer and verifies final IDs.

## 8. Render-input normalizer identity

The identity format is:

```text
urn:templarity:normalizer:<profile-key>:<name>:v1:sha256:<semantic-file-digest>
```

The lowercase SHA-256 is over the exact normalizer semantic-contract file.
`contracts/t0.2/normalizers.json` binds the short profile key to the full
compatibility profile and records file path, byte count, and digest. The first
two identities are:

- explicit no-normalization: the `none` contract; and
- the qualified processor mapping of logical image media with
  `source_shape: image_url` to the pinned pre-Jinja `{type: image, url:
  <opaque media_id>}` reference shape.

The host obtains the identity from authenticated model/processor metadata. The
renderer resolves and hashes the semantic contract, requires the exact outer
compatibility profile, verifies backend/registry support, applies only that
operation, and echoes the identity in the result. Empty string is never none.
Missing, unknown, mismatched, or unsupported identities fail closed; T0.3
assigns the status mapping. Normalization never loads media and never accepts a
family or processor name as authority.

## 9. Capability vocabulary and derivation

`contracts/t0.2/capabilities.json` freezes 22 logical names:

```text
StringContent NullContent StructuredContent System Developer GenerationPrompt
ContinueFinalMessage ThinkingInput ThinkingOption ReasoningEffort
ModelIdentity ToolDefinitions ToolCalls ToolResults Documents ImagePlaceholder
VideoPlaceholder AudioPlaceholder EnvironmentDate OrderedObjectObservation
ResponseContract BuiltInTools
```

The renderer derives capabilities before selecting a normalizer or backend.
Presence is observable: null, false, empty string, empty array, and empty
ordered object derive the field's capability just as a non-empty value does.
Notably, a present empty `tools` array derives `ToolDefinitions` because T0.1
tokenizer selection observes non-null tools. A present `content: null` derives
`NullContent`, while absent content does not. A present
`options.model_identity`, including null, derives `ModelIdentity`. Only exact profile-and-entry
evidence may classify a supplied value as verified ignored; otherwise an
unused-but-supplied value fails gating.

The request contains no capability set. A backend must support every derived
required capability for the exact profile, normalizer, and processor identity
or null combination. The result reports
both required and exercised sets; exercised is a superset of required, and may
include only known vocabulary names. T0.3 assigns public bit values and
error/status mappings.

## 10. Successful render result

`templarity.render-result.v1` is a logical fixture/protocol-independent success
record. Every required field is present; null is used only where the schema
explicitly says not applicable or not yet known. Empty strings do not stand for
unknown.

The result binds exact rendered UTF-8, backend, nullable selected candidate
name, renderer-computed raw hash, paired nullable canonical hash/version,
compatibility profile, exact applied normalizer identity, nullable response
contract identity, required/exercised capabilities, and the host-tokenization
contract. Canonical hash and version are either both present or both null.

Native results require authenticated registry semantic, registry entry, and
native formatter identities. Python results require all three native-only
fields to be null. A Python result still reports the selected template and raw
hash. Backend resolution and failures are T0.3 concerns; the successful field
combinations are frozen here.

The rendered string is complete before success publication. Implementations
encode it once as UTF-8, enforce the byte bound, build and validate all
annotations, and publish an immutable owned result. No partial result is
returned.

### Successful request/result correlation

A successful result is valid only relative to the exact request and typed
outer call that produced it:

- `compatibility_profile` exactly equals the outer-call profile;
- `selected_template_name` equals the selected named candidate, or is null for
  single and inline-source selection, and `raw_hash` is SHA-256 over the exact
  selected source bytes;
- result normalizer and tokenization-contract tokenizer identities exactly
  equal the request identities;
- when request `processor_identity` is non-null, every media annotation echoes
  it exactly; when it is null, no media annotation is permitted;
- the exact `(profile, normalizer, processor identity or null, derived required
  capabilities)` combination must be accepted by the registry entry or Python
  fallback contract;
- a non-null request `response_contract_identity` is echoed exactly; absent or
  explicit-null request state maps to result null, while presence still affects
  `ResponseContract` derivation;
- `required_capabilities` exactly equals the renderer-derived request set; and
- `exercised_capabilities` contains that complete set and no unknown name.

Any mismatch invalidates success; T0.3 assigns its public status. These rules
do not let result JSON become caller authority and do not define worker IPC.

## 11. Host-tokenization contract and media annotations

`templarity.tokenization-contract.v1` contains the authenticated tokenizer
identity, `add_special_tokens`, template-owned BOS/EOS flags,
generation-prompt application, exact required special tokens, nullable
profile tokenizer mode, and ordered media annotations. It never contains token
IDs or media tensors.

Required special-token names are unique. Every annotation tokenizer identity
must equal its enclosing tokenization-contract identity. The remaining
request/result identity checks are defined by the successful-correlation rules
above.

For each emitted media occurrence, the renderer produces one annotation with:

- original request message and content-block indices;
- opaque media ID and kind;
- exact emitted literal and a half-open UTF-8 byte span `[start,end)`;
- atomic-token requirement;
- constant expansion owner `host_processor`;
- authenticated processor and tokenizer identities;
- required metadata names; and
- fixed count plus rule text, or dynamic count rule identity.

Annotation order equals rendered occurrence order. Spans are non-empty,
in-range, monotonically ordered, and non-overlapping, and each exact byte slice
must decode to the recorded literal. Every request media block consumed by the
formatter has exactly one matching annotation; extra, missing, reordered, or
mismatched annotations fail. Indices always refer to original request content,
not normalized mappings. The host processor owns media loading, dynamic
expansion, tensors, counts, and final validation; Templarity returns neither
expanded placeholders nor media inputs.

## 12. Bounds

All hard maxima are format-level v1 limits selected independently for this
bounded library. A renderer instance must configure an equal or lower positive
limit for every applicable surface; it may not raise a hard maximum. No
host-specific default is frozen. T0.3 chooses configuration ABI placement and
concurrency/queue defaults. `contracts/t0.2/bounds.json` is the machine-readable
copy of this table and its measurement rules.

Raw JSON and raw field-slice limits are measured before JSON unescaping. All
other string limits are decoded UTF-8 bytes, not code points. A raw field slice
is the exact source byte interval occupied by that member's JSON value.
Nesting counts the root as depth 1. Nodes count every object, array, string,
number, Boolean, and null; member names are measured as strings but not
additional nodes. Result metadata uses a deterministic logical-size account:
each object member name and string value contributes its UTF-8 bytes, and each
container, integer, Boolean, or null contributes eight bytes. The rendered
string is excluded from that account and measured separately.

| Surface | Hard maximum | Measurement |
|---|---:|---|
| request JSON | 16 MiB | raw UTF-8 before decode |
| JSON nesting | 64 | decoded levels, root = 1 |
| JSON nodes | 1,000,000 | decoded nodes |
| templates | 64 | single source counts as 1 |
| template name | 256 B | decoded UTF-8 |
| one template source | 4 MiB | decoded UTF-8 |
| all template sources and inline source | 8 MiB | checked decoded sum |
| messages | 4,096 | array elements |
| role | 32 B | decoded UTF-8 |
| content blocks per message | 1,024 | array elements |
| content blocks total | 16,384 | checked sum |
| one text or reasoning value | 4 MiB | decoded UTF-8 |
| all text values | 12 MiB | checked decoded sum |
| all reasoning values | 8 MiB | checked decoded sum |
| tool definitions | 1,024 | array elements |
| tool calls | 4,096 | checked request total |
| tool results | 4,096 | role/tool-result messages |
| tool/function name | 256 B | decoded UTF-8 |
| tool-call ID | 512 B | decoded UTF-8 |
| tool definitions and arguments | 8 MiB | checked raw field-slice sum |
| documents | 1,024 | array elements |
| documents | 8 MiB | raw documents field slice |
| ordered-object members | 65,536 | per object and bounded by total nodes |
| ordered-object key | 256 B | decoded UTF-8 |
| media blocks | 16,384 | checked request total |
| media ID | 512 B | decoded UTF-8 |
| media metadata | 8 MiB | checked raw metadata-slice sum |
| special tokens | 1,024 | array elements |
| special-token name | 256 B | decoded UTF-8 |
| one special-token value | 1 MiB | decoded UTF-8 |
| all special-token values | 4 MiB | checked decoded sum |
| built-in tools | 256 | array elements |
| option non-identity string | 256 B | decoded UTF-8 |
| profile or any authenticated identity | 512 B | decoded UTF-8 |
| rendered UTF-8 | 64 MiB | encoded result bytes |
| media annotations | 16,384 | result elements |
| one emitted media literal | 1 MiB | UTF-8 bytes |
| media required-metadata names | 256 | elements per annotation |
| media required-metadata name | 256 B | decoded UTF-8 |
| fixed media expansion count | 16,777,216 | host-expanded tokens per occurrence |
| media count-validation rule text | 512 B | decoded UTF-8 |
| tokenizer mode | 256 B | decoded UTF-8 |
| logical capability set | 22 | unique closed-vocabulary names |
| canonicalizer version | 256 B | decoded UTF-8 |
| result metadata excluding rendered text | 8 MiB | checked logical-size account above |
| concurrent renders | 65,536 | conceptual hard cap; T0.3 mapping |
| queued worker requests | 65,536 | conceptual hard cap; T0.3 mapping |

For any aggregate, implementations perform checked addition before comparing.
Exact fit is accepted; one unit or byte over is rejected. Determinable input
limits fail before normalization or rendering. Normalization must not escape
the same message/block/node bounds. Output and metadata limits are checked
before immutable result publication. Integer overflow, a configured limit over
the hard maximum, or a one-over value fails with no partial output; T0.3 maps
the failure to public status.

## 13. Ownership and responsibility

| Responsibility | Host | Templarity |
|---|:---:|:---:|
| Authenticate model, tokenizer, template, processor, normalizer metadata, media metadata | yes | validates supplied identities/contracts |
| Acquire exact template source | yes | no filesystem/network acquisition |
| Parse bounded request and enforce logical contract | constructs input | yes |
| Select template and compute raw identity | no | yes |
| Validate/apply pre-Jinja normalizer | supplies authenticated identity | yes |
| Derive capabilities and gate backend | no caller authorization | yes |
| Resolve native/Python backend and render exact UTF-8 | no | yes |
| Construct and validate result/media annotations | validates on receipt | yes |
| Load/preprocess media, expand placeholders, create tensors | yes | never |
| Execute tokenizer and validate final token IDs/atomicity | yes | never |
| Admit and execute inference | yes, after rendering | never |
| Parse generated responses | host/application | never in v1 |

Logical input is borrowed for the duration of one call only. An implementation
must deep-copy any bytes retained past synchronous validation and must never
mutate caller storage. A successful result is independently owned and
immutable. Rendering invokes no host callback and accesses no host filesystem,
network, environment, tokenizer, model, media, or inference state. Rendering
and host tokenization complete before inference admission.

C pointer lifetime, allocator selection, concurrency synchronization,
close/drain behavior, fallback snapshots, worker handshake, IPC framing,
status numbers, and static/shared-library behavior remain T0.3.

## 14. Enforcement layers and fixtures

| Rule class | Enforcing layer |
|---|---|
| UTF-8, BOM, duplicate source keys, surrogate and lexical number rules, raw request bytes | strict JSON decoder before schema |
| Required fields, closed objects, discriminators, enums, array counts, scalar ranges | Draft 2020-12 schema |
| decoded UTF-8 byte limits, checked aggregates, depth/nodes | logical bounds validator |
| template selection combinations, unique candidate/token/call/member names, option conflicts | request semantic validator |
| authenticated profile/normalizer/processor/tokenizer/response/registry identity and capability support | renderer dispatch gate |
| selected source/hash, request/result identities, exact derived capabilities, media occurrence correlation, UTF-8 spans, and backend combinations beyond schema | result semantic validator |

`fixtures/t0.2/valid/` contains schema-valid representative requests and
results. `fixtures/t0.2/invalid-cases.json` records exact expected rejection
layers for raw invalid bytes, schema-invalid mutations, semantic mutations,
and deterministic exact/one-over generators. Intentionally malformed JSON is
retained under `fixtures/t0.2/invalid-json/` without formatter repair. Large
one-over cases are generated only in memory from their compact descriptions.

The T0.2 contract manifest records exact artifact identities and validation
results. Fixture success does not implement a production parser or validator.
