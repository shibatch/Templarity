# T4.5.1 Jinja2-only compatibility qualification

## Outcome

T4.5.1 is implemented. An independent Jinja2/MarkupSafe-only candidate
reproduced every exercised behavior required from the pinned Transformers
reference, and no semantic gap requires Transformers in the production ABI
v0.2 fallback. Transformers remains a development and qualification oracle.

The comparison covered all 27 retained T1.2 cases, 55 additional
reference-versus-candidate cases, and 10 candidate-only closed named-bundle
cases. All 82 parity cases matched exactly. The candidate-only cases
established deterministic in-memory selection, include, import, macro import,
and inheritance, plus fail-closed duplicate, missing, outside-bundle, and
inclusion-cycle behavior. The retained report contains 67 successful and 25
error outcomes across both parity and candidate-only sets.

This result is investigation evidence. It does not freeze the ABI v0.2 logical
contract, implement the production worker, change the historical ABI v0.1
worker, or claim a Python/platform support matrix. T4.5.2 is the current next
target.

## Controlled evidence environments

The reference is profile
`hf-transformers-b3a36037-cpython314-jinja316-v1`:

- official Transformers commit
  `b3a36037d3feb22e3f0174b3dd4248fcc0f0f722`, tree
  `28cbc41359c860a1e1727958ca5037d2abf3a01b`;
- `chat_template_utils.py` at 26,143 bytes and SHA-256
  `3125114cf05646e7bc526ec30a6838da15bc9aa4591e42527e1012eaca3d276d`;
- CPython 3.14.4, Jinja2 3.1.6, MarkupSafe 3.0.3, and the complete retained
  installed distribution set; and
- retained reference-environment identity
  `sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49`.

Every reference-side invocation first ran the retained 31-family offline
profile probe and required its exact normalized output identity. The
comparison then called the pinned `render_jinja_template()` implementation
directly. No model, tokenizer, media, weights, inference, Hub request, or
runtime network operation was involved.

The independent candidate environment is recorded in
[`candidate-environment.json`](../qualification/t4.5.1/candidate-environment.json):

- CPython 3.14.4 with executable SHA-256
  `b8d8288faefdd300201f43fcf00f6f539a27218eeed3a3dff5ab10b9c4c99700`;
- only Jinja2 3.1.6 and MarkupSafe 3.0.3 installed;
- Jinja2 wheel SHA-256
  `85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67`;
- MarkupSafe wheel SHA-256
  `457a69a9577064c05a97c41f4e65148652db078a3a509039e64d3467b9e7ef97`;
  and
- candidate-environment identity
  `sha256:8764cd7f723c609428320c89ccf5bb0c5cce8df48c98e04de929f4f66cb842df`.

The candidate verifier checked the exact two-distribution inventory, relevant
installed source hashes, complete installed distribution-tree identities, and
absence of a discoverable Transformers module or distribution. A meta-path
guard rejects any later Transformers import. A
focused negative run injected a fake importable `transformers` package and
proved that candidate authentication failed before rendering. Running the
candidate side with the full reference environment likewise failed its exact
distribution boundary.

The historical T1.2 verifier additionally fixes the original qualification
kernel patch release. The current host reported Linux `7.0.0-29-generic`
rather than its recorded `7.0.0-28-generic`, so that legacy verifier stopped
at its platform check. By project-owner decision, kernel patch identity is not
a T4.5.1 compatibility requirement: it is not practical to align that value,
and it does not define Python/Jinja semantics here. The frozen verifier was
not changed. T4.5.1 instead authenticated the relevant reference environment
and source identities above, executed the retained 27 cases on both sides,
and also passed T3.5's independent authentication of all three retained
oracle records.

### Qualification identity versus supported versions

The exact versions and hashes above make this investigation reproducible;
they are observation identities, not a proposed production compatibility
predicate. Production fallback must remain practical across a broad qualified
range. In particular:

- a Linux kernel patch release is not part of the fallback compatibility
  identity; support should depend on required OS/process facilities rather
  than equality with the evidence host;
- CPython support is expressed at minor-version granularity, with compatible
  patches accepted within each qualified minor unless a concrete defect
  requires a narrower exception; and
- Jinja2 and MarkupSafe should use the widest behaviorally qualified version
  ranges. An exact wheel may still be recorded or provisioned for reproducible
  packaging, but that pin is not by itself the public support range.

