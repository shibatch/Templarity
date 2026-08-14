# ABI v0.2 logical render contract

## 1. Status and boundary

This document is the normative, implementation-independent T4.5.2 logical
contract. It defines `templarity.render-request.v2`,
`templarity.render-result.v2`, and `templarity.logical-error.v2`. It does not
define a C layout, numeric status, worker protocol, process launcher, managed
environment, provisioner, installer, or package compatibility.

The frozen T0.2/T0.3 contracts and the implemented ABI v0.1 remain historical
evidence. This v2 family neither edits them nor inherits their profile,
normalizer, processor, media, registry, or 22-capability structures.

Rendering consumes host-authorized template bytes and data and produces UTF-8.
It never loads a model, tokenizer, processor, media asset, or inference
runtime. The host owns template acquisition, fallback policy,
tokenizer identity, managed-fallback configuration, tokenization, and final
token IDs. Chatbot-controlled values cannot select an interpreter, executable,
module, environment, command, endpoint, filesystem path, or network resource.
Fallback execution performs no runtime license or provenance admission.

## 2. Strict ordered JSON

The context byte view is exactly UTF-8 JSON without a BOM. The request/result
schemas are a logical fixture representation, not a required future ABI wire
encoding. The raw context byte limit is checked before decoding. Malformed
UTF-8, decoded surrogate code points, and U+0000 in
any key, string, template name, template source, or other bounded text fail.
Duplicate object names fail at every depth before a mapping is published.
The top-level context is an object. Its insertion order, and the order of every
nested object and array, is observable and must be preserved.

The value domain is object, array, string, Boolean, null, signed integer, and
finite non-integer. It contains no caller object, callback, class, module,
iterator, plugin, or executable value. A missing object name is Jinja
`Undefined`; it is distinct from null, `""`, `[]`, `{}`, false, and zero.

An integer token is `0` or `-?[1-9][0-9]*` and its mathematical value must fit
signed 64-bit. `-0` is not canonical. A non-integer token is
`-?(0|[1-9][0-9]*)\.[0-9]*[1-9]`: it has a decimal point, a nonzero last
fractional digit, no leading zero, no trailing zero, and no exponent. Integral
values use integer syntax. A non-integer is correctly rounded to IEEE-754
binary64. A conversion that becomes infinity or turns a nonzero decimal into
zero fails. `NaN`, infinity, negative zero, exponent notation, and noncanonical
spellings fail. The number-token byte bound applies before conversion.

Jinja receives signed-64 integer and finite binary64 input values, then uses
the qualified Jinja/Python expression semantics. Intermediate integer results
may exceed signed 64-bit, and floating-point arithmetic may produce infinity
or negative zero. Templarity does not intercept individual operators to impose
a second numeric domain. The normal output, iteration, range, and deadline
bounds still apply. `tojson` fails as `TemplateEvaluation/InvalidOperation`
when its value cannot be represented by the finite JSON policy in Section 4.

Raw limits count source bytes before unescaping. Key, string, template, output,
span, and diagnostic units are UTF-8 bytes after decoding. Depth counts the
context root as one;
nodes count every value but not names. All aggregates use unsigned 64-bit
checked addition before comparison. Exact fit is accepted and one unit over
fails. Every listed maximum is reachable without first violating another
listed maximum on its complete applicable ingress-to-result or failure path.
Consequently the total-array-item maximum accounts for the root and array
nodes required by the node maximum. Derived decoded-context and result-metadata
aggregates have no separate limit: their component bounds already constrain
them, and a second derived ceiling would make otherwise valid component
maxima unreachable. The qualification constructs the declared `M` and
`M + 1` observations on those complete paths and uses multibyte values for
UTF-8-byte units. The complete inventory is
[`bounds.json`](../contracts/t4.5.2/bounds.json).

## 3. Template and closed loader

`template.kind: single` carries one source and has no selected name. An empty
single source is valid. `template.kind: bundle` carries a non-empty ordered
array of `{name, source}` and one non-empty exact `selected` name. Names are
compared as decoded UTF-8 bytes without normalization. They are unique and may
contain strings resembling relative or absolute paths because they are only
in-memory keys. Sources may be empty. The selected member must exist exactly.
Member order is retained for diagnostics only and never breaks a tie or grants
selection authority.

The selected-source identity is SHA-256 over its exact decoded UTF-8 source
bytes, with no normalization, line-ending conversion, trimming, or prefix.
Include, import, `from` import, inheritance, and macro lookup use only exact
names in the same request bundle. A single source has no loader. A missing
name fails; lookup never falls through to a filesystem, package, environment,
URL, or network loader. Static and dynamically selected include, import, and
inheritance frames share one runtime active-frame counter. The root is frame
one, an exact active depth of 32 is accepted, and entry to frame 33 fails.
Re-entry of an already active named template, including through a dynamic
selection, fails as `ResourceLimit/IncludeCycle`.