T4.5.1 intentionally used one CPython 3.14/Jinja2 3.1.6/MarkupSafe 3.0.3
comparison point, as its task required. T4.5.2 must define behavior rather
than copying those patch identities into the logical contract, and later
packaging qualification must establish the supported version/platform matrix.
No broader version range is claimed as already tested by this investigation.

## Environment and wrapper classification

The complete machine-readable inventory is
[`environment-delta.json`](../fixtures/t4.5.1/environment-delta.json). It
retains the exact globals, filters, tests, policies, environment options,
source authority, classification, and executable evidence for every item.
The principal division is:

| Surface | Owner/classification | T4.5.1 result |
|---|---|---|
| Parser, expressions, statements, macros, filters, tests, lookup, Undefined, and rendering | Standard Jinja2 | Used unchanged |
| Immutable sandbox, `trim_blocks`, `lstrip_blocks`, no autoescape, and loop controls | Standard Jinja2 configuration | Candidate matches |
| `raise_exception` | Transformers environment addition | Narrow equivalent raises `jinja2.exceptions.TemplateError` |
| `tojson` | Transformers environment addition | Narrow direct `json.dumps` equivalent, without Jinja HTML escaping |
| `generation` tag | Transformers environment addition | Independent extension matches output and Python-character spans |
| `strftime_now` | Transformers environment addition | Feasible, but dynamic clock authority remains a T4.5.2 decision |
| Tool conversion and Conversation-object handling | Transformers wrapper | Excluded by the JSON-only ABI v0.2 domain |
| Data-only tools and document validation | Transformers wrapper | Reproduced narrowly |
| `add_generation_prompt` injection | Transformers wrapper | Reproduced narrowly; the option adds nothing by itself |
| Final-message continuation | Transformers wrapper | Reproduced narrowly, including exact failures and sentinel behavior |
| Closed named bundle and explicit member selection | Templarity direction | Implemented with a fresh in-memory loader and no fallback loader |

The ordinary environment snapshots were identical except for the local class
name of the generation extension (`AssistantTracker` versus
`GenerationTracker`). All six generation cases had exact semantic parity.
This class-name difference is private implementation detail, not a logical
gap.

### JSON-only boundary

The exercised projection contains ordered objects, arrays, UTF-8 strings,
integers, finite JSON numbers, Booleans, null, and missing object members.
Object insertion order remained observable. Missing values became ordinary
Jinja `Undefined`; null became Python `None`; empty strings, arrays, and
objects remained distinct values. Dict item and attribute-style lookup matched
on JSON objects.

Arbitrary Python objects, callbacks, methods supplied as tools, caller Jinja
extensions, and model/tokenizer objects are not part of this projection. Their
omission removes Transformers' callable-to-schema and Conversation-object
conveniences without narrowing the approved ABI v0.2 JSON domain.

## Exact behavior findings

`raise_exception(value)` raises `jinja2.exceptions.TemplateError` with the
same message on both sides. Syntax, undefined-variable, explicit-template,
sandbox, ordinary runtime, and wrapper errors retained their exact pinned
exception type and message; the comparator performs no error normalization.

The overridden `tojson` calls `json.dumps` with defaults
`ensure_ascii=False`, `indent=None`, `separators=None`, and
`sort_keys=False`. Unicode and mapping order are therefore preserved, and
HTML-sensitive characters are not escaped. The candidate also matched
explicit ASCII, indent, separator, and sorted-key options.

Loop `break` and `continue` use Jinja's standard loop-control extension.
Assignments, loop scope, macros, chained filters, tests, slicing, public safe
string/mapping methods, and immutable-sandbox rejection were exact matches.
The sandbox's standard `range` rejects more than 100,000 elements.

Generation tracking measures Python string-character offsets in the pinned
reference. For rendered `前雪😀後`, the generated region is characters
`[1,3)` but UTF-8 bytes `[3,10)`. The evidence records both. T4.5.2 should use
UTF-8 byte spans at the public byte-oriented boundary while treating the
pinned character spans as reference evidence; that recommendation is not yet
a frozen contract.

Continuation matched for ordinary strings and structured JSON content,
including empty, repeated, Unicode, whitespace-sensitive, named-field,
omitted, and transformed final values, and for the generation-prompt conflict.
For structured content, both sides select the last object containing `text`
even when a later non-text block exists. Empty and Unicode/whitespace text,
multiple text blocks, and the exact no-text `ValueError` also matched. The
pinned algorithm locates the last sentinel. If a template renders the final
field or selected structured text twice, an earlier private sentinel can
remain in output; focused cases record that exact behavior rather than hiding
it. Omitted or transformed sentinel output produces the exact pinned
`ValueError`.

Named-template lookup uses only the validated supplied mapping. Missing names,
`../outside`, and `/etc/passwd` are ordinary closed-loader misses, not
filesystem lookups. Duplicate members fail before environment publication.
Includes, imports, macro imports, and inheritance resolve deterministically
inside the bundle.

## Resource and determinism findings

Jinja remains capable of large range expansion, recursive macros, include
cycles, and expensive iteration. T4.5.2 must assign template, member, context,
depth, node, output, and aggregate limits, while the later worker contract
must retain one complete operation deadline. T4.5.1 exercised exact-fit and
one-over development bounds for external JSON, one template source, named
member count, and rendered output. Failed comparisons and over-limit renders
published no partial report.

Hash seeds `1` and `987654` produced identical observations. Candidate output
also remained identical under `LC_ALL=C`/`TZ=UTC` and
`LC_ALL=C.UTF-8`/`TZ=Pacific/Honolulu`. All qualification ran offline after
explicit dependency reconstruction.

The pinned environment exposes `strftime_now`, Jinja's `random` filter, and
the `lipsum` global. T4.5.1 did not freeze wall-clock- or random-dependent
fixtures. T4.5.2 must choose either explicit bounded time/date values or a
precisely controlled helper, and must decide how nondeterministic standard
helpers fit the promised complete-Jinja contract.

## Evidence and verification

The machine-readable inputs and results are:

- [`cases.json`](../fixtures/t4.5.1/cases.json), which distinguishes retained,
  added parity, candidate-only, resource, and unresolved-decision cases;
- [`expected-comparison.json`](../qualification/t4.5.1/expected-comparison.json),
  the reproducible aggregate comparison report;
- [`candidate-environment.json`](../qualification/t4.5.1/candidate-environment.json),
  the controlled Jinja2-only evidence environment; and
- [`evidence-manifest.json`](../qualification/t4.5.1/evidence-manifest.json),
  which authenticates the T4.5.1 tooling and evidence.

The full verifier authenticates both sides, runs all cases, checks exact
comparison and retained T1.2 outcomes, exercises exact-fit/one-over bounds,
and rejects reference/candidate environment changes, accidental Transformers
availability, output and exception mismatches, malformed/truncated evidence,
closed-bundle escapes, and partial publication. The reproducibility mode runs
the positive authenticated comparison without repeating environment-
independent negatives.

The evidence manifest also binds the retained inputs that the new driver reads.
It authenticates the frozen profile, follows its declared evidence-manifest
identity to the probe, expected output, and probe verifier, then follows the
T1.2 qualification evidence to the existing contract and fixture manifests.
Those nested manifests authenticate the capture plan and retained oracle used
by the comparison. A focused negative mutates the retained oracle bytes and
requires rejection at that declared identity boundary.

Locally executed regression included the retained T0.1 probe in every
reference invocation, T3.3 package/environment qualification, T3.5 full
qualification with 17 success and 10 error public-ABI cases, and all four
native CTests. The frozen T1.2 full CLI was also invoked and stopped only at
the obsolete kernel-patch equality described above; no frozen evidence was
modified to manufacture a pass.

## T4.5.2 inputs

T4.5.2 can define the new logical contract without a production Transformers
dependency. It must freeze:

- strict JSON lexical, number, order, depth, node, byte, and aggregate rules;
- single-source and closed named-bundle naming, selection, and loader rules;
- the exact observable Jinja environment, including safe callable/attribute
  exposure and nonstandard globals/filter/extension behavior;
- missing/null/empty handling and stable error observations;
- generation span units and result correlation;
- continuation semantics, including repeated/transformed final content;
- time and nondeterministic-helper authority;
- complete operation, input, output, recursion, range, and inclusion bounds;
  and
- rendered UTF-8 plus host-tokenization responsibility, without tokenizer or
  inference work in the fallback.

Those contracts should identify semantic requirements and minimum facilities,
not require equality with this investigation's kernel or dependency patch
versions. Later qualification should cover broad declared dependency ranges
and representative CPython minors rather than turning each patch release into
a separate compatibility profile.

No required incompatibility is deferred. The three listed choices are public
contract decisions deliberately left for T4.5.2, not demonstrated reasons to
retain Transformers.