Every member is parsed in the closed environment before backend selection.
The aggregate AST-node bound covers all members. Input-determinable name,
source, aggregate, AST, literal-cycle, and literal-depth failures occur before
rendering.

## 4. Observable Jinja environment

The environment is an immutable sandbox with ordinary `Undefined`, no
autoescape, `trim_blocks=true`, `lstrip_blocks=true`, and
`keep_trailing_newline=false`. It enables only loop controls and Templarity's
`generation` extension. The complete closed globals, filters, tests, policies,
safe methods, and blocked-access rule are normative in
[`environment.json`](../contracts/t4.5.2/environment.json); dependency defaults
cannot add a public surface.

Lookup uses standard Jinja ordering: dot lookup tries an attribute before an
item, while bracket lookup tries an item before an attribute. Only the listed
immutable public string, array, and mapping methods are
callable; integer, float, Boolean, and null values expose no attributes.
Private names, mutators, and arbitrary attributes or callables fail
as `UnsupportedEnvironment/UnsafeAccess`. Standard Jinja syntax—expressions,
statements, loops, scopes, assignments, macros, filters, tests, include,
import, and inheritance—is supported over this bounded JSON domain and closed
loader. “Complete Jinja” does not mean arbitrary Python values or future
dependency additions.

`raise_exception(value)` always fails as
`TemplateControlled/RaisedByTemplate`. Its input may contribute a bounded
diagnostic but neither a Python exception class nor dependency prose is public.
The `tojson` filter uses JSON string serialization with `ensure_ascii=false`,
`indent=null`, default separators, `sort_keys=false`, no HTML escaping, and
finite values only; explicit supported keyword arguments override those
values. Mapping order is retained.

`range` accepts at most 100,000 items, and the total loop-iteration and
macro/template-recursion bounds still apply. The ordinary Jinja `random`
filter and `lipsum` global are deliberately absent because retained template
evidence does not justify an RNG authority. Their use fails respectively as
`UnsupportedEnvironment/RandomUnavailable` and
`UnsupportedEnvironment/LipsumUnavailable`. No render consults process-global
randomness.

No time helper is exposed. A reference to `strftime_now` fails statically as
`UnsupportedEnvironment/TimeHelperUnavailable`. A host may provide dates,
times, or other values as ordinary bounded context data; Templarity assigns no
calendar semantics or clock authority to those values.

## 5. Chat wrapper

The generic `context` supplies every host-provided template-visible value,
including messages, tools, documents, and special-token values. Consequently
all such values share the one strict ordered JSON domain and its per-value and
aggregate bounds. The wrapper reserves only `add_generation_prompt`.
`messages` absent from context injects `[]`; `tools` and `documents` absent
inject null. A supplied value, including null or an empty array, remains
unchanged. All other context names retain value and order. After default and
option projection, the complete template-visible context is revalidated and
re-accounted against every applicable per-value and aggregate bound; nested
wrapper data cannot bypass those limits.

Absent `add_generation_prompt` injects false, matching the retained wrapper.
Present null, false, and true remain distinct. The option is only data: true
does not itself emit bytes. A template decides how it is used.

Absent, null, or false continuation is disabled. True selects the final
message's `content`; a non-empty string selects that exact final-message name.
Enabled continuation conflicts with true generation prompt and with generation
tracking. The final message and selected field must exist and the selected
field must be referenced by the template. A string, including empty or Unicode
with trailing whitespace, is the final value. For structured array content,
the selected value is the last object containing `text`, even when later
objects do not contain text; no such object fails.

Observable continuation matches the authenticated T4.5.1 behavior. Rendering
locates the last occurrence of the continuation marker associated with the
selected value. If the final value or marker was transformed or omitted, it
fails. Output ends immediately before the last marker, with the retained
whitespace-sensitive behavior. Earlier occurrences and earlier marker residue
remain; repeated final content is not “cleaned up.” This defines output, not a
required private marker implementation.

## 6. Generation spans and success

Each emitted `generation` region produces one ordered half-open `[start,end)`
span in exact rendered UTF-8 bytes. Empty emitted regions may produce equal
endpoints; non-executed regions produce no span. Endpoints are in range, lie on
UTF-8 code-point boundaries, and are non-overlapping in emission order.
Character offsets are reference evidence only. Token offsets are never
returned.

A successful result is immutable and all-or-nothing. It contains the exact
rendered UTF-8, operation ID, single/bundle selection and exact selected name,
selected-source SHA-256 identity, logical backend, ordered byte spans, and a
host-tokenization correlation record. The latter repeats the host-owned exact
tokenizer identity and `add_special_tokens` choice and hashes the rendered
bytes. It contains neither tokenizer assets nor token IDs.

Result correlation requires exact request operation ID, selection state/name,
source identity, tokenizer identity, add-special-token value, rendered hash,
valid spans into those rendered bytes, and a backend permitted by Section 7.
No optional fact is represented by an empty string. On any failure, no
rendered bytes, spans, tokenization facts, or partial success are published.

## 7. Policy, comparison, and deadline

`NativeOnly` executes only an eligible formatter for the exact selected-source
identity and never starts or requires Python. If no formatter is eligible,
fallback is disabled by policy and the operation reports
`FallbackDisabled/DisabledByPolicy`. `NativeIneligible` identifies the missing
required native side of `CompareWithPython`.
`AllowPython` prefers eligible native execution; otherwise it uses an
available qualified fallback. A failed native or fallback render is not
retried through another backend. `CompareWithPython` requires both and runs
each once. Failure of the first side does not skip the second: both complete
logical observations are collected before their success/error relation is
compared.

Comparison covers rendered bytes, selection, selected-source identity,
generation spans, tokenizer identity, add-special-token value, rendered hash,
and, for failures, logical category/detail. Diagnostics, traceback text,
dependency exceptions, worker identity, caches, timing, and backend-private
facts are excluded. Equal failures return that failure. Unequal successes,
errors, or success/error relations fail with the matching comparison detail.
A matched success reports `ComparedNativeAndPython`.

The host timeout's JSON type and 0–600,000 ms range are validated before a
deadline endpoint is constructed; Boolean, null, string, negative, and
over-maximum values are request or resource failures, never deadline
observations. For a valid timeout, one absolute monotonic deadline begins at
public operation entry; zero is already expired. Validation, selection, backend
resolution, queueing, any lazy startup, compilation, rendering, IPC, result
validation, comparison, and publication consume the same interval. Every
phase observes elapsed time against that same entry-derived endpoint; no
phase constructs a new relative interval. Completion at the exact deadline
fails. Cancellation and expiry are
checked at defined observable phase boundaries; when expiry is observed at a
boundary it wins over a simultaneous phase result. Both publish no partial
success. Process termination, recovery, and cleanup deadlines belong to later
implementation contracts.

## 8. Logical failures and precedence

[`errors.json`](../contracts/t4.5.2/errors.json) is the closed category/detail
vocabulary. A failure has operation ID, category, detail, and optionally one
bounded UTF-8 diagnostic. Diagnostics are not compatibility identity and may
be absent or truncated without changing category/detail. Python/Jinja class
names, tracebacks, module names, dependency prose, OS errors, C numbers, and
worker messages are not public logical observations.

Ordinary `Undefined` that stringifies or tests false is not a failure. An
operation on undefined that raises maps to `UndefinedUse/UndefinedOperation`.
Template-controlled, syntax, evaluation, continuation, resource, policy,
deadline, cancellation, and comparison failures remain distinct.

Within one operation the normative stage order is: cancellation; timeout type
and range validation; an already expired valid deadline; raw bound;
UTF-8/BOM/NUL and JSON lexical gates; schema and
semantic validation; template selection and input bounds; template syntax and
static unsupported surface; backend resolution; execution resource/template outcome;
deadline observation; result resource/correlation invariant; comparison.
Input-determinable failures do not start a backend. Checked overflow precedes
the bound comparison it prevents. A deadline observed at a phase boundary
overrides a result completed at that same boundary.

## 9. Qualification and evidence status

The T4.5.2 verifier is an executable contract model, not production code. It
strictly parses every new JSON artifact, meta-validates the Draft 2020-12
schemas, and maps every authenticated case ID to exactly one executed check,
with identical declared, registered, selected, and executed sets. Full mode
executes real contract-model paths for all cases, including input observations
of every machine-readable contract maximum `M` and `M + 1` plus focused
validation, bound, deadline, correlation, and precedence mutation negatives.
It authenticates the entire
T4.5.1 evidence chain and recomputes the aggregate contract identity. Full
mode runs all environment-independent negatives; reproducibility mode repeats
only the explicitly listed positive observations under an independent hash
seed, locale/timezone, and process.

Exact CPython, Jinja2, MarkupSafe, and operating-system observations make the
qualification reproducible; they do not impose patch equality or a Linux
kernel version predicate. A broad production support matrix remains later
qualification work. T4.5.2 changes no production ABI or worker behavior.
