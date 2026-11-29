# Templarity

## Draft status

This document is an evolving design contract. It records the intended boundary
between an independent chat-template renderer project, Vulformer, and other
possible host applications. The selected project name is Templarity. Package
and library artifact names remain release decisions. T0.1 froze the first
compatibility profile, T0.2 froze the logical v1 JSON schema family and responsibility
contract, and T0.3 froze the `templarity_` candidate ABI v1, numeric constants,
errors, lifecycle, limits, and managed-worker contract.
Those T0.2/T0.3 artifacts now describe the retained ABI v0.1 candidate; they
are not the next ABI design. T3 is complete: the public `AllowPython` path is
qualified against the retained 27-case Mistral/Mixtral evidence. T4.1 is
complete: static and shared native
install trees are qualified through relocated independent C11/C++ consumers.
The project owner selected BSL-1.0 for Templarity-created material and adopted
the contribution policy in `CONTRIBUTING.md`. T4.2 native-only package
qualification is complete through the Linux x86_64 static/shared archives, and
T4.3 worker/development package qualification is complete. T4.4 exercised
native package `1.0.0`, the unchanged candidate with numeric C ABI 1,
`SOVERSION 1`, same-major CMake behavior, and the isolated
Git-submodule/`add_subdirectory()` boundary. The locally available release
qualification is complete for that candidate. The project owner subsequently
classified the implementation as unreleased ABI v0.1 rather than a formal
stable ABI v1. There is no ABI v0.1 compatibility obligation. T4.5.1
established that the planned production fallback can use a thin
Templarity-owned Jinja2 environment without Transformers. T4.5.2 froze and
qualified the generic logical contract. T4.5.3 froze the definition-only new
public C ABI v0.2 over that contract with numeric API/ABI identities 2, three
opaque objects, and nine versioned functions. T4.5.4 implemented those nine
functions, the production Jinja2/MarkupSafe-only fallback worker, and the
private Linux pipe/process integration, with 124-case full and 17-case
positive-only reproducibility qualifications. Its project-owner-approved
follow-up retains the frozen T4.5.2/T4.5.3 artifacts byte-for-byte, supersedes
only their conflicting Jinja-validation/backend-resolution precedence, and
passes 132 full cases. T4.5.5 implements application-private environment
provisioning with final 92-case full and 48-case positive-only qualification.
T4.5.6 qualifies Linux x86_64 with glibc 2.17 or newer across GIL-enabled
standard-ABI CPython 3.11 through 3.14,
Jinja2 3.1.0 through 3.1.6, and MarkupSafe 3.0.3. T4.5.7 and Phase T4.5 are
complete. The first exact-commit integration exercise exposed a narrow CMake
install coupling. T4.5.8 corrects it by separating standalone
install/export/package rules from application-private fallback support and
qualifies the corrected boundary with a generic embedding parent. The
later narrow `strftime_now` successor adds the time helper only to qualified
Python fallback while retaining the frozen T4.5.2/T4.5.3 bytes. A cumulative
finite JSON-number successor accepts standard decimal and exponent spellings
under the retained bounds and finite binary64 domain. Vulformer has integrated
ABI v0.2 on Linux. T5 next applies the agreed on-demand CPython policy to
Vulformer installation on Ubuntu 22.04. The approved ABI v0.2 architecture is
normatively summarized for planning in
[`ABI_V0_2_DIRECTION.md`](ABI_V0_2_DIRECTION.md). The T4.4 documentation
follow-up adds the consumer-oriented [`C_API.md`](C_API.md) guide and external Doxygen
[`C_API_REFERENCE.dox`](C_API_REFERENCE.dox) without changing the frozen
header or normative contracts. Qualification in an actually independent clean
Linux x86_64 environment was not available; that missing candidate exercise is
not a release gate for the superseding ABI v0.2 work.
Windows build, package, extraction, PE, and runtime qualification have not been
performed. By project-owner decision, Windows support belongs to a future
Windows integration phase coordinated with Vulformer rather than to T4.2.

The renderer is developed, versioned, tested, packaged, and released as a
project independent of Vulformer. Vulformer may consume a released Templarity
artifact through its versioned API, but the renderer does not include Vulformer
types or depend on Vulformer source.

Development of this renderer may proceed in parallel with Vulformer's Q
track. It does not change the Q-track order or completion conditions.

## 1. Purpose

Hugging Face chat-template behavior depends on a Python Jinja2 environment,
documented chat-template helpers, version-dependent template-selection rules,
and exact whitespace and special-token behavior. Transformers remains the
historical reference oracle, not a production Jinja dependency by default.
Reimplementing an unrestricted
Jinja environment inside an inference engine would create a large independent
compatibility obligation.

The renderer therefore provides one host API with two execution paths:

- a verified native formatter selected by an authenticated template identity;
- an optional Python/Jinja fallback for templates that have no verified native
  implementation.

Python is optional. A host distribution can ship only the native runtime and
verified registry. ABI v0.2 adds an optional Templarity-provisioned,
application-private Python/Jinja fallback when installation finds a qualified
interpreter and the selected fallback policy permits it.

The renderer produces formatted UTF-8 and an explicit host-tokenization
contract. Tokenization and inference remain the host's responsibility.
The model coverage roadmap follows eligible open-source CHAT models within
Vulformer's implemented scope. Phase T6 defines how to add coverage as
Vulformer gains new model and input capabilities.

## 2. Non-goals

The initial project does not:

- expose arbitrary Python objects, callbacks, plugins, imports, or execution as
  part of the bounded Jinja rendering contract;
- embed a Python interpreter in Vulformer or another host;
- require Python in every renderer or Vulformer distribution;
- install Python, create a virtual environment, invoke `pip`, or download
  dependencies during runtime rendering, probing, restart, or recovery;
- accept model-supplied Python code;
- tokenize text, load model weights, execute inference, or manage KV state;
- infer a template from a model architecture name;
- silently select a structurally similar native formatter for an unknown
  template;
- treat rendered-text equality as sufficient when final token IDs differ;
- make worker availability part of inference admission after a request has
  started executing.

## 3. Project artifacts and packaging

The independent project may publish the following separately versioned
artifacts.

### 3.1 Native runtime

The planned ABI v0.2 native runtime contains:

- the versioned C API;
- template identity and request validation;
- the verified native formatter registry;
- parameterized native formatter implementations;
- optional client-side support for an application-private managed Python
  fallback;
- structured fallback discovery, handshake, and status reporting.

The native runtime itself has no Python, Jinja2, or Transformers link-time
dependency. It does not embed a Python interpreter.

T4.1 installs the candidate `0.1.0` native library, public header, and
relocatable CMake package metadata under the standard install directories. The
exported target is `Templarity::templarity`; a versioned consumer is guaranteed
only `0.1.0 EXACT` until stable compatibility policy is decided. Static and
shared install trees are separate. This local install boundary is not a stable
ABI declaration or redistributable release, and it does not install the worker,
Python package, fixtures, evidence, model material, or documentation set.

T4.2 uses those standard install rules with CPack Archive to create separate
native-only static and shared candidate packages. Linux x86_64 TGZ archives
have one top-level directory and exactly eight installed files: the library,
public header, four CMake config/version/export files, BSL-1.0 text, and the
Templarity copyright notice. The T4.1 six-file inventory remains its correct
historical result; the two license files are an intentional T4.2 addition.
The extracted Linux packages are qualified through the independent strict
C11/C++17 consumer. They contain no Python, worker, fixture/evidence, model
material, development test, internal source, formatter, or accepted registry
entry. Windows build, archive, extraction, PE, and runtime execution remain
unqualified and no Windows result is claimed. That support is assigned to the
future Windows integration phase coordinated with Vulformer, not to T4.2. The
portable intent of the CMake/CPack implementation is not qualification evidence
for Windows.

T4.4 exercised the native CMake project/package as `1.0.0`, with the unchanged
T0.3 candidate's numeric ABI 1, same-major CMake metadata, `SOVERSION 1`, Linux
SONAME `libtemplarity.so.1`, and the standard symlink chain. These remain exact
ABI v0.1 historical facts but are not a stable release or compatibility
promise. The 16-symbol regression baseline and reclassification are recorded
in [`ABI_COMPATIBILITY.md`](ABI_COMPATIBILITY.md). Worker and development
candidate versions remain independently `0.1.0`.

ABI v0.2 keeps the native library Python-free and independently usable on a
hosted C++17 implementation with standard-library threading. Optional fallback
process support must not become a native-only platform prerequisite. C++20 may
be adopted only for a concrete implementation need. The complete ABI v0.2
input, installation, Python support, and integration decisions are in
[`ABI_V0_2_DIRECTION.md`](ABI_V0_2_DIRECTION.md).

### 3.2 Verified registry

The registry records accepted template identities, compatibility profiles,
capabilities, formatter parameters, provenance, and conformance evidence. It
may be embedded in the native runtime or distributed as a separately
authenticated immutable artifact.

The retained T1.4 `registry-candidate` package is a development review artifact,
not this verified registry. Its closed candidate-only discriminator records
that no native formatter exists, native conformance has not been performed,
and no runtime or dispatch authority exists. Promotion to an accepted entry
requires every Section 7.3 field and the later T2 native evidence; T1.4 does
not reserve a formatter identifier or final runtime registry format.

To make the Python worker path usable before native formatter work resumes,
the first runtime ProjectDefault registry may be an authenticated entry-free
registry with a stable semantic identity. It is a valid renderer-creation
input, but it contains no accepted entry, formatter identity, parameters,
supported-capability claim, lookup result, or dispatch authority. It does not
promote or reinterpret the T1.4 candidate. Entry-bearing registry semantics
and native dispatch remain T2 work; External and explicitly selected Embedded
registry loading need not be implemented merely to establish this initial
ProjectDefault state.

The initial registry update model is release-based. Remote registry updates
and registry signing are separate decisions and are not required for the first
implementation.

### 3.3 Managed Python fallback

The production fallback is an optional Templarity-owned application-private
environment, not a globally installed worker package or host-selected
executable. It contains Jinja2, MarkupSafe, and the Templarity worker module.
Transformers remains a development/reference oracle unless a demonstrated
semantic gap is explicitly approved for production.

Installation accepts an application-private root and uses `AUTO` (default),
`REQUIRED`, or `OFF`. Templarity selects and provisions exact dependencies from
an already installed compatible interpreter; it does not install or replace a
machine-wide CPython by default. Explicit install or maintenance may create a
venv and invoke `pip`. Runtime does not search `PATH`, invoke a shell or
installer, create an environment, download, upgrade, or repair dependencies.

The child process is lazy and persistent within its renderer/session owner.
Interpreter path, environment layout, executable/module spelling, protocol,
identity, and restart details are private. Environments are never shared among
unrelated applications. Supported CPython minors and platforms are per-release
qualification facts; missing or unqualified Python leaves native use available
and fallback unavailable.

### 3.4 Development tools

Development-only tools generate and validate registry entries, oracle
fixtures, canonical identities, and native/Python differential evidence.
These tools may depend on Python even when the deployed native runtime does
not.

### 3.5 Expected deployment profiles

```text
Native distribution
  Native runtime + verified registry
  Known templates use native formatters
  Unknown templates fail when no worker is available

Python-enabled distribution
  Native runtime + verified registry + application-private managed fallback
  With an entry-free registry, no native formatter is authorized
  Unknown templates may use the worker under AllowPython

Development qualification
  Native runtime + registry + reference worker + fixture tools
  CompareWithPython is used only after a native formatter is eligible

Raw host operation
  No renderer
  The host accepts already formatted text or tokens
```

A Windows or other application installer may choose `AUTO`, `REQUIRED`, or
`OFF` for its application-private prefix. With `AUTO`, absence of compatible
Python produces a successful native-only installation. Vulformer does not
choose Python packages or manage worker internals.

## 4. Compatibility profiles

The renderer targets explicit versioned Hugging Face chat-template profiles,
not an unversioned concept of Jinja compatibility.

A compatibility profile identifies at least:

- Python language/runtime assumptions relevant to the worker;
- Jinja2 parsing, evaluation, undefined-value, whitespace, and error
  semantics;
- Transformers chat-template selection and rendering semantics;
- the available globals, filters, tests, and helper functions;
- JSON serialization behavior;
- missing-variable and invalid-message behavior;
- supported template and content capabilities;
- the tokenization contract returned to the host.

Changing observable behavior requires a new compatibility-profile identifier.
A worker or registry entry that supports one profile is not assumed to support
another.

T0.1 froze the first reference profile as
`hf-transformers-b3a36037-cpython314-jinja316-v1`: CPython 3.14.4, Jinja2
3.1.6, MarkupSafe 3.0.3, packaging 26.2, and Transformers source commit
`b3a36037d3feb22e3f0174b3dd4248fcc0f0f722` with tree
`28cbc41359c860a1e1727958ca5037d2abf3a01b`. The qualification evidence,
bounded helper surface, platform-specific environment lock, and deterministic
input restrictions are recorded in
[`REFERENCE_PROFILE_QUALIFICATION.md`](REFERENCE_PROFILE_QUALIFICATION.md).

Environment-dependent helpers require an explicit contract. For example, a
template that obtains the current time must either receive a bounded explicit
time value in the request or be rejected by a profile that cannot make the
behavior deterministic.

## 5. Architectural boundary

```text
Host application
  authenticated template bundle, input-normalizer identity,
  structured messages, tools, special-token values
          |
          v
Independent Renderer API
  request validation, template resolution, identity, capability checks
          |
          +-- verified native formatter
          |
          +-- optional compatible Python worker
          |
          v
Rendered UTF-8 + tokenization contract + renderer identity
          |
          v
Host tokenizer
          |
          v
Host inference runtime
```

The host authenticates model and tokenizer files and supplies their exact
template sources and special-token values. The renderer does not open a model
path or trust model-file paths supplied inside a render request.

The renderer owns Hugging Face-compatible selection among supplied template
candidates, such as an explicitly named template, `default`, or `tool_use`.
The host must not duplicate these selection rules.

The host owns tokenization because tokenizer implementations, vocabulary
storage, added-token tables, and model package formats are outside the
renderer. Integration conformance must nevertheless compare final token IDs,
not only rendered bytes.

## 6. Template bundles and request semantics

Sections 6.1--6.4 record the frozen T0.2/ABI v0.1 request family. ABI v0.2
replaces its model-specific fixed fields with bounded UTF-8 template source or
a closed ordered named bundle plus one strict ordered JSON context. Includes,
imports, inheritance, and macros resolve only within the supplied bundle; no
filesystem or package loader is implied. Missing/null, duplicate-key, number,
depth, node, byte, and aggregate behavior must be frozen in a new contract as
specified by [`ABI_V0_2_DIRECTION.md`](ABI_V0_2_DIRECTION.md).

### 6.1 Template bundle

A `templarity.render-request.v1` request supplies either:

- one exact template source; or
- a bounded map of named exact template sources.

The host obtains these sources from authenticated model metadata or an
authenticated template file. The logical representation freezes an owner,
single or named bundle, and `profile_default`, exact-name, or explicit inline
source selection. JSON decoding produces exact UTF-8; line endings, Unicode,
and whitespace are not normalized. Candidate names are unique and order does
not authorize or break a selection tie.

The renderer applies the outer call's compatibility profile selection rules,
then computes `raw_hash` from the exact selected source. An explicit missing
name, missing required default, ambiguous selection, duplicate name, empty
bundle, embedded NUL, or unsupported bundle/selection combination fails. The
normative representation is in
[`REQUEST_RESULT_CONTRACT.md`](REQUEST_RESULT_CONTRACT.md).

### 6.2 Render inputs

The v1 request model is
`https://schemas.templarity.dev/templarity.render-request.v1.schema.json`. It
uses the discriminated structured-content contract in
[`REQUEST_RESULT_CONTRACT.md`](REQUEST_RESULT_CONTRACT.md) and can represent:

- ordered messages and roles;
- content as either a UTF-8 string or an ordered list of typed text and media
  blocks;
- typed reasoning fields, tool definitions, tool calls, and tool results;
- documents and future typed blocks without changing the outer envelope;
- special-token names and values;
- `add_generation_prompt`, `continue_final_message`, thinking controls,
  reasoning effort, an explicit date, and other profile-defined options;
- an authenticated `render_input_normalizer_identity` for any processor-side
  normalization included in render-only equivalence;
- a required nullable authenticated `processor_identity`, non-null exactly
  when media is present;
- a response-contract identity retained for host response parsing.

Compatibility profile and fallback policy are typed outer-call fields and are
not duplicated inside request JSON. Unknown fields are rejected at every v1
schema object. Arbitrary template-visible objects use explicit ordered member
pairs with unique names; ordinary envelope object order is not exposed to
templates. Their numeric values are limited to signed 64-bit integers. v1
rejects fractional, exponent, negative-zero, NaN, and infinite values rather
than promising unsafe cross-runtime serialization parity.

The schema's ability to carry a field is distinct from formatter support.
Structured content, reasoning, tools, documents, media kinds, and every option
are separately declared capabilities. Supplying a value does not authorize a
native formatter unless the matched registry entry verifies both that
capability and the selected input normalizer/processor combination. Unknown
typed blocks fail schema validation rather than being silently reduced to
strings.

Media input carries only declarative data such as opaque `media_id`,
`media_kind`, source shape, and authenticated ordered metadata. Placeholder occurrence, emitted
literal, and UTF-8 output span are renderer-produced result data and are never
accepted as caller assertions.

### 6.3 System messages

System-message content is request data and is not compiled into a formatter.
The matched template and registry parameters determine whether system content
is emitted in a separate block, merged with another turn, defaulted, or
rejected.

### 6.4 Bounds

T0.2 freezes independent format-level hard maxima and measurement rules for
every variable-size and recursive logical surface in Section 12 of
[`REQUEST_RESULT_CONTRACT.md`](REQUEST_RESULT_CONTRACT.md). Renderer-instance
limits are equal or lower. T0.3 freezes portable defaults and the complete ABI
mapping in
[`ERROR_ABI_WORKER_CONTRACT.md`](ERROR_ABI_WORKER_CONTRACT.md). Raw JSON/slices
are measured before unescaping and logical strings after decoding in UTF-8
bytes. Aggregates use checked addition, exact fit succeeds, and one-over fails
without partial output.

## 7. Template identity and native dispatch

### 7.1 Raw identity

`raw_hash` identifies the exact UTF-8 template source after model-container
decoding and before template normalization. It is computed by the renderer
with a collision-resistant cryptographic hash.

The initial runtime authorizes native execution only through a verified raw
identity. It never accepts a caller-supplied hash as proof of the supplied
source.

### 7.2 Canonical identity

`canonical_hash` groups templates proven equivalent under a versioned
canonicalization procedure. Canonicalization must preserve observable output,
validation, and control flow, including literal whitespace, role rules,
special tokens, default handling, generation prompts, tool branches,
reasoning branches, and multimodal branches.

The initial implementation may compute canonical identities only in
development and registry-publication tools. In that form, multiple verified
raw hashes can point to one canonical entry and native formatter.

If runtime canonical matching is added later, the renderer must parse and
compute the canonical identity itself. A caller-provided canonical hash never
authorizes native execution.

### 7.3 Registry lookup

This section defines accepted native runtime entries. The T1.4 development
registry-candidate schema is deliberately separate and cannot represent an
accepted, loadable, or dispatch-authorized entry. Its exercised capability
tuples, parser-bound surface observations, and special-token references are
review evidence only; they are not supported capabilities, formatter
requirements, immutable parameters, or conformance results.

An initial native lookup key includes at least:

```text
compatibility_profile
raw_hash
render_input_normalizer_identity
processor_identity_or_null
derived_required_capabilities
registry_semantic_version
```

Each accepted entry records at least:

- raw and canonical template identities;
- canonicalizer version;
- compatibility profile;
- accepted render-input normalizer identity and its normalization semantics;
- accepted processor identities, including whether null is required;
- formatter implementation identifier;
- immutable formatter parameters;
- required special-token variables;
- supported and exercised capabilities;
- reference repository and immutable revision;
- oracle fixture identity and provenance;
- exact error and rendered-byte conformance evidence.

Matching shape, model family, token names, or visible delimiters is not enough
to authorize a native formatter.

`derived_required_capabilities` comes from logical request presence and values,
including explicit null content and model identity presence, not caller input.
The request JSON carries no capability bits or names.

The host obtains the normalizer identity from authenticated processor/model
metadata and supplies it with the request. The renderer validates it against
the compatibility profile and registry entry and applies only the registered
normalization semantics. Media also requires an authenticated processor
identity, and the renderer verifies the exact profile/normalizer/processor/
capability tuple against the registry or fallback contract. A caller-selected
name, processor family, or matching raw template cannot manufacture
authorization. Python fallback likewise
requires the selected profile to recognize the identity and reproduce its
pre-Jinja normalization.

### 7.4 Template license eligibility

Native implementation and distribution are independently gated by provenance
and license eligibility. A template or formatter variant may enter the
verified registry only when the exact source file at an immutable official
revision is confirmed to be redistributable under a project-approved
permissive open-source license. The initial allowlist contains Apache-2.0 only.
Adding another license requires an explicit project-policy change. Eligibility
may be established by either an authenticated in-tree license file or exact
`README.md` bytes from the same immutable official publisher repository whose
parsed model-card metadata declares `license: apache-2.0`. The latter is a
repository-level declaration, not a mutable model-page label: the retained
record must bind publisher authority, repository URL, revision, tree, README
bytes and digest, and explicit human review of exact-source coverage,
conflicting terms, and per-file notices. An unauthenticated, mutable, mirrored,
copied, or unreviewed label is never sufficient.

The model-card route is unavailable when the complete tree contains any of the
root candidates `LICENSE`, `LICENSE.txt`, `LICENSE.md`, `COPYING`,
`COPYING.txt`, or `COPYING.md`. Such a file must be authenticated through the
in-tree route, or the candidate must be rejected when evidence conflicts.

The [linked Apache-2.0 v3 route](LINKED_APACHE_ADMISSION.md) also accepts
`license_link` on an immutable official model card when the declared URL
and its exact offline text evidence match a reviewed Apache-2.0 policy
entry. A link alone does not establish coverage. Unreviewed links,
changed evidence, conflicting metadata, and incomplete human review fail
closed. Historical T1.1 v2 still uses its original model-card rule.

Before model-specific implementation or fixture capture, the retained
eligibility record must identify:

- the official repository, immutable revision, and exact source path;
- the exact source byte count and SHA-256 identity;
- the license evidence that covers that file and revision;
- the human-reviewed repository authority, exact-file coverage, conflict, and
  per-file-terms decisions when model-card metadata supplies the declaration;
- required attribution, copyright, and `NOTICE` handling, including a recorded
  absence when the upstream revision contains no applicable notice; and
- the oracle and reference-environment provenance used for conformance.

Only an eligible source may contribute model-specific native code, registry
entries, raw identities, copied or reconstructed fixed strings, or oracle
fixtures distributed by Templarity. Gated, custom-license, non-allowlisted, or
license-ambiguous sources remain ineligible even if a contributor can access
them. A generic caller-supplied template may still execute mechanically through
the optional Python fallback when the frozen profile and request contract
permit it, but that path is unqualified, unsupported, and must not be presented
as official model support.

Llama 3.x and Gemma 3 are explicitly excluded from Templarity's official
support scope. The project does not access their gated template artifacts,
implement dedicated formatters, publish their registry identities or fixtures,
or make conformance claims for them. Reconsidering either family requires an
explicit policy change before evidence acquisition or implementation begins.

Templarity-created source, headers, build definitions, documentation, tests,
and qualification tooling use the Boost Software License 1.0 (`BSL-1.0`).
That root project license does not relicense admitted third-party material.
Existing Apache-2.0 source, evidence, template artifacts, attribution, and
admission records remain governed by this section and their retained license.

For new T6 qualification fixtures, an owner-approved Apache-2.0 adaptation
may be retained instead of the original source. A rewrite does not replace
exact-source admission or the need to retain applicable notices. Mark the
adaptation as modified, record its identity separately, and use the exact
original as an authenticated external comparison input. Qualification
does not grant the adaptation the original's identity or runtime authority.

For Phase T6, inclusion in the open-source model coverage roadmap requires
an official, public, ungated model release with documented permissive
redistribution terms for the exact revision and model artifacts in scope.
Review those terms and the exact template's coverage separately. A license
for implementation code or publicly visible weights alone does not
establish model and template eligibility. The Apache-2.0 template allowlist
and exact-file review above apply to every candidate. Vulformer model
admission supplies evidence of the host's technical scope.

## 8. Fallback policies

The initial public policies are:

- `NativeOnly`: use a verified native formatter or fail closed;
- `AllowPython`: prefer a verified native formatter and otherwise use a
  compatible available Python worker;
- `CompareWithPython`: development-only execution of both paths with exact
  result and error comparison.

`AllowPython` does not mean that Python is mandatory. A native match succeeds
without probing or starting the worker unless configuration explicitly
requests eager worker readiness.

Production never silently selects a different template or profile because a
worker is unavailable.

The current entry-free ProjectDefault registry has no native formatter, so
`CompareWithPython` fails as `UnsupportedTemplate/UnsupportedTemplate` before
worker discovery or startup. It is not a Python-only mode. Complete result and
error comparison becomes reachable with, and is implemented alongside, the
first native formatter.

## 9. Historical ABI v0.1 Python fallback availability

This section records the retained T0.3/T3 availability model. ABI v0.2 keeps
availability and lifecycle library-owned but does not preserve this public
requirements tuple, discovery modes, state surface, or worker identity.

The renderer, not Vulformer or another host, owns the complete determination
of whether a suitable fallback environment is available. Availability is
always queried for one complete fallback-requirements tuple:

```text
compatibility_profile
render_input_normalizer_identity
processor_identity_or_null
required_capability_bits
```

No availability observation for one tuple implies availability for another.

### 9.1 Availability definition

A Python executable in `PATH` is not sufficient evidence. A fallback is ready
only when the renderer has established all of the following:

- the exact configured or deterministic package-relative renderer worker can
  be started as a managed local process;
- the IPC protocol is compatible;
- the worker declares the requested compatibility profile;
- the worker declares the requested render-input normalizer identity for that
  profile;
- the worker accepts the exact authenticated processor identity or required
  null state;
- the worker supports every required capability bit for that exact profile,
  normalizer, and processor combination;
- the worker's reference-environment identity is accepted by that profile;
- configured request and resource limits are accepted;
- the bounded handshake and worker self-test succeed;
- a usable persistent session is established.

Availability is requirements-specific and may change during the renderer
lifetime.

### 9.2 Availability states

The frozen ABI v1 state model is:

```text
Unknown
Disabled
NotConfigured
NotInstalled
StartFailed
HandshakeFailed
IncompatibleProtocol
UnsupportedProfile
UnsupportedNormalizer
UnsupportedProcessor
UnsupportedCapabilities
Ready
WorkerLost
```

Only `Ready` authorizes Python fallback for the exact queried requirements
tuple. `UnsupportedProfile`, `UnsupportedNormalizer`,
`UnsupportedProcessor`, and `UnsupportedCapabilities` identify which
requirement could not be satisfied; they do not authorize retry with a silently
weakened processor, normalizer, or capability set. A valid requirements query
returns a snapshot for non-ready operational states; those states are not
themselves API-call failures. T0.3 freezes their public numeric values.

### 9.3 Discovery

Configuration selects exactly one mode without fallthrough: Disabled;
PackageRelative (`templarity-worker.exe` beside the DLL on Windows or
`templarity-worker` beside the shared object/static consumer on POSIX); or one
exact absolute ExplicitExecutable path. ABI v1 has no endpoint mode, PATH/CWD
search, arbitrary environment discovery, or Python-module discovery.

Model metadata cannot select an executable, endpoint, Python environment, or
worker arguments. The renderer invokes the resolved executable directly,
without a shell, with only `--templarity-worker-pipe-v1` after `argv[0]`; it
does not execute arbitrary model-provided commands.

Discovery and operational readiness are separate. A discovered executable is
not `Ready` for a requirements tuple until handshake and self-test establish
support for that exact tuple.

### 9.4 Startup and restart

The renderer may start the persistent worker eagerly through an explicit probe
or lazily when `AllowPython` first requires it.

If the worker is lost during a render, the initial policy fails that request
with `WorkerFailure/WorkerLost` and publishes no result. The renderer may
restore readiness under a new session identity for a subsequent explicit
request or probe. The failed render is never transparently retried.

The renderer exposes current fallback state, the exact queried requirements,
and stable structured diagnostics without exposing arbitrary worker stdout,
environment variables, or host state.

## 10. Historical ABI v0.1 Python worker boundary

This section records the qualified ABI v0.1 protocol. The ABI v0.2 worker is
still an application-private child process, but its executable, protocol,
environment layout, identity, handshake, and restart mechanics are private
implementation details governed by [`ABI_V0_2_DIRECTION.md`](ABI_V0_2_DIRECTION.md).

The worker uses the bounded, versioned, strictly sequential protocol frozen in
[`ERROR_ABI_WORKER_CONTRACT.md`](ERROR_ABI_WORKER_CONTRACT.md): one
renderer-managed local child process over inherited anonymous stdin/stdout
pipes. ABI v1 has no socket, endpoint, network discovery, or external-worker
transport.

The handshake binds exactly:

- protocol identity and version;
- the worker's exact echo of the renderer session nonce;
- worker implementation and session identities;
- supported combinations of compatibility profile, render-input normalizer
  identity, processor identity or null, and capability bits;
- exact reference-environment identity;
- accepted request, result, and operational limits;
- qualification evidence identity; and
- the bounded self-test result.

Support is advertised only as complete combinations, never as independent
field lists whose intersections are inferred.
Renderer hello sends the normalized values of all 47 logical and seven
operational limits plus their canonical effective-limits digest. Worker hello
must validate the values and cross-field frame formula and echo that exact
digest; hashing the static limit-definition artifact is not acceptance of a
host-lowered configuration.

`protocol_failure` is phase-specific and always terminates and reaps the
worker. Before self-test completes, explicit probe publishes a
`HandshakeFailed` or `IncompatibleProtocol` observation and returns it in an
`Ok` snapshot, while lazy render returns the corresponding
`FallbackUnavailable` detail. In a Ready session, active render uses the exact
reason mapping frozen in the normative T0.3 contract, queued calls fail as
`WorkerLost`, and idle receipt only invalidates Ready observations. While close
awaits shutdown ack, the reason mapping becomes the close result and the
renderer reaches Closed without restart.

The worker must:

- use the pinned sandboxed template environment for the selected profile;
- treat templates, messages, tools, and metadata as untrusted input;
- have bounded request, output, memory, and concurrency behavior;
- perform no model-directed file, process, environment, or network access;
- return structured errors;
- remain reusable across requests;
- support deterministic restart after process loss;
- avoid exposing tracebacks or host paths through the stable public error
  contract.

The completed T3.5 worker advertises only the nine complete requirements tuples
derived from the retained T1.2 Mistral/Mixtral matrix. Its process-boundary
decoder preserves the matrix's absent, null, empty, and value states and maps
only exceptions raised by the actual pinned reference-render call. The 27
unique cases are qualified through the public ABI as 17 successes and ten
stable errors; all three admitted records and their exercised equivalence are
authenticated without executing the shared case set three times.

The exact operating-system sandbox and process-resource policy is a packaging
decision, but semantic input validation is required on every platform.

## 11. Render result and tokenization contract

The exact v1 schema below is retained ABI v0.1 evidence. T4.5.3 defines the new
versioned ABI v0.2 result/correlation boundary in
[`ABI_V0_2_C_CONTRACT.md`](ABI_V0_2_C_CONTRACT.md) while preserving the responsibility
boundary: Templarity publishes rendered UTF-8 and correlation facts, and the
host tokenizes that exact text with its exact tokenizer and
`add_special_tokens=false`.

A successful logical result conforms to
`templarity.render-result.v1` and contains:

- rendered UTF-8 bytes;
- backend used: native or Python;
- selected template name, if applicable;
- raw template hash;
- canonical template hash and canonicalizer version, when known;
- compatibility-profile identifier;
- render-input normalizer identity actually applied;
- processor identity echoed by every media annotation;
- registry semantic identity;
- native formatter and registry-entry identifiers, when applicable;
- renderer-derived required and exercised capabilities;
- tokenization contract.

All logical fields are present where required by the schema. Explicit null
means not applicable or not known only where the schema permits it; empty
string never ambiguously means unknown. Native results require registry and
formatter identities, while Python results carry explicit null for those
native-only fields. Canonical hash and canonicalizer version are both present
or both null.

When rendering emits media placeholders, the tokenization contract also
contains the ordered annotations defined in Section 19.7. Occurrence order,
emitted literals, and UTF-8 spans are derived from the completed output by the
renderer. They are not copied from request data. A successful result therefore
binds the exact normalized input semantics, rendered bytes, and annotations
used by the host processor.

The nested `templarity.tokenization-contract.v1` contains:

- whether the host tokenizer must add its ordinary special tokens;
- required special-token names and exact values;
- template-owned BOS/EOS behavior;
- generation-prompt behavior relevant to tokenization;
- any profile-specific tokenizer mode;
- the authenticated tokenizer identity supplied by the host, when the profile
  binds one.

Every media annotation identifies the original pre-normalization message and
block indices, opaque media ID/kind, exact emitted literal, half-open UTF-8 byte
span, atomic-token requirement, constant host expansion owner, authenticated
processor/tokenizer identities, required metadata, and fixed or dynamic count
validation. Annotation order equals rendered occurrence order; spans are
in-range, non-overlapping, and select exactly the recorded bytes.

Successful-result validation correlates the outer compatibility profile,
actual template selection and source hash, request normalizer/tokenizer/
processor/response identities, and exact renderer-derived capability set.
Absent or null response-contract input maps to result null; a non-null identity
is echoed exactly. Exercised capabilities must be a known-name superset of the
exact derived set.

The renderer does not return token IDs in the initial API. The integration
test passes the rendered bytes and tokenization contract to the host tokenizer
and compares final IDs with the pinned reference environment.

## 12. Error model

The exact categories and numeric maps below belong to the retained ABI v0.1
contract. T4.5.3 defines the complete replacement ABI v0.2 logical and
invocation error mapping in
[`ABI_V0_2_C_CONTRACT.md`](ABI_V0_2_C_CONTRACT.md), without inheriting v0.1
numeric values merely for compatibility.

Expected failures are structured and stable. T0.3 freezes their exact numeric
status/detail mapping in
[`ERROR_ABI_WORKER_CONTRACT.md`](ERROR_ABI_WORKER_CONTRACT.md),
`contracts/t0.3/status-details.json`, and the public header. The status
categories are:

```text
InvalidArgument
InvalidUtf8
InvalidRequest
ResourceLimit
UnsupportedProfile
UnsupportedTemplate
UnsupportedNormalizer
UnsupportedProcessor
UnsupportedCapability
MissingTemplate
AmbiguousTemplate
MissingVariable
NativeFormatterFailure
FallbackDisabled
FallbackUnavailable
TemplateFailure
WorkerFailure
IncompatibleRegistry
QueueSaturated
RendererClosed
ConformanceMismatch
OutOfMemory
InternalFailure
```

Diagnostics are bounded UTF-8 strings. Stable behavior depends on the error
category and detail code, not exact free-form diagnostic wording unless a
fixture explicitly freezes it.

Native and Python paths must agree on profile-defined template errors. A
native invariant failure is not converted into an expected template error.

## 13. Historical public C ABI v0.1 candidate

The complete compile-checkable declaration is
[`include/templarity/templarity.h`](../include/templarity/templarity.h), and
[`ERROR_ABI_WORKER_CONTRACT.md`](ERROR_ABI_WORKER_CONTRACT.md) is normative for
validation, ownership, lifetime, close/drain, error, and static/shared
semantics. The excerpts below summarize the candidate ABI frozen by T0.3 and
are not a second independent definition. T4.4 qualified that unchanged
candidate with numeric API/ABI 1 and native package version `1.0.0`. The
project subsequently classified it as unreleased ABI v0.1 with no compatibility
obligation to ABI v0.2. The historical exact 16-symbol baseline and current
status are recorded separately in
[`ABI_COMPATIBILITY.md`](ABI_COMPATIBILITY.md).
The consumer-oriented calling, ownership, lifetime, threading, and error guide
is [`C_API.md`](C_API.md), and complete documentation is associated with the
frozen declarations through [`C_API_REFERENCE.dox`](C_API_REFERENCE.dox).

### 13.1 Common types

```c
#include <stddef.h>
#include <stdint.h>

#define TEMPLARITY_API_VERSION 1u

typedef struct templarity_renderer templarity_renderer;
typedef struct templarity_render_result templarity_render_result;
typedef struct templarity_fallback_snapshot templarity_fallback_snapshot;
typedef struct templarity_error templarity_error;

typedef struct templarity_string_view {
    const char *data;
    size_t size;
} templarity_string_view;

typedef int32_t templarity_status_code;
enum {
    TEMPLARITY_STATUS_OK = 0,
    TEMPLARITY_STATUS_INVALID_ARGUMENT = 1,
    TEMPLARITY_STATUS_INVALID_UTF8 = 2,
    TEMPLARITY_STATUS_INVALID_REQUEST = 3,
    TEMPLARITY_STATUS_RESOURCE_LIMIT = 4,
    TEMPLARITY_STATUS_UNSUPPORTED_PROFILE = 5,
    TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE = 6,
    TEMPLARITY_STATUS_UNSUPPORTED_NORMALIZER = 7,
    TEMPLARITY_STATUS_UNSUPPORTED_PROCESSOR = 8,
    TEMPLARITY_STATUS_UNSUPPORTED_CAPABILITY = 9,
    TEMPLARITY_STATUS_MISSING_TEMPLATE = 10,
    TEMPLARITY_STATUS_AMBIGUOUS_TEMPLATE = 11,
    TEMPLARITY_STATUS_MISSING_VARIABLE = 12,
    TEMPLARITY_STATUS_NATIVE_FORMATTER_FAILURE = 13,
    TEMPLARITY_STATUS_FALLBACK_DISABLED = 14,
    TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE = 15,
    TEMPLARITY_STATUS_TEMPLATE_FAILURE = 16,
    TEMPLARITY_STATUS_WORKER_FAILURE = 17,
    TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY = 18,
    TEMPLARITY_STATUS_QUEUE_SATURATED = 19,
    TEMPLARITY_STATUS_RENDERER_CLOSED = 20,
    TEMPLARITY_STATUS_CONFORMANCE_MISMATCH = 21,
    TEMPLARITY_STATUS_OUT_OF_MEMORY = 22,
    TEMPLARITY_STATUS_INTERNAL_FAILURE = 23
};

typedef int32_t templarity_fallback_policy;
enum {
    TEMPLARITY_FALLBACK_NATIVE_ONLY = 1,
    TEMPLARITY_FALLBACK_ALLOW_PYTHON = 2,
    TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON = 3
};

typedef int32_t templarity_backend;
enum {
    TEMPLARITY_BACKEND_NONE = 0,
    TEMPLARITY_BACKEND_NATIVE = 1,
    TEMPLARITY_BACKEND_PYTHON = 2
};

typedef int32_t templarity_fallback_state;
enum {
    TEMPLARITY_FALLBACK_STATE_UNKNOWN = 0,
    TEMPLARITY_FALLBACK_STATE_DISABLED = 1,
    TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED = 2,
    TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED = 3,
    TEMPLARITY_FALLBACK_STATE_START_FAILED = 4,
    TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED = 5,
    TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL = 6,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROFILE = 7,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_NORMALIZER = 8,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROCESSOR = 9,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_CAPABILITIES = 10,
    TEMPLARITY_FALLBACK_STATE_READY = 11,
    TEMPLARITY_FALLBACK_STATE_WORKER_LOST = 12
};

typedef struct templarity_fallback_requirements templarity_fallback_requirements;
```

The state names and their requirements-specific meanings are part of this
logical contract; T0.3 freezes their public numeric values. Processor mismatch
must not be classified as unsupported normalizer or capabilities.

`templarity_fallback_requirements` is opaque and immutable. Only
`templarity_renderer_create_requirements` creates it from a complete validated
render request and renderer-derived capability mask. The host never constructs
or supplies capability bits. Rendering independently re-derives and gates the
same tuple, so readiness cannot authorize or mutate a request.

### 13.2 Renderer configuration

```c
typedef int32_t templarity_worker_discovery;
enum {
    TEMPLARITY_WORKER_DISABLED = 0,
    TEMPLARITY_WORKER_PACKAGE_RELATIVE = 1,
    TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE = 2
};

typedef struct templarity_renderer_config {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;

    templarity_worker_discovery worker_discovery;

    templarity_registry_source registry_source;
    uint32_t reserved_zero_2;
    templarity_string_view external_registry_path;
    templarity_string_view external_registry_sha256;
    templarity_string_view worker_executable;
    templarity_limits_v1 limits;
} templarity_renderer_config;
```

The public header defines `templarity_registry_source` and all 47 logical plus
seven operational fields of `templarity_limits_v1`. External registry mode
requires both an exact absolute path and the expected SHA-256 digest of the
artifact's exact bytes. There is no endpoint field or mode in ABI v1.

Renderer creation deep-copies all configuration values and performs complete
registry authentication before publication. Worker startup remains lazy unless
an explicit probe is requested. Zero limit fields select the frozen portable
defaults; nonzero values may only lower hard maxima.
Renderer configuration has no fallback-policy default: every outer render call
must explicitly select one of the three frozen policies.

### 13.3 Versioned render request

Nested messages, tools, multimodal values, and future profile-defined inputs
would make a fixed C union difficult to extend safely. Candidate ABI v1
therefore carries a versioned, bounded UTF-8 JSON request envelope while
keeping lifecycle and ownership in typed C functions.

```c
typedef struct templarity_render_request {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;

    templarity_string_view request_json;
    templarity_string_view compatibility_profile;
    templarity_fallback_policy fallback_policy;
    uint32_t reserved_zero_2;
} templarity_render_request;
```

An illustrative request is:

```json
{
  "schema": "templarity.render-request.v1",
  "template": {
    "owner": "tokenizer",
    "bundle": {
      "kind": "named",
      "candidates": [
        {
          "name": "default",
          "source": "{% for message in messages %}...{% endfor %}"
        },
        {
          "name": "tool_use",
          "source": "{% for message in messages %}...{% endfor %}"
        }
      ]
    },
    "selection": {
      "mode": "profile_default"
    }
  },
  "render_input_normalizer_identity": "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f",
  "processor_identity": null,
  "messages": [
    {
      "role": "system",
      "content": [{"type": "text", "text": "You are a helpful assistant."}]
    },
    {
      "role": "user",
      "content": [{"type": "text", "text": "Hello"}]
    }
  ],
  "special_tokens": [
    {"name": "bos_token", "value": "<s>"},
    {"name": "eos_token", "value": "</s>"}
  ],
  "tokenizer_identity": "urn:templarity:tokenizer:sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "options": {
    "add_generation_prompt": true
  }
}
```

The frozen logical schema is separate from the outer typed
`compatibility_profile` and `fallback_policy`. Strict decoding rejects
duplicate keys and invalid Unicode before schema validation. Envelope object
member order is not template-visible; explicit ordered objects preserve every
observable nested mapping order. T0.3 maps this logical contract to ABI
validation and lifetime details without changing the JSON shape.

### 13.4 Result information

```c
typedef struct templarity_render_result_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;

    templarity_backend backend;
    uint32_t reserved_zero_2;
    uint64_t required_capability_bits;
    uint64_t exercised_capability_bits;

    templarity_string_view rendered_utf8;
    templarity_optional_string selected_template_name;
    templarity_string_view raw_hash;
    templarity_optional_string canonical_hash;
    templarity_optional_string canonicalizer_version;
    templarity_string_view compatibility_profile;
    templarity_string_view render_input_normalizer_identity;
    templarity_optional_string registry_semantic_identity;
    templarity_optional_string registry_entry_identity;
    templarity_optional_string native_formatter_identity;
    templarity_optional_string response_contract_identity;
    templarity_string_view tokenization_contract_json;
} templarity_render_result_info;
```

All views are borrowed from the immutable result and remain valid until the
result is released. `templarity_optional_string` distinguishes absent, null,
present empty, and present non-empty values generally. Each optional-string
field in this result maps a required nullable T0.2 member and therefore permits
only null or a non-empty value. Capability bit values are frozen in
`contracts/t0.3/capability-bits.json`.

### 13.5 Fallback information

```c
typedef struct templarity_fallback_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;

    templarity_fallback_state state;
    uint32_t reserved_zero_2;
    uint64_t observation_generation;
    templarity_information_string worker_session_identity;
    templarity_information_string worker_protocol_identity;
    templarity_information_string worker_implementation_identity;
    templarity_information_string reference_environment_identity;
    templarity_string_view diagnostic;
} templarity_fallback_info;
```

The snapshot deep-copies and retains the exact requirements used for its
query. It is operational state, not a permanent promise. A worker may be lost
after a `Ready` observation, so every fallback render still handles worker
loss explicitly. `Ready` applies only to `requirements` in that snapshot. All
views in `templarity_fallback_info` are borrowed from an immutable owned
fallback snapshot and remain valid until that snapshot is released. The
snapshot requirements getter returns a borrowed immutable requirements handle.

### 13.6 Error information

```c
typedef struct templarity_error_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;

    templarity_status_code status;
    templarity_detail_code detail;
    templarity_fallback_state fallback_state;
    uint32_t has_fallback_requirements;
    const templarity_fallback_requirements *fallback_requirements;
    templarity_information_string registry_semantic_identity;
    templarity_string_view diagnostic;
} templarity_error_info;
```

Errors are immutable owned objects rather than process-global or thread-local
last-error buffers. This permits concurrent rendering without cross-request
diagnostic aliasing.

### 13.7 Lifecycle functions

```c
templarity_status_code templarity_renderer_create(
    const templarity_renderer_config *config,
    templarity_renderer **out_renderer,
    templarity_error **out_error);

templarity_status_code templarity_renderer_close(
    templarity_renderer *renderer,
    templarity_error **out_error);

templarity_status_code templarity_renderer_release(templarity_renderer *renderer);

templarity_status_code templarity_renderer_create_requirements(
    const templarity_renderer *renderer,
    const templarity_render_request *request,
    templarity_fallback_requirements **out_requirements,
    templarity_error **out_error);

templarity_status_code templarity_fallback_requirements_get_info(
    const templarity_fallback_requirements *requirements,
    templarity_requirements_info *out_info);

void templarity_fallback_requirements_release(
    templarity_fallback_requirements *requirements);

templarity_status_code templarity_renderer_probe_fallback(
    templarity_renderer *renderer,
    const templarity_fallback_requirements *requirements,
    templarity_fallback_snapshot **out_snapshot,
    templarity_error **out_error);

templarity_status_code templarity_renderer_get_fallback_info(
    const templarity_renderer *renderer,
    const templarity_fallback_requirements *requirements,
    templarity_fallback_snapshot **out_snapshot,
    templarity_error **out_error);

templarity_status_code templarity_fallback_snapshot_get_info(
    const templarity_fallback_snapshot *snapshot,
    templarity_fallback_info *out_info);

templarity_status_code templarity_fallback_snapshot_get_requirements(
    const templarity_fallback_snapshot *snapshot,
    const templarity_fallback_requirements **out_requirements);

void templarity_fallback_snapshot_release(templarity_fallback_snapshot *snapshot);

templarity_status_code templarity_renderer_render(
    templarity_renderer *renderer,
    const templarity_render_request *request,
    templarity_render_result **out_result,
    templarity_error **out_error);

templarity_status_code templarity_render_result_get_info(
    const templarity_render_result *result,
    templarity_render_result_info *out_info);

void templarity_render_result_release(templarity_render_result *result);

templarity_status_code templarity_error_get_info(
    const templarity_error *error,
    templarity_error_info *out_info);

void templarity_error_release(templarity_error *error);
```

`templarity_renderer_create_requirements` is the only public derivation path;
it validates and deep-copies the complete request before producing an opaque
tuple. `templarity_renderer_probe_fallback` may perform discovery, startup,
handshake, and self-test before returning a snapshot for the supplied
requirements. `templarity_renderer_get_fallback_info` is non-probing: it does
not start or contact a worker and returns the renderer's current observation
for that same complete key, including `Unknown` generation 0 when no retained
observation exists because the tuple was never observed or was evicted.
For a valid requirements handle, both calls return `Ok` with a snapshot for
every availability state; a non-ready state is an observation rather than an
API-call failure. Probe fails only when it cannot publish a coherent
observation or for ordinary API, lifecycle, or allocation failures.
Implementations cache and compare availability by the complete requirements
tuple, never by profile alone. Both functions deep-copy the requirements into
the returned snapshot.

Primary output pointers are required and `out_error` is optional. Every
non-null output location is initialized to null before other validation.
Success publishes one complete primary handle and leaves `out_error` null.
With a non-null `out_error`, failure leaves the primary null and returns one
owned error; allocation failure substitutes `OutOfMemory` with null
`out_error`. With null `out_error`, the original status is returned without an
error allocation. No global or thread-local last-error buffer exists.

### 13.8 Threading and ownership

The intended initial contract is:

- one renderer may serve concurrent render calls;
- logical input is borrowed only for one call and any retained input is
  deep-copied before the call returns;
- configuration and registry state are immutable after creation;
- each result and error has independent ownership;
- result and error getters are thread-safe for immutable concurrent reads;
- renderer release is not concurrent with calls using that renderer;
- worker serialization and bounded queuing are owned internally by the
  renderer;
- native formatting and result construction complete before success is
  returned;
- the API performs no callback into host code during rendering; and
- rendering accesses no host filesystem, network, environment, tokenizer,
  model, media, or inference state.

Close is explicit, idempotent, and bounded: it stops admission, drains already
admitted operations, shuts down or force-terminates/reaps the worker, and
reaches Closed. Release consumes the handle, invokes the same close when
needed, and returns its status; it must not race another renderer call. The
complete state machine is frozen in the normative T0.3 contract.

## 14. Vulformer integration contract

Vulformer is one possible host and is not part of the renderer project.

Vulformer may make renderer support optional at build or packaging time. When
enabled, it pins an exact Templarity Git commit as a Git submodule and includes
that checkout with CMake `add_subdirectory()`. It also pins numeric renderer
API identity 2 and ABI identity 2. The submodule remains an independent
Templarity repository rather than copied implementation code in the Vulformer
source tree. Installed config-mode `find_package(Templarity)` remains supported
for independent consumers, but is not a Vulformer integration condition.

The embedding configuration disables Templarity standalone install/export,
packaging, tests, and shared linkage; enables the independently named embedded
fallback install facility; and adds Templarity with `EXCLUDE_FROM_ALL`. The
parent queries a prefix-relative opaque managed root, prefix-relative installed
maintenance module, and explicit native validator prerequisite through
`templarity_get_embedded_fallback_install_info()`, then calls
`templarity_register_embedded_fallback_install()` from its own non-excluded
directory. It attaches the prerequisite to a normal target and resolves the
opaque root against its actual install prefix, including a prefix supplied by
`cmake --install --prefix`.
Returned paths derive from Templarity's actual validated relative
GNUInstallDirs configuration, so alternatives such as `lib64` are preserved;
empty, absolute, and parent-escaping data/library/libexec directories fail
configuration. Embedded registration uses the top-level state captured while
Templarity itself is configured rather than a caller-scope variable. Any
explicit fallback destination is captured at the same boundary; clearing or
replacing the parent variable after `add_subdirectory()` cannot disagree with
the already-generated install script or bypass relocation policy.
This interface does not expose or authorize private interpreter, worker,
site-package, executable, or protocol layout.

This sequence applies only when a Vulformer service is explicitly configured
for structured CHAT with a positive message capacity and an authenticated
template. Text, token, JSONL, and `maximum_message_count == 0` construction do
not create or probe a renderer, touch CHAT message storage, or start the
fallback worker.

The current ABI v0.2 integration sequence is:

1. pin the exact Templarity Git commit and numeric API and ABI identities 2;
2. after `add_subdirectory()`, query the embedded fallback information,
   register its install rules from the parent, and attach the returned native
   validator prerequisite to a normal target;
3. resolve the returned prefix-relative opaque managed root against the actual
   Vulformer application install prefix to obtain its absolute path;
4. create a v0.2 renderer with that resolved managed root;
5. before publishing the CHAT-enabled Vulformer service, submit one
   `TEMPLARITY_V0_2_ALLOW_PYTHON` (`AllowPython`) render as a readiness probe
   using the actual authenticated template source or bundle and a bounded
   representative context;
6. on success, verify the result's operation ID, template kind, selected name
   or absence, selected-source SHA-256, tokenizer identity,
   `add_special_tokens`, rendered SHA-256, and generation spans against the
   request and rendered UTF-8;
7. tokenize the exact rendered UTF-8 using the authenticated Vulformer
   tokenizer, validate final token IDs, context length, and request capacities,
   allocate the inference request authority, and only then admit the request;
8. classify readiness failure directly from the v0.2 invocation status or,
   for `INVOKE_LOGICAL_FAILURE`, its logical category and detail.

Renderer, worker, template, and tokenization failures occur before inference
admission. Once admitted, inference does not call the renderer or worker.

Vulformer's installer and CHAT build staging may select or acquire the base
CPython under the policy in Phase T5. Templarity owns interpreter qualification,
dependency selection, and managed environment provisioning. The Vulformer
runtime resolves the published managed root and calls the C ABI. Templarity
owns the Jinja environment and worker lifecycle.

Interpreter discovery and acquisition are installer or build-staging
operations. Worker startup and recovery use the published managed root.

ABI v0.2 has no separate fallback-requirements, probe, snapshot, or readiness-
state API. The pre-publication render is the readiness observation for the
exact template, context, tokenizer identity, special-token choice, policy, and
managed root supplied by Vulformer. Worker availability is operational and
does not by itself change model semantics; every later render still reports
its own invocation status or logical result through the v0.2 boundary.

The immutable CHAT-specific model/service identity binds:

- template kind;
- SHA-256 over the exact single-source bytes, or the ordered sequence of exact
  bundle-member names and SHA-256 identities over their exact source bytes,
  together with the selected name;
- selected-source SHA-256;
- tokenizer identity;
- `add_special_tokens`; and
- the applicable frozen ABI v0.2 logical-contract identity plus numeric API
  and ABI identities 2.

It does not bind the resolved managed-root path, worker availability, selected
backend, diagnostics, operation ID, or request-dependent rendered SHA-256 and
generation spans. Those are operational or per-request observations rather
than immutable model/service identity.

## 15. Verification strategy

### 15.1 Reference profile

- **T0.1 complete:** pin CPython 3.14.4, Jinja2 3.1.6, MarkupSafe
  3.0.3, packaging 26.2, and exact Transformers commit/tree identities;
- **T0.1 complete:** record the complete bounded helper/filter/global/test and
  sandbox surface;
- **T0.1 complete:** freeze tokenizer/processor selection,
  undefined/null/error, wrapper, and render-only normalization behavior;
- **T0.1 complete:** reproduce identical normalized probe results in two clean
  platform-specific environments with fully pinned runtime and build
  dependencies.

### 15.2 Logical request and result contract

- **T0.2 complete:** validate all four Draft 2020-12 schemas against their
  metaschema and validate every positive fixture;
- reject invalid UTF-8, duplicate keys, surrogate values, unsupported numeric
  spellings, schema violations, and semantic-only invalid fixtures at their
  declared enforcement layer;
- verify normalizer identity/file-digest/profile linkage and the stable
  capability vocabulary;
- correlate each successful result with the outer compatibility profile,
  selected template name and source hash, request normalizer, tokenizer,
  processor and response-contract identities, and exact derived capabilities;
- verify missing/null/empty distinctions, exact/one-over representative
  bounds, ordered-object member semantics, and strict JSON-text arguments;
- verify every media annotation against the exact rendered UTF-8 byte slice,
  original request indices, order, and non-overlap; and
- verify the frozen T0.1 artifact tree remains byte-identical.

### 15.3 Native formatter

Before T2 native conformance, qualification of a T1.4 registry candidate must
instead prove its closed candidate-only state, one-entry/three-provenance-
member correlation, exact retained evidence identities, deterministic package
bytes, and absence of affirmative formatter, supported-capability,
conformance, token-ID, runtime-lookup, or dispatch claims. This publication
qualification does not satisfy any native formatter check below.

Before formatter conformance begins, verify that the registry candidate's
official revision and exact path resolve to the recorded bytes, that the
recorded license evidence covers that file, and that attribution and `NOTICE`
handling match Section 7.4. When model-card metadata supplied the repository
declaration, also verify exact immutable README evidence, official publisher
authority, root-license absence, and the human coverage/conflict/per-file
reviews. Publication validation must reject missing or mismatched evidence, a
license outside the allowlist, gated/custom-license material, and every
policy-excluded family.

For every registry entry, compare exact rendered bytes and error categories
for:

- system message present and absent;
- single-turn and multi-turn histories;
- empty content, Unicode, embedded NUL rejection, and line breaks;
- generation prompt enabled and disabled;
- required and missing special-token variables;
- every declared capability branch;
- every accepted input-normalizer identity and normalized structured-content
  shape, including same-raw-template/different-normalizer cases;
- media annotation occurrence order, literal, and UTF-8 span without any
  caller-supplied occurrence data;
- malformed roles and message ordering;
- exact boundary and one-over-limit inputs.

Adding a raw or canonical identity without reference evidence is prohibited.

### 15.4 Fallback discovery and worker

- no worker installed;
- configured executable missing;
- process start failure;
- wrong protocol;
- correct protocol but unsupported compatibility profile;
- supported profile with an unsupported render-input normalizer identity;
- supported profile and normalizer with an unsupported processor identity or
  null state;
- supported profile, normalizer, and processor with one or more unsupported
  required capability bits;
- exact supported and unsupported combinations where each individual field is
  supported elsewhere, proving that support is not inferred independently;
- zero, single, and multiple known required capability bits, plus rejection of
  unknown bits;
- incompatible reference identity;
- limit disagreement;
- successful handshake and render for the exact requirements tuple;
- probe and non-probing get return snapshots echoing the complete queried
  requirements without weakening or substituting fields;
- non-probing get returns `Unknown` for an unobserved tuple and does not start
  or contact the worker;
- observations and caches for two tuples sharing a profile remain distinct;
- `Ready` and each unsupported state map to the corresponding Vulformer state
  with the identical requirements payload;
- worker loss before, during, and after a request;
- subsequent worker restart;
- concurrent bounded requests and queue saturation;
- no automatic installation, download, or arbitrary command execution.
- authenticate the three exact admitted T1.2 records, source/admission
  correlations, shared raw identity, and exercised-equivalence member set;
- execute their shared 27-case matrix once through the public C ABI and compare
  all observable successful result/tokenization fields or stable error pairs;
- verify that template and missing-variable errors are nonterminal to the
  worker session; and
- verify that an entry-free `CompareWithPython` call fails before worker
  startup and publishes no Python-only result.

### 15.5 Canonicalization

- equivalent syntax receives the same canonical identity;
- observable whitespace and control-flow changes receive different identities;
- parse failures and unsupported syntax fail closed;
- canonicalizer-version changes cannot reuse an old lookup identity;
- runtime never trusts a caller-provided canonical hash.

### 15.6 Host tokenization

Integration fixtures compare:

- exact rendered bytes;
- tokenization contract;
- complete final token ID sequence;
- BOS/EOS and generation-prompt behavior;
- required special-token atomicity;
- native and Python parity where both paths are eligible.

### 15.7 T0.3 error, ABI, worker, and packaging boundary

- treat the complete negative-case and lifecycle/availability transition sets
  as machine-readable contract inventories; T0.3 executes schema validation of
  all positive worker messages and six selected negative schema mutations, but
  does not claim production execution of every inventory entry;
- reconstruct the qualification-only Python validator environment from pinned,
  hashed wheels without granting runtime network authority;
- exact status/detail, capability-bit, fallback-state, and enum values;
- C11/C++ header inclusion with every locally available compiler;
- opaque requirements derivation, structure-size/version/reserved checks,
  presence/null/empty representation, and failure-atomic outputs;
- all T0.2 limits mapped once, plus operational deadlines and frame arithmetic;
- exact-tuple observation, discovery, handshake, sequential IPC, timeout,
  loss/restart, and close/drain transition fixtures;
- static/shared same-instance ownership and emergency OOM behavior;
- independent installed C and C++ consumers in T4;
- **T4.1 complete:** relocate separate static and shared install trees, then
  configure, build, and run strict C11 and C++17 consumers using only
  `find_package(Templarity 0.1.0 EXACT CONFIG REQUIRED)` and
  `Templarity::templarity`;
- **T4.1 complete:** verify the installed inventory, absence of source/build/
  staging paths, static dependency resolution, shared-use definition, exact
  shared exports, and absence of a `libpython` dependency;
- **T4.2 Linux scope complete:** generate separate Linux x86_64 static/shared
  TGZ archives with CPack, inspect their closed eight-file inventories, extract
  them to new paths, and qualify strict installed-boundary consumers;
- **T4.2 Linux scope complete:** verify the official BSL-1.0 bytes, installed
  copyright, exact shared exports, no `libpython` dependency or RPATH/RUNPATH,
  and T3.5 full behavior against the extracted shared package;
- **T4.4 local boundary complete:** audit and qualify the unchanged 16-symbol
  candidate with native version `1.0.0` and `SOVERSION 1`, qualify
  same-major installed metadata, and qualify relocated static
  `add_subdirectory()` consumption without leaking tests/install/packaging;
- **T4.4 API documentation follow-up complete:** document every public handle,
  value, structure field, and function through external Doxygen plus a strict
  C11 consumer guide, without modifying the frozen public header or native
  package inventory;
- **T4.4 unexecuted candidate check:** no actually independent clean Linux
  x86_64 environment was available; do not claim that coverage or treat it as
  a gate for the superseding ABI v0.2 work;
- Debug and genuine release behavior;
- sanitizer and concurrent ownership tests;
- in the future Vulformer integration phase, qualify a Windows native-only
  package with no Python dependency; portable build intent alone is not
  Windows qualification;
- ABI v0.2 application-private fallback provisioned during install or explicit
  maintenance, including `AUTO`, `REQUIRED`, and `OFF` modes;
- missing worker does not break native rendering;
- registry and worker version mismatch fail closed.

### 15.8 Engineering trust, fault, and control-cost boundary

The production actor addressed by the native request core is a malicious or
abusive chatbot user whose messages, roles, tool payloads, metadata, and other
logical request values reach Templarity through the host. The protected assets
are process memory safety, bounded CPU and memory consumption, renderer
availability, and request/result correlation and rendered-output integrity.
That user does not by default control the authenticated template, registry,
renderer configuration, executable path, or local filesystem. A host that
delegates any of those authorities creates a separate ingress boundary and is
responsible for treating it as such.

T2.1 owns checked arithmetic, pre-allocation limits, strict UTF-8 validation at
required external string ingress, deterministic status/detail propagation,
failure-atomic bounded output, and work bounded by accepted input/output
limits. It validates those facts once and carries typed views into formatters.
Worker isolation and sandboxing, process deadlines, package hardening,
registry signing, remote-update policy, and host-integration security remain
deferred to their applicable later phases.

T3 introduces one independently mutable process boundary. Native request facts
are validated once at the host-to-renderer ingress; bounded worker frames and
worker results are separately validated once because the worker process can
fail or return malformed data independently. That boundary validation is not
permission to reparse or revalidate the same facts repeatedly within either
process. The frozen T0.3 loss, timeout, close, and restart results apply without
adding transparent render retry or a general recovery framework.

Externally controlled templates, requests, registry data, worker responses,
retained files, and publication destinations are untrusted at their actual
ingress boundaries. The component that owns each ingress must perform its
strict decoding, schema, identity, bounds, authority, and lifecycle checks
before publishing authenticated typed facts to the rest of the pipeline.
External rejection, T0.3 lifecycle handling, and worker process isolation are
real boundaries and remain mandatory.

An official dependency artifact becomes trusted installation input after its
exact authorized source, distribution, filename/tags, byte count, and SHA-256
match authenticated release authority. An application-private managed
fallback root is trusted installer-owned configuration, and third-party writes
to that installation directory are outside the threat model. Ownership-marker
and status checks establish correctness and reproducibility; they are not an
independent security boundary against the installer or another writer with
installation authority.

Values produced within one authenticated single-process development-tool
pipeline are not separate adversarial inputs at every internal call. Validate
them once, retain their provenance, and carry them forward without repeated
file reads, parsing, source reconstruction, hashing, schema traversal, or
semantic validation unless a later boundary can independently alter them. A
repository writer able to change implementation, verifiers, tests, manifests,
and expected hashes is not a meaningful adversary against an in-repository
self-check. Such a check may establish reproducibility or implementation
correctness, but it must not be described as independent security protection.

Before making a control a security requirement, its proposal must state the
actor, protected asset, reachable input or authority boundary, plausible
consequence, reason the existing boundary controls are insufficient, and
expected production, CI, and maintenance cost. If those facts cannot be stated
concretely, the control is not added as a security requirement. A control that
adds measurable production latency, repeated filesystem access or parsing, or
material qualification cost additionally requires a measurement and an
explicit project-owner decision tied to the concrete threat or correctness
property.

Templarity does not add retry, rollback, compensating recovery, duplicate
authoritative state, repeated validation, exhaustive internal-state mutation
matrices, or defensive abstraction solely to survive its own implementation
bugs. Fix the violated invariant or implementation instead. Internal failures
continue to use the frozen T0.3 status, lifecycle, and worker-isolation rules;
this engineering rule neither adds a process-fatal doctrine, suppresses a
required failure result, nor expands recovery. Any such T0.3 change requires a
separate project-owner-approved contract change.

Complete environment-independent negative inventories run once. Additional
qualified environments and hash seeds run only the positive environment
authentication and deterministic recapture work that can vary with those
configurations, unless a negative behavior itself is environment-dependent.
Prefer deletion when a mechanism has no real boundary, consumer, or frozen
contractual purpose; tests do not justify retaining dead defense-in-depth.

## 16. Development order

### Phase T0: Cross-project contract and reference profile

#### T0.1: First reference compatibility profile — complete

- froze `hf-transformers-b3a36037-cpython314-jinja316-v1` with exact source,
  interpreter, Jinja2, MarkupSafe, dependency, and platform identities;
- qualified the bounded Jinja and Transformers wrapper surface in two clean
  environments;
- retained a machine-readable profile, complete qualification lock, and
  reproducible evidence without implementing runtime components.

#### T0.2: Logical request and result contracts — complete

- selected the Templarity project name and the then-provisional `templarity_`
  prefix, which T0.3 freezes for candidate ABI v1;
- froze the Draft 2020-12 request, result, tokenization, and normalizer schema
  family with closed v1 fields;
- froze discriminated structured content, source-qualified reasoning,
  data-only tools, calls/results, documents, media, options, special tokens,
  ordered objects, and signed-integer numeric semantics;
- froze renderer-derived logical capabilities, authenticated processor
  identity/null semantics, request/result correlation, result/media
  annotations, two authenticated first-profile normalizer identities, complete
  bounds, and host/renderer ownership;
- retained validated positive, negative, exact-fit, and one-over contract
  fixtures without adding a runtime implementation.

#### T0.3: Error, ABI, and worker contracts — complete

- froze error/status mapping and fallback operational states;
- mapped the frozen logical capabilities and schemas to the candidate public C ABI,
  including lifetime, allocator, close/drain, concurrency, and configured-limit
  details;
- froze worker handshake, discovery, IPC, and static/shared-library behavior
  without changing the T0.2 logical contracts;
- retained a compile-checkable C11/C++ header, closed worker-message schema,
  machine-readable numeric/limit/state contracts, fixtures, and offline
  qualification evidence.

### Phase T1: Python reference and registry tooling — complete

Planning estimate: four focused implementation sessions.

1. **Complete (T1.1):** build the pinned offline reference runner and
   versioned license/provenance admission checks; reject retention or fixture
   capture unless the exact source file is eligible under Section 7.4. The v2
   contract admits Apache-2.0 evidence through an authenticated in-tree file or
   qualifying immutable official model-card metadata, with explicit human
   authority, coverage, conflict, and per-file review. The retained
   qualification uses only project-owned synthetic sources and adds no model
   support claim or runtime requirement.
2. **Complete (T1.2):** admitted three exact Mistral/Mixtral legacy revisions,
   then captured deterministic rendered-byte, structured-error, and
   host-tokenization fixtures with complete request/result correlation and
   exercised-scope equivalence evidence.
3. **Complete (T1.3):** implemented bounded raw-identity, versioned
   development canonicalization, parser-bound AST-surface, and deterministic
   same-raw candidate-group tooling. Canonical and AST similarity remain
   publication evidence only and grant no runtime matching or native-dispatch
   authority. One authenticated analysis context validates and correlates each
   admitted source with its T1.2 oracle once, then carries those facts through
   report and candidate publication. Qualification independently reconstructs
   the retained artifacts once. The Mistral legacy group binds only the exact
   shared raw identity and the T1.2 27-case exercised equivalence.
4. **Complete (T1.4):** published one closed, inspectable development-only
   registry candidate for the shared Mistral/Mixtral legacy raw identity, with
   three ordered provenance members, separate acyclic contract/package/
   qualification manifests, and an offline report built from exactly four
   environment-slot/hash-seed observations. Exercised capabilities remain
   separate from support claims; no formatter identity, immutable parameters,
   native conformance, token-ID evidence, runtime lookup, or dispatch authority
   was added.

### Phase T2: First verified native formatters

**Paused after T2.1.** The Phase T4 candidate packaging work is complete.
Resuming T2.2 requires a project-owner decision on priority and the native
dispatch contract applicable to ABI v0.2.
T1.4 candidate publication remains review input and is not an accepted
registry entry.

Planning estimate: six to eight focused implementation sessions. The range
allows the Qwen and Mistral tool/reasoning variants to split when their error
surfaces do not share a clean implementation.

1. **Complete (T2.1):** added an offline CMake/CTest skeleton, portable C++17
   checked arithmetic, strict UTF-8 ingress validation, failure-atomic bounded
   output, typed status/detail propagation, a formatter interface preserving
   validated Absent/Null/Value content and named special-token facts, and
   fail-closed candidate-ABI entry points. No formatter,
   accepted registry, dispatch authority, worker, or filesystem/network lookup
   was added.
2. **Deferred until after T3:** implement and differentially qualify the Tier 1
   Mistral/Mixtral legacy text formatter against the compatible worker oracle.
3. Integrate entry-bearing immutable registry parameters and fail-closed native
   dispatch using the exact raw, normalizer, processor-or-null, profile, and
   capability tuple.
4. Implement and qualify the allowlisted Qwen 3 non-thinking formatter group.
5. Implement and qualify the Qwen 3 hybrid/forced-thinking formatter groups.
6. Implement and qualify the Mistral v0.3/Mixtral/Nemo tools groups, splitting
   this work into two sessions if the observable error behavior requires it.
7. Run cross-formatter differential, bounds, sanitizer, malformed-input, and
   portability hardening; use an eighth session if fixes materially change a
   formatter or registry entry.

The original native candidates and estimate remain useful historical planning
inputs. Phase T6 admits further eligible Vulformer CHAT models and qualifies
their rendering paths. Select additional native work after that evidence
identifies a requirement for Python-free operation or a measured benefit.
Every native entry remains subject to Section 7.4 and the ABI v0.2 dispatch
decision. Gemma 4 native work and any dedicated GPT-OSS/Harmony adapter
remain separately scoped tracks.

### Phase T3: Optional Python worker — complete

**T3.1--T3.5 are complete.** T3.1--T3.3 delivered one vertical
slice ending with a single synchronous bounded Python-worker render path. T3.4
then applied the frozen queue/concurrency limits, complete monotonic operation
deadlines, terminal-session observation invalidation, no-retry queue failure,
and explicit later-session restart rules to that reachable path. T3.5 connected
the retained T1.2 evidence to the public `AllowPython` boundary and retained
entry-free `CompareWithPython` failure before worker startup. This scheduling
change did not
alter the frozen T0.1--T0.3 contracts, promote the T1.4 candidate, or authorize
native dispatch. The managed executable path has been qualified on Linux
x86_64; cross-platform process qualification remains later hardening work.

Planning estimate: five to six focused implementation sessions.

1. **Complete, integrated stage T3.1:** strict bounded request decoding, T0.2
   schema and semantic validation, template selection, capability derivation,
   immutable requirements construction, the authenticated entry-free
   ProjectDefault registry, and renderer lifecycle. Native lookup remains
   empty and fail-closed.
2. **Complete, integrated stage T3.2:** exact separately selected worker
   package, deterministic PackageRelative and ExplicitExecutable discovery,
   and non-probing tuple-specific availability. The runtime does not search
   for or install Python.
3. **Complete, integrated stage T3.3:** one synchronous process path over
   inherited anonymous pipes, worker hello, effective-limit validation,
   self-test, bounded frame encoding/decoding, schema validation, identity
   correlation, probe, and one end-to-end `AllowPython` render path. Renderer
   creation was enabled only in the same delivered slice, so no interim probe
   or render meaning was introduced.
4. **Complete stage T3.4:** structured terminal protocol failures, exact
   `concurrent_renders` admission, the bounded single-worker queue, one
   absolute deadline per startup, complete handshake, render, and shutdown,
   one-generation WorkerLost replacement for every Ready observation of a
   lost session, failure of queued work without retry, and deterministic new
   session creation only for a later explicit operation. Release returns the
   initiating bounded-close status. The 64 KiB stderr ring drains a bounded
   amount per poll so it cannot hide deadline expiry. Once a wire failure is
   established, termination and reap use one separate bounded cleanup deadline
   based on `worker_shutdown_timeout_ms`; successful cleanup reaps before API
   return, and a cleanup failure is not discarded. Result validation also
   enforces the effective tokenizer-mode bound and the current tuple's exact
   null semantics; protocol integer serialization is locale-neutral.
5. **Complete stage T3.5:** authenticated all three admitted T1.2 records and
   their exercised equivalence; derived and advertised only their nine complete
   requirements tuples; executed the shared 27-case matrix once through the
   public ABI with 17 exact successes and ten stable errors; preserved
   nonterminal template failures; and proved that entry-free
   `CompareWithPython` fails before worker startup. Complete native/fallback
   result and error comparison remains scheduled with the first native
   formatter in T2.2/T2.3 or its direct follow-up.
6. When needed, use a separate hardening session for fault injection,
   cross-platform process behavior, package-relative deployment boundaries,
   and security review.

Do not treat library-owned formatters without authenticated template source,
including modern `mistral-common`, as ordinary Jinja fallback requests. The
generic worker rule in Section 7.4 does not create official support for a
policy-excluded model.

### Phase T4: Independent packaging and release

Historical ABI v0.1 candidate phase. **T4.1, T4.2, and T4.3 are complete.
T4.4 completed its implementation, documentation, and locally available
qualification; no actually independent clean Linux x86_64 environment was
available, so that coverage is not claimed. The project has reclassified this
work as an unreleased ABI v0.1 candidate and moved the current task to ABI
v0.2 rather than releasing or completing another ABI v0.1 gate.** T4.2
completion is based on the qualified Linux x86_64 static/shared native-only packages. Windows build,
package, extraction, PE, and runtime qualification were not performed; by
project-owner decision, Windows support moves to a future integration phase
coordinated with Vulformer rather than remaining a T4.2 completion condition.
The project owner selected BSL-1.0 for Templarity-created material and adopted
the permissive contribution policy in `CONTRIBUTING.md`. T4.4's native
`1.0.0`, numeric ABI 1, same-major 1.x behavior, and SONAME/SOVERSION 1 are
retained qualification identities, not a formal release or compatibility
commitment.

Planning estimate: three to four focused implementation sessions.

1. **Complete (T4.1):** added standard relocatable CMake install/export
   metadata for separate static and shared candidate libraries and qualified
   strict independent C11/C++17 consumers after moving each install tree to a
   different absolute prefix. The exact install inventory is the native
   library, public header, and CMake config/version/export files only.
2. **Complete (T4.2):** BSL-1.0, the contribution policy, standard CPack
   generation, and Linux x86_64 native-only static/shared TGZ qualification are
   complete. The candidate names are
   `templarity-0.1.0-linux-x86_64-static.tar.gz` and
   `templarity-0.1.0-linux-x86_64-shared.tar.gz`; they are not a stable naming
   policy. Native Windows x86_64 static/shared package build, extraction, PE
   inspection, and execution were not performed and are not qualified. By
   project-owner decision, they belong to the future Vulformer integration
   phase and are not unfinished T4.2 work.
3. **Complete (T4.3):** produced independently versioned Linux x86_64 / CPython
   3.14.4 worker and development-validator/fixture candidate packages with
   exact offline wheelhouses and hash-locks, license and NOTICE evidence, SPDX
   2.3 JSON SBOMs, unsigned provenance, closed manifests, fresh-environment
   worker qualification, and repository-free development qualification. The
   worker, protocol, profile, requirements tuples, and 17-success/10-error
   behavior were unchanged; the native-only packages remain Python-free.
4. **Complete local candidate work (T4.4):** the compatibility audit qualified
   the unchanged 16-symbol candidate as native `1.0.0`; shared builds use
   `SOVERSION 1`, installed metadata exercises same-major compatibility, and the
   relocated static `add_subdirectory()` plus installed static/shared local
   boundaries are qualified. Preserve installed `find_package` consumption for
   independent users. Vulformer pins an exact Git submodule commit and uses
   `add_subdirectory()`. Independent clean
   Linux x86_64 artifact qualification was not performed and is not claimed.
   The candidate API documentation follow-up is complete through
   [`C_API.md`](C_API.md) and [`C_API_REFERENCE.dox`](C_API_REFERENCE.dox);
   these source-checkout documents
   do not change the closed native archive inventory.

### Phase T4.5: ABI v0.2 and managed Jinja fallback

Complete. T4.5.1 through T4.5.8 are complete. Replace the
pre-release ABI v0.1 candidate without preserving binary compatibility. The
complete project-owner direction is
[`ABI_V0_2_DIRECTION.md`](ABI_V0_2_DIRECTION.md); the implementation sessions
must turn it into new versioned contracts and qualification before changing
production behavior.

1. **Complete (T4.5.1):** the independent Jinja2/MarkupSafe-only candidate
   matched all 27 retained T1.2 cases, 55 additional reference/candidate
   cases, and ten candidate-only closed-bundle cases. No demonstrated semantic
   gap requires Transformers in production. The controlled exact environment
   is reproducibility evidence, not a kernel/dependency patch compatibility
   requirement; see
   [`T4_5_1_JINJA_COMPATIBILITY.md`](T4_5_1_JINJA_COMPATIBILITY.md).
2. **Complete (T4.5.2):** froze the generic bounded UTF-8 Jinja
   template/bundle and ordered JSON-compatible context contract, including
   strict input numbers, qualified standard Jinja expression semantics, a
   historically closed environment without a time helper, UTF-8 generation spans, excluded
   ambient RNG helpers, bounds, errors, policy, deadline, result, and
   correlation semantics. The execution-backed 246-case full qualification,
   14-case positive-only reproducibility qualification, and
   authenticated artifact family are described in
   [`ABI_V0_2_LOGICAL_CONTRACT.md`](ABI_V0_2_LOGICAL_CONTRACT.md).
   A later narrow successor enables only `strftime_now` for the qualified
   Python fallback; see [`STRFTIME_NOW_AMENDMENT.md`](STRFTIME_NOW_AMENDMENT.md).
   A cumulative successor also expands finite JSON non-integer spelling while
   preserving the frozen contract; see
   [`JSON_NUMBER_AMENDMENT.md`](JSON_NUMBER_AMENDMENT.md).
3. **Complete (T4.5.3):** froze the definition-only C ABI v0.2 over that
   contract with numeric API/ABI identities 2, three opaque owning objects,
   nine versioned symbols, exact request/result/failure mappings, and qualified
   ownership, cancellation, close/drain, and publication rules. The
   contract-local candidate header remains an unchanged definition artifact; see
   [`ABI_V0_2_C_CONTRACT.md`](ABI_V0_2_C_CONTRACT.md).
4. **Complete (T4.5.4):** implemented the nine frozen C declarations, a
   production Jinja2/MarkupSafe-only `templarity_worker` module, and direct
   lazy launch from an explicitly configured managed root over private
   inherited pipes. The initial 124-case full qualification exercises the compiled
   library and real worker, while the 17-case positive-only run establishes
   the requested hash-seed/timezone reproducibility delta. Transformers is
   absent from the production dependency graph. The protocol and environment
   layout remain private, replaceable implementation details; see
   [`PRIVATE_V0_2_WORKER.md`](PRIVATE_V0_2_WORKER.md). A narrow
   project-owner-approved
   [`precedence-amendment.json`](../contracts/t4.5.4/precedence-amendment.json)
   retains every T4.5.2/T4.5.3 byte while moving Jinja-dependent validation
   behind actual backend availability. Generic native context, operation-ID,
   selection, wrapper projection/default, and projected-tree accounting remain
   before policy. The amended full qualification passes 132 cases; the
   positive-only selection remains 17 cases.
5. **Complete (T4.5.5):** Templarity-owned application-private provisioning
   supplies `AUTO` (default), `REQUIRED`, and `OFF` install modes plus explicit
   install, rebuild, status, and remove operations. It selects CPython by
   qualified minor, consumes either a closed authenticated wheelhouse or
   separately authorized exact install-time acquisition, validates a fresh
   isolated environment through the real T4.5.4 worker boundary, and publishes
   it failure-atomically. CMake configure/build remain Python-independent;
   staged packaging never publishes a build-host root. Runtime never installs,
   downloads, upgrades, or repairs dependencies. See
   [`PRIVATE_FALLBACK_PROVISIONING.md`](PRIVATE_FALLBACK_PROVISIONING.md).
6. **Complete (T4.5.6):** the authenticated support policy qualifies Linux
   x86_64 with glibc 2.17 or newer for GIL-enabled standard-ABI CPython 3.11
   through 3.14, Jinja2 3.1.0 through 3.1.6,
   and MarkupSafe 3.0.3. All 28 cells execute the real worker and public ABI.
   Exact release provisioning separately selects Jinja2 3.1.6 and one
   CPython-minor-specific MarkupSafe 3.0.3 wheel. Compatible CPython patches
   within each minor are accepted; exact patches and the Linux kernel release
   are evidence, not selectors. See [`FALLBACK_SUPPORT.md`](FALLBACK_SUPPORT.md).
7. **Complete (T4.5.7):** qualified lazy persistent worker ownership, bounded process communication,
   control-channel EOF shutdown, abnormal parent death, no retry of the current
   failed request, later restart, and bounded termination/reap. Keep the
   interpreter, environment layout, executable, protocol, and worker identities
   private rather than freezing them into the public ABI. The 98-case full and
   22-case positive-only inventories use the compiled ABI and real
   subprocesses; see
   [`WORKER_LIFECYCLE_QUALIFICATION.md`](WORKER_LIFECYCLE_QUALIFICATION.md).
8. **Complete (T4.5.8):** separated standalone native
   install/export/package rules from explicitly registered
   application-private fallback support. A generic parent fixture statically
   links `Templarity::templarity` through
   `add_subdirectory(... EXCLUDE_FROM_ALL)`, attaches the queried validator
   prerequisite to its normal graph, installs to a changed prefix, provisions
   and renders through the real ABI v0.2 worker, and consumes the self-locating
   maintenance module without installed package config metadata. The 48-case
   full and 33-case positive-only inventories also cover option combinations,
   `OFF`, `AUTO`, `REQUIRED`, `DESTDIR`, exact embedded inventories, missing
   prerequisites, duplicate registration, alternate relative GNUInstallDirs,
   absolute-directory and caller-scope-shadow rejection, source/build path
   leakage, and ASan/UBSan. Configure and normal build remain Python-free; see
   [`PRIVATE_FALLBACK_PROVISIONING.md`](PRIVATE_FALLBACK_PROVISIONING.md).
9. Preserve exact-identity admission for native dispatch while allowing a
   host-authorized fallback template without runtime license, copyright,
   attribution, or provenance checks. Keep template, executable, interpreter,
   environment, endpoint, and network authority outside chatbot-user input.
10. T4.5.8 exposes private support through a closed CMake registration/query
   boundary independently of standalone installation. Vulformer pins a
   Templarity submodule, supplies an application install
   prefix, uses the returned opaque root and prerequisite, and calls the public
   ABI v0.2 C API with numeric API and ABI identities 2; it does not select
   Python packages, run `pip`, or implement the worker protocol.
   The T5 support-only registration lets the host select an interpreter at
   its destination and then invoke the installed Templarity maintenance owner.

The current planning total for T1 through T4 is therefore approximately 18 to
22 focused implementation sessions. Review-only follow-ups and each additional
formatter family beyond the named initial T2 groups are extra work rather than
being absorbed into these estimates.

### Phase T5: Vulformer integration

The Linux host integration is implemented in Vulformer. The generic embedding
exercise is recorded in T4.5.8. Vulformer pins Templarity
`a05e4efbb3ce098b9518dad7fd631b2e40cdba7d` with API and ABI identities 2 at
[Vulformer main revision `13fb3a8a`](https://github.com/shibatch/vulformer/tree/13fb3a8a847561a46f00b9f377cf83bb624e63a7/external).
The merged [ABI v0.2 integration](https://github.com/shibatch/vulformer/pull/329)
records an alternate-layout configure, build, install, managed-root provision,
and readiness run. The retained
[host test](https://github.com/shibatch/vulformer/blob/13fb3a8a847561a46f00b9f377cf83bb624e63a7/src/tester/api1/test_templarity_chat_host.cpp)
checks rendered UTF-8 and final token IDs against the pinned SmolLM2 oracle.
The current pin includes the time-helper and finite-number successors.

Ubuntu 22.04 LTS on Linux x86_64 is an explicit installation support target
for the host integration because deployed AWS nodes still use it. The
acceptance case starts with the distribution's Python 3.10 and preserves it.
The application install must work on that OS with a compatible interpreter
either present before install or acquired on demand. When it acquires an
interpreter, that interpreter must stay available after removing the build
checkout and restarting the service.
[Ubuntu 22.04 default Python](https://packages.ubuntu.com/jammy/python3).

The project owner chose on-demand CPython acquisition to keep the ordinary
Vulformer distribution small. The distribution omits the interpreter archive.
For CHAT installation on supported Linux x86_64, the installer uses an
explicit interpreter if provided and checks it through Templarity. Otherwise
it first reuses a qualified interpreter available at the destination, including
an already provisioned application-private interpreter. A separate Vulformer
CMake option, disabled by default, authorizes CPython acquisition for the
CHAT installer and build staging. Wheel acquisition has its own
Templarity setting. With CPython acquisition enabled and no compatible
interpreter available, the installer downloads the
exact product-pinned upstream archive, verifies its SHA-256, and installs it
at a durable application-private path under the actual destination prefix
before invoking Templarity provisioning. A rejected explicit interpreter is
reported as a configuration failure.

The destination-install candidate is locally qualified at Vulformer commit
`02c7110425e8da6bf0cf74acaded2e0f882e8bf6`, on the
`codex/templarity-t5-destination` branch. It pins Templarity
`a2201de5c399d6e21e1ac2936ab90097eca59f35`. Product configuration
does not select CPython. The installer uses support-only registration and
supplies the interpreter to the installed Templarity maintenance owner.
Build-stage selection is separate and does not become a destination default.

On Ubuntu Base 22.04.5 x86_64 with glibc 2.35 and GCC 12, the CPU Release
product passed the Linux T5 installation checks:

- A compatible CPython and the locked wheelhouse were reused offline.
- With only system Python 3.10.12, enabled acquisition installed the
  pinned private CPython 3.11.18 at the actual destination. The installed
  validator rendered through ABI v0.2 in two fresh processes without
  networking, a checkout, or a build tree. System Python was unchanged.
- With acquisition disabled or unsuccessful, `AUTO` installed an operable
  native product and `REQUIRED` failed. An incompatible explicit interpreter
  failed rather than silently switching to another one.
- With `TEMPLARITY_FALLBACK_POLICY=OFF`, the native product built, installed,
  and its CLI executables started while the system Python executable and
  networking were unavailable, even with acquisition enabled.

This closes the local Linux installation qualification. Delivery of the
Vulformer branch and Vulformer's full regression gate are separate; this
result does not claim either, actual AWS-node execution, or Windows
qualification.

On Ubuntu 26.04.1, the installed CHAT startup regression also passed on
Vulformer candidate `086524a9a4b7d81c04443c1e3da4b03cc5db15cd` (whose
installer is the one qualified above). It checks alternate GNUInstallDirs
paths, a non-default runtime configuration name, installed worker readiness,
and clean server shutdown. The installed server also started and stopped in
two fresh networkless processes with the checkout and alternate build tree
hidden. The test reused a verified local compact fixture and sent no
inference request. This is a focused host regression, not the full
Vulformer test gate.

The following items describe the host integration contract and its remaining
platform work. Formal stable-ABI, 1.0, SONAME/SOVERSION, and installed-package
compatibility decisions remain future work.

- pin one exact Templarity Git submodule commit and numeric API and ABI
  identities 2, and include it with CMake `add_subdirectory()`; do not make
  installed `find_package` discovery a Vulformer integration prerequisite;
- qualify Windows x86_64 build, native-only package, extraction, PE surface,
  and runtime behavior as part of the coordinated Windows host integration;
- add the thin host adapter, query and register embedded fallback support,
  attach its native validator prerequisite, and resolve the returned managed
  root to an absolute path against the actual Vulformer install prefix;
- preserve the runtime opt-in boundary: only structured CHAT with positive
  message capacity and an authenticated template creates or probes a renderer;
  text, token, JSONL, and `maximum_message_count == 0` construction does not
  create or probe a renderer, touch CHAT message storage, or start the fallback
  worker;
- for such a CHAT-enabled service, create the v0.2 renderer with the resolved
  root and construct a bounded request from the authenticated template source
  or bundle, selected name, tokenizer identity, and special-token choice;
- bind its immutable CHAT model/service identity to template kind, exact
  single-source or ordered bundle-member identities and selected name,
  selected-source SHA-256, tokenizer identity, `add_special_tokens`, and the
  applicable v0.2 contract plus numeric API and ABI identities 2; exclude the
  operational and per-request fields identified in Section 14;
- before CHAT-enabled service publication, perform one
  `TEMPLARITY_V0_2_ALLOW_PYTHON`
  (`AllowPython`) render with the actual template and representative bounded
  context as the readiness probe;
- verify result correlation, selected-source and rendered hashes, and
  generation spans, then perform host tokenization and prove final token-ID
  parity before inference admission;
- classify readiness failures directly from v0.2 invocation status and logical
  category/detail without a separate requirements, probe, snapshot, or
  readiness-state API;
- reuse the same path from future Web, compatibility, and language bindings.

### Phase T6: Open-source model coverage and extended capabilities

After T5, qualify CHAT rendering for eligible open-source model releases
within the actual capabilities of Vulformer's implemented model and
tokenizer paths. Refresh the candidate set from Vulformer's production
admission matrix as support grows. For this planning snapshot, use the
[Vulformer model-admission matrix at `13fb3a8a`](https://github.com/shibatch/vulformer/blob/13fb3a8a847561a46f00b9f377cf83bb624e63a7/doc/MODEL_ADMISSION.md#2-current-support-matrix).
This snapshot is a development input. The renderer still selects and
qualifies behavior by authenticated template, context and tokenizer facts.

The opening queue uses representative official releases. Linked qualification
reports cover only their stated revisions and tested routes. Other entries
are candidates for Section 7.4 review and execution-backed qualification.
A candidate listing grants no admission, native dispatch, or support status.
The [T6 source review](T6_SOURCE_INTAKE.md) identifies exact pending sources,
separates their license evidence routes, and records decisions still needed.

| Vulformer model families | First CHAT qualification candidates |
|---|---|
| Mistral and Mixtral | The three admitted T1.2 revisions pass the [ABI v0.2 legacy text and host tokenizer qualification](LEGACY_TEXT_QUALIFICATION.md). Review the Mistral v0.3, Mixtral tools and Nemo candidates from Section 19 before their tool paths. |
| SmolLM3 and dense Qwen2/Qwen2.5 | The exact SmolLM3-3B and Qwen2.5-7B-Instruct [Apache-2.0 adaptations](DERIVED_TEMPLATE_QUALIFICATION.md) pass the scoped ABI v0.2 and host tokenizer checks. Other revisions and full tool workflows remain unqualified. |
| Qwen3 dense and MoE | Start with the text and thinking variants in Section 19. Evaluate tool CHAT separately, including [Qwen3-Coder-30B-A3B-Instruct](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/b2cff646eb4bb1d68355c01b18ae02e7cf42d120/README.md). |
| Qwen3Next and Qwen3.5 dense text | Start with [Qwen3-Next-80B-A3B-Instruct](https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct/blob/9c7f2fbe84465e40164a94cc16cd30b6999b0cc7/README.md) and the text route of [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/README.md). Qualify the exact context projection and host tokenization of each route. |
| Gemma 4 dense and MoE | Gemma 4 is the priority for further T6 qualification. The five exact [Gemma 4 template admissions and adaptations](GEMMA4_TEMPLATE_QUALIFICATION.md) pass the scoped ABI v0.2, tool formatting, media marker, and pre-expansion HF tokenizer checks. Qualify the Unified and standard processor paths separately, then the applicable host media paths. |
| GPT-OSS | Qualify the official HF Jinja template candidates in Section 19 first. Treat a dedicated Harmony adapter and host response parsing as separate work. |

Use the same intake for additional Vulformer families, including Qwen2 MoE,
DeepSeek V2/V3 and DiffusionGemma. Open a candidate only when a concrete
official release meets Section 7.4, supplies an authenticated CHAT template,
and has the applicable host CHAT and tokenizer path. A family name, a
converted package, or an inference witness cannot establish that scope.
Llama-compatible execution can cover eligible derivatives with their own
admitted source. The Llama 3.x and Gemma 3 exclusions in Section 7.4 apply.
Library-owned formatting without an authenticated template requires an
explicit future provider contract.

1. **Intake and reference evidence.** For each exact release, record
   publisher, revision and template or bundle identities, license and notice
   decisions, tokenizer identity, reference environment, selected CHAT
   branches, and the applicable host path. An identical source may share
   reference cases only after context, tokenizer and output/error equivalence
   have been established.
2. **Text and tools qualification.** Exercise the admitted template through
   the production ABI v0.2 managed fallback and compare exact rendered
   UTF-8 and structured errors with the pinned official oracle. Check host
   tokenization separately under Section 15.6. Record the paths exercised
   for text, thinking, tools and documents. A proved compatibility gap
   becomes a scoped contract or worker task. Transformers stays a
   development oracle.
3. **Media and optional native qualification.** Add media paths when host
   processor identity, normalization, placeholder annotations, and final
   token IDs can each be qualified. Keep media loading and token expansion
   with the host. Native candidates follow T2 and require their own exact
   dispatch authority and parity evidence. Additional compatibility
   profiles require independent qualification. Consider runtime canonical
   matching only if exact raw registry expansion is insufficient.

Record support per qualified revision, template, host route and feature.
An oracle capture or a successful generic render is evidence at its own
level. Official host CHAT coverage requires result and error parity plus
the final host token-ID check for the claimed scope.

## 17. Decisions retained by this draft

- The renderer is a project independent of Vulformer.
- The project name is Templarity and the public C prefix is `templarity_`.
- The implemented header, numeric API/ABI 1, 16 symbols, T0.2/T0.3 contract,
  package `1.0.0`, same-major CMake behavior, and SONAME/SOVERSION 1 are retained
  ABI v0.1 candidate facts. They were not formally released as stable ABI v1,
  and ABI v0.2 need not preserve them.
- The imported and source-tree alias target is `Templarity::templarity`.
  Vulformer pins an exact Git submodule commit and numeric
  API and ABI identities 2, uses `add_subdirectory(... EXCLUDE_FROM_ALL)`, and
  defaults to static linkage. Templarity tests, standalone install/export,
  embedded fallback support, and packaging require explicit narrowly named
  opt-in when it is a subproject.
  An embedding parent explicitly registers fallback support from its own
  non-excluded directory, attaches the queried native validator prerequisite
  to a normal target, and receives only prefix-relative opaque managed-root
  and maintenance-module locations. Standalone install/export/package rules
  are independent of this facility.
- Templarity-created source, public headers, build definitions, documentation,
  tests, and qualification tooling use the Boost Software License 1.0
  (`BSL-1.0`) with the copyright notice `Copyright (c) 2026 Naoki Shibata and
  Templarity contributors`.
- Contributions require no CLA, assignment, mandatory DCO/sign-off, separate
  patent agreement, bot, or provenance service. Contributors retain copyright,
  represent their right to submit, and license accepted contributions under
  BSL-1.0; third-party and model material remains subject to its separate
  provenance and license policy.
- T4.2 candidate archives use standard CPack Archive generation and are
  complete through qualified Linux x86_64 static/shared TGZ packages. Windows
  x86_64 static/shared build, packaging, extraction, PE, and runtime behavior
  remain unqualified and move to a future Windows integration phase coordinated
  with Vulformer; portable CMake/CPack intent is not Windows qualification.
- Python is optional rather than a mandatory renderer or Vulformer runtime
  dependency; the native core targets hosted C++17 plus standard-library
  threading without Python or process support.
- One renderer API supports verified native execution and optional Python
  fallback.
- Templarity owns fallback dependency selection, application-private
  provisioning, availability, worker lifecycle, and restart. The host
  runtime supplies the private installation root. The host installer can
  supply a base interpreter under the Phase T5 policy.
- `AUTO` is the default installation mode; `REQUIRED` and `OFF` are explicit.
  Installation or maintenance may create a venv and invoke `pip`; runtime never
  installs, downloads, upgrades, or repairs dependencies.
- Production fallback uses Jinja2, MarkupSafe, and a Templarity worker module.
  Transformers remains development/reference-only unless a demonstrated
  semantic gap receives a new project-owner decision.
- Supported CPython minors and platforms are per-release qualification facts,
  not C ABI promises. Compatible patches are accepted within qualified minors,
  and Jinja2/MarkupSafe use broad behaviorally qualified ranges rather than
  patch equality. Linux kernel patch equality is not a fallback selector.
  Unsupported Python leaves native-only use available.
- Worker process and environment details are private implementation details;
  no global worker, `PATH` discovery, shared cross-application environment, or
  machine-wide daemon is part of the design.
- ABI v0.2 accepts a bounded generic Jinja template/bundle and ordered
  JSON-compatible context, not a fixed model-specific message structure.
- ABI v0.2 uses independent numeric API and ABI identities 2. Its
  definition-only public surface has exactly three opaque owning objects and
  nine `templarity_v0_2_` functions. T4.5.3 does not decide package/archive
  names, SONAME, SOVERSION, or a stable-ABI promise.
- Native admission/provenance governs native support evidence and dispatch;
  fallback does not perform runtime copyright, license, attribution, or
  provenance checks on a host-authorized template.
- The managed fallback root is trusted installer configuration. Runtime does
  not rehash the environment or validate SBOM/license evidence; compatibility
  handshake and self-test are not an independent security boundary against an
  application installer or repository writer.
- Native dispatch is fail-closed and initially authorized by exact raw
  template identity, render-input normalizer identity, authenticated processor
  identity or null, and renderer-derived capabilities.
- Raw and canonical hashes have different roles and are both retained.
- Model-specific native code, registry entries, fixed strings, and fixtures
  are distributed only for exact source files admitted by the permissive
  license allowlist and complete immutable provenance record in Section 7.4.
- The initial template-license allowlist is Apache-2.0. Llama 3.x and Gemma 3
  are explicitly excluded from official support, evidence acquisition,
  dedicated implementation, registry publication, and conformance claims.
- Phase T6 draws open-source model candidates from Vulformer's implemented
  scope. Eligibility and CHAT conformance are established for the exact
  release and feature before publishing support.
- The host authenticates sources and owns tokenization and inference.
- Template selection follows the requested compatibility profile inside the
  renderer.
- The retained v1 envelope is historical ABI v0.1 evidence. ABI v0.2 defines a
  generic bounded Jinja context in a new versioned contract.
- The v1 logical schema family uses JSON Schema Draft 2020-12 with closed
  objects and strict duplicate-key/UTF-8 processing outside JSON Schema.
- Template-visible arbitrary objects use unique ordered member pairs; ordinary
  envelope object order is not semantically observable.
- Template-visible v1 numbers are signed 64-bit canonical integers. Floating
  point, exponent, negative-zero, NaN, and infinite values are rejected.
- In historical ABI v0.1, compatibility profile and fallback policy remain
  typed outer-call fields; caller capability bits or names never authorize
  rendering. The ABI v0.2 request carries fallback policy directly and exposes
  no profile or capability field.
- Render-input normalizer identity is an explicit profile/name/version plus
  exact semantic-contract digest; empty string never represents none.
- Logical hard maxima, exact-fit/one-over behavior, and host-versus-renderer
  ownership are frozen independently of a host application.
- Caller input never supplies placeholder occurrence-order metadata, emitted
  literals, or output spans; those are renderer-produced annotations.
- Library-owned formatters with no authenticated template source are outside
  the initial API rather than being routed through ordinary Python fallback.
- Rendering completes before inference admission.
- Rendered-byte equality and final token-ID parity are both required.

## 18. Open decisions

- ABI v0.2 package/archive names and SONAME/SOVERSION. Its numeric API and ABI
  identities are independently frozen as 2; no ABI v0.1 package or shared-
  library identity is reserved for the new implementation.
- Windows installer technology and future-platform fallback packaging. The
  initial Linux x86_64 CPython/Jinja2/MarkupSafe support matrix and exact
  release-selection policy were resolved by T4.5.6.
- Formal stable-ABI and future-version compatibility policy after ABI v0.2 is
  implemented and qualified.
- Exact eligible model revisions, per-release feature sets and any additional
  native formatter priorities within the Phase T6 coverage roadmap.
- Authenticated processor semantic manifests beyond the generic identity and
  media-annotation contract frozen by T0.2.
- Worker sandbox and per-platform resource controls beyond the already decided
  application-private process boundary and bounded protocol.
- Registry signing and update policy.
- Whether canonicalization remains publication-only or later enters runtime.
- A future authenticated provider-mode request contract for library-owned
  formatters without template source, if Templarity ever supports them.

## 19. Supportability audit (2026-08-02)

This audit is a design input, not the final initial-support decision. It asks
whether representative official formatter variants can fit the boundary in
Sections 5 and 11. It does not authorize any raw hash for production dispatch.
No model weights were downloaded and no model inference was performed.

Section 7.4 now supplies the independent license-eligibility decision. The
Gemma 3 and Llama 3.x entries below are retained as a historical record of the
audit, but they are policy-excluded rather than evidence-gated candidates.

### 19.1 Method and evidence rules

The unit of study is an observable template or formatter variant, not a model
architecture. Dense and MoE repositories are listed separately even when they
currently carry byte-identical templates. Thinking, non-thinking, tools,
structured content, multimodal content, and library-owned formatting are split
when their inputs or output behavior differ.

For each accessible Hugging Face repository, the audit:

1. obtained the repository's immutable `sha` from the official Hugging Face
   model API;
2. fetched only the indicated small metadata or template file through
   `resolve/<sha>/<path>`;
3. decoded a JSON-held `chat_template` as JSON and hashed the resulting exact
   UTF-8 template bytes, or hashed a standalone `.jinja` file directly;
4. recorded `wc -c`-equivalent byte length and lowercase SHA-256; and
5. inspected the official template and the pinned official implementation
   source for selection, Jinja helpers, wrapper mutation, tokenization, and
   multimodal processing.

The raw hash is therefore the renderer-relevant hash from Section 7.1, not the
hash of the containing `tokenizer_config.json`. All source links below contain
an immutable revision. A gated file that returned HTTP 401 is recorded as
unavailable; no community mirror was used. Identical hashes below establish
only **candidate structural groups**. They are not verified canonical groups
without oracle output and error evidence.

The Transformers behavior reference is official source revision
[`b3a36037d3feb22e3f0174b3dd4248fcc0f0f722`](https://github.com/huggingface/transformers/tree/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722),
Apache-2.0. The principal reproducible sources are
[`chat_template_utils.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/utils/chat_template_utils.py)
(26,143 bytes, SHA-256
`3125114cf05646e7bc526ec30a6838da15bc9aa4591e42527e1012eaca3d276d`),
[`tokenization_utils_base.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/tokenization_utils_base.py)
(182,540 bytes, SHA-256
`97341112deb0fddb89aeba99289f30f75bdc126530e43e2544a673d0df826df3`),
and
[`processing_utils.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/processing_utils.py)
(118,640 bytes, SHA-256
`77386cb128481c3bc5bd330f6a6687d69822e9eacb8072d2f3c3fc930f426483`).
These hashes identify the audit evidence; they are not model-template raw
identities.

The classifications are:

- **A**: implementable natively with the current renderer contract;
- **B**: implementable natively with only a forward-compatible JSON schema or
  host-contract extension;
- **C**: an adapter to an existing official native implementation should be
  evaluated;
- **D**: retain the Python fallback for complete official behavior;
- **E**: insufficient official evidence to decide;
- **X**: explicitly excluded by project license policy; the audit record is
  retained, but no further source acquisition or support work is authorized;
  and
- **O**: outside the initial template-source API; a future authenticated
  formatter-provider mode would require a separate design.

### 19.2 Exact candidate inventory

`TC` means `tokenizer_config.json`; `CTJ` means standalone
`chat_template.jinja`; `CTJSON` means `chat_template.json`. All accessible
entries are single templates named here as `default`; none is a named template
map. The license is repository provenance, not a conclusion about whether a
template is separately copyrightable or an eligibility record under Section
7.4. Each candidate still requires exact file-level coverage and obligation
verification before Templarity retains source bytes or derived artifacts.

The first T1.2 attempt stopped at the v1 admission gate before fixture capture.
The public, ungated official repositories and immutable commit/tree pairs were
`mistralai/Mistral-7B-Instruct-v0.1` at
`ec5deb64f2c6e6fa90c1abf74a91d5c93a9669ca` /
`c76145aab07b7d7d48c0629ce91a0d9417272212`,
`mistralai/Mistral-7B-Instruct-v0.2` at
`63a8b081895390a26e140280378bc85ec8bce07a` /
`017a4d34ac79aabb5bd83822de4f9d8934c33c99`, and
`mistralai/Mixtral-8x7B-Instruct-v0.1` at
`eba92302a2861cdc0098cc54bc9f17cb2c47eb61` /
`ede5dcb5374426065937f21ec484831d45c03a89`. Their containers were equal
(2,103 bytes, SHA-256
`475361439e5c012de9dffdedc416a66a50f1a29f7aa80b375ba014fb13d6bb8a`),
as were the decoded templates (1,058 bytes, raw SHA-256
`796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596`).
Each complete tree lacked a root `LICENSE` and root `NOTICE` candidate, while
the exact immutable model card declared `license: apache-2.0`. No artifact was
retained from that stopped attempt. T1.2 subsequently recorded the project
owner's exact-revision human coverage, conflict, per-file, attribution, and
admission decisions in three v2 records. Each record passed the admission tool
before its source evidence was retained. The admitted sources then produced a
27-case AST-derived matrix per repository: seventeen complete T0.2 successful
results and ten structured reference errors. Each case embeds a complete
frozen T0.2 request plus outer profile/fallback context; each success embeds a
complete frozen T0.2 result. The matrix covers continuation behavior and
missing/null/empty template-visible values in addition to all output and
explicit-error branches. A separate development-only tokenizer contract makes
clear that fixture correlation does not authenticate a complete tokenizer
asset or behavior. The common raw identity produced byte-identical outcomes over
that exercised scope. No weights, tokenizer assets, token IDs, inference,
runtime implementation, registry entry, or broader license-policy decision
was added.

| Exact official repository and observable variant | Immutable revision and source | Storage / owner | UTF-8 bytes | Renderer raw SHA-256 | License | Class |
|---|---|---|---:|---|---|:---:|
| `Qwen/Qwen3-8B`, dense hybrid thinking | [`b968826d.../tokenizer_config.json`](https://huggingface.co/Qwen/Qwen3-8B/blob/b968826d9c46dd6066d109eabc6255188de91218/tokenizer_config.json) | TC inline / tokenizer | 4,168 | `a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8` | Apache-2.0 | B |
| `Qwen/Qwen3-30B-A3B`, MoE hybrid thinking | [`ad44e777.../tokenizer_config.json`](https://huggingface.co/Qwen/Qwen3-30B-A3B/blob/ad44e777bcd18fa416d9da3bd8f70d33ebb85d39/tokenizer_config.json) | TC inline / tokenizer | 4,168 | `a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8` | Apache-2.0 | B |
| `Qwen/Qwen3-4B-Instruct-2507`, dense non-thinking | [`cdbee75f.../tokenizer_config.json`](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/tokenizer_config.json) | TC inline / tokenizer | 2,630 | `64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326` | Apache-2.0 | B |
| `Qwen/Qwen3-30B-A3B-Instruct-2507`, MoE non-thinking | [`0d7cf239.../tokenizer_config.json`](https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507/blob/0d7cf23991f47feeb3a57ecb4c9cee8ea4a17bfe/tokenizer_config.json) | TC inline / tokenizer | 2,630 | `64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326` | Apache-2.0 | B |
| `Qwen/Qwen3-4B-Thinking-2507`, dense forced-thinking | [`768f209d.../tokenizer_config.json`](https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507/blob/768f209d9ea81521153ed38c47d515654e938aea/tokenizer_config.json) | TC inline / tokenizer | 4,049 | `3802169b2a02b81e6adb7ab4f64f91ff02db753c8c3a64a01c35192d3a61d8d7` | Apache-2.0 | B |
| `Qwen/Qwen3-30B-A3B-Thinking-2507`, MoE forced-thinking | [`144afc2f.../tokenizer_config.json`](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507/blob/144afc2f379b542fdd4e85a1fcd5e1f79112d95d/tokenizer_config.json) | TC inline / tokenizer | 4,049 | `3802169b2a02b81e6adb7ab4f64f91ff02db753c8c3a64a01c35192d3a61d8d7` | Apache-2.0 | B |
| `google/gemma-3-270m-it`, text-only | [`ac82b4e8.../chat_template.jinja`](https://huggingface.co/google/gemma-3-270m-it/blob/ac82b4e820549b854eebf28ce6dedaf9fdfa17b3/chat_template.jinja) | CTJ / tokenizer; gated HTTP 401 | unavailable | unavailable | Gemma | X |
| `google/gemma-3-4b-it`, image-text | [`093f9f38.../chat_template.json`](https://huggingface.co/google/gemma-3-4b-it/blob/093f9f388b31de276ce2de164bdc2081324b9767/chat_template.json) | CTJSON / processor; gated HTTP 401 | unavailable | unavailable | Gemma | X |
| `google/gemma-4-12B-it`, dense instruction | [`707f0a3b.../chat_template.jinja`](https://huggingface.co/google/gemma-4-12B-it/blob/707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7/chat_template.jinja) | CTJ / processor | 18,683 | `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` | Apache-2.0 | B |
| `google/gemma-4-31B-it`, dense instruction | [`842da379.../chat_template.jinja`](https://huggingface.co/google/gemma-4-31B-it/blob/842da3794eaa0b77d5f08bae87a17459d91ff475/chat_template.jinja) | CTJ / processor | 18,683 | `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` | Apache-2.0 | B |
| `google/gemma-4-26B-A4B-it`, MoE instruction | [`4d7ae498.../chat_template.jinja`](https://huggingface.co/google/gemma-4-26B-A4B-it/blob/4d7ae4984b7db7de8f8457170b3f1a419ee76d52/chat_template.jinja) | CTJ / processor | 18,683 | `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` | Apache-2.0 | B |
| `google/gemma-4-E2B-it`, MoE instruction | [`3e22461f.../chat_template.jinja`](https://huggingface.co/google/gemma-4-E2B-it/blob/3e22461f65e89153144f8adb70e3b8c2cc9845a7/chat_template.jinja) | CTJ / processor | 18,569 | `0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5` | Apache-2.0 | B |
| `google/gemma-4-E4B-it`, MoE instruction | [`ee0ef602.../chat_template.jinja`](https://huggingface.co/google/gemma-4-E4B-it/blob/ee0ef6023621cff504d758262d4e04895a5af4a2/chat_template.jinja) | CTJ / processor | 18,569 | `0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5` | Apache-2.0 | B |
| `meta-llama/Llama-3.1-8B-Instruct`, text/tools | [`0e9e39f2.../tokenizer_config.json`](https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct/blob/0e9e39f249a16976918f6564b8830bc894c89659/tokenizer_config.json) | TC / tokenizer; gated HTTP 401 | unavailable | unavailable | Llama 3.1 | X |
| `meta-llama/Llama-3.2-3B-Instruct`, text | [`0cb88a4f.../tokenizer_config.json`](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct/blob/0cb88a4f764b7a12671c53f0838cd831a0843b95/tokenizer_config.json) | TC / tokenizer; gated HTTP 401 | unavailable | unavailable | Llama 3.2 | X |
| `meta-llama/Llama-3.2-11B-Vision-Instruct`, image-text | [`9eb2daaa.../chat_template.json`](https://huggingface.co/meta-llama/Llama-3.2-11B-Vision-Instruct/blob/9eb2daaa8597bf192a8b0e73f848f3a102794df5/chat_template.json) | CTJSON / processor; gated HTTP 401 | unavailable | unavailable | Llama 3.2 | X |
| `meta-llama/Llama-3.3-70B-Instruct`, text/tools | [`6f6073b4.../tokenizer_config.json`](https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct/blob/6f6073b423013f6a7d4d9f39144961bfbfbc386b/tokenizer_config.json) | TC / tokenizer; gated HTTP 401 | unavailable | unavailable | Llama 3.3 | X |
| `mistralai/Mistral-7B-Instruct-v0.1`, legacy text | [`ec5deb64.../tokenizer_config.json`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.1/blob/ec5deb64f2c6e6fa90c1abf74a91d5c93a9669ca/tokenizer_config.json) | TC inline / tokenizer | 1,058 | `796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596` | Apache-2.0 | A |
| `mistralai/Mistral-7B-Instruct-v0.2`, legacy text | [`63a8b081.../tokenizer_config.json`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.2/blob/63a8b081895390a26e140280378bc85ec8bce07a/tokenizer_config.json) | TC inline / tokenizer | 1,058 | `796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596` | Apache-2.0 | A |
| `mistralai/Mixtral-8x7B-Instruct-v0.1`, legacy MoE text | [`eba92302.../tokenizer_config.json`](https://huggingface.co/mistralai/Mixtral-8x7B-Instruct-v0.1/blob/eba92302a2861cdc0098cc54bc9f17cb2c47eb61/tokenizer_config.json) | TC inline / tokenizer | 1,058 | `796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596` | Apache-2.0 | A |
| `mistralai/Mistral-7B-Instruct-v0.3`, tools | [`c170c708.../tokenizer_config.json`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3/blob/c170c708c41dac9275d15a8fff4eca08d52bab71/tokenizer_config.json) | TC inline / tokenizer | 3,959 | `e16746b40344d6c5b5265988e0328a0bf7277be86f1c335156eae07e29c82826` | Apache-2.0 | B |
| `mistralai/Mixtral-8x22B-Instruct-v0.1`, MoE tools | [`cc88a6cc.../tokenizer_config.json`](https://huggingface.co/mistralai/Mixtral-8x22B-Instruct-v0.1/blob/cc88a6cc19fbd17d9f1c0ee0b0d70a748dce698d/tokenizer_config.json) | TC inline / tokenizer | 3,959 | `e16746b40344d6c5b5265988e0328a0bf7277be86f1c335156eae07e29c82826` | Apache-2.0 | B |
| `mistralai/Mistral-Nemo-Instruct-2407`, Tekken tools | [`04d8a905.../tokenizer_config.json`](https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407/blob/04d8a90549d23fc6bd7f642064003592df51e9b3/tokenizer_config.json) | TC inline / tokenizer | 3,945 | `e4676cb56dffea7782fd3e2b577cfaf1e123537e6ef49b3ec7caa6c095c62272` | Apache-2.0 | B |
| `mistralai/Mistral-Small-3.2-24B-Instruct-2506`, image/tools, official-library owned | [`95a6d26c...`](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506/tree/95a6d26c4bfb886c58daf9d3f7332c857cb27b43) has `tekken.json` but no TC/CTJ/CTJSON | `mistral-common`, no raw Jinja identity | n/a | n/a | Apache-2.0 | O |
| `openai/gpt-oss-20b`, HF Harmony Jinja | [`6cee5e81.../chat_template.jinja`](https://huggingface.co/openai/gpt-oss-20b/blob/6cee5e81ee83917806bbde320786a8fb61efebee/chat_template.jinja) | CTJ / tokenizer | 16,738 | `a4c9919cbbd4acdd51ccffe22da049264b1b73e59055fa58811a99efbd7c8146` | Apache-2.0 | C |
| `openai/gpt-oss-120b`, HF Harmony Jinja | [`b5c939de.../chat_template.jinja`](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/chat_template.jinja) | CTJ / tokenizer | 16,738 | `a4c9919cbbd4acdd51ccffe22da049264b1b73e59055fa58811a99efbd7c8146` | Apache-2.0 | C |

The Gemma 4 `-it-assistant` repositories were checked but are auxiliary
assistant/draft model packages, not independent instruction prompt variants:
for example
[`google/gemma-4-12B-it-assistant@364bd03c...`](https://huggingface.co/google/gemma-4-12B-it-assistant/tree/364bd03c9952e5b7da73665ee30c9eccfc408345)
has no chat-template file or `chat_template` member. It must inherit the
authenticated target model's template and must never be used as a new raw
identity. This is why these packages are not candidate rows.
Quantized/QAT/GGUF repackaging repositories were likewise not treated as new
formatter variants where the publisher provides no distinct prompt contract;
the five core `-it` repositories above cover the currently published Gemma 4
dense/MoE instruction formatter sources without multiplying weight-format
variants.

### 19.3 Template selection and profile dependence

All accessible candidate templates above are single templates. Current
Transformers tokenizer selection at the pinned revision nevertheless supports
a template dictionary: an explicit name wins; otherwise non-null `tools`
selects `tool_use` when present, then `default`, otherwise selection fails.
Processor selection differs: it chooses `default` when present and does not
implicitly choose `tool_use`. This difference is compatibility-profile data,
not a host choice. Standalone CTJ/CTJSON loading and tokenizer-owned versus
processor-owned precedence must also be frozen with the first profile.

`render_jinja_template()` converts callable tools to JSON schema, validates
that documents are dictionaries, deep-copies and marks the final field for
`continue_final_message`, renders, then removes the marker and following
suffix. `continue_final_message` is mutually exclusive with
`add_generation_prompt`; a string selects a field such as
`reasoning_content`. Native formatters must reproduce these wrapper errors,
not only Jinja output. Production request JSON accepts tool schemas only; it
does not accept executable callables.

At the pinned revision the sandbox is Jinja2 >= 3.1
`ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True)` with
loop-control and generation-tracking extensions. Transformers overrides
`tojson` with `json.dumps(ensure_ascii=False, indent=..., separators=...,
sort_keys=...)`, supplies `raise_exception`, and supplies environment-dependent
`strftime_now`. Normal Jinja `Undefined` behavior remains observable: some
missing lookups stringify falsey or empty while arithmetic, concatenation, or
an explicit `raise_exception` can fail. Malformed input behavior must therefore
be fixture-qualified per raw identity.

### 19.4 Per-variant findings

#### Qwen 3 dense and MoE

The six exact repositories form three candidate structural groups, each with
the same raw bytes across the sampled dense/MoE pair. Architecture does not
affect rendering in this evidence.

- The hybrid template accepts `system`, `user`, `assistant`, and `tool`; string
  content; `tools`; assistant `tool_calls`; tool results; assistant
  `reasoning_content`; `add_generation_prompt`; and `enable_thinking`. It can
  recover reasoning from `<think>...</think>` embedded in assistant content.
- Instruct-2507 removes reasoning and `enable_thinking` branches but retains
  tools, calls, and results. Thinking-2507 always opens `<think>` at the
  generation prompt and retains reasoning-history handling.
- None accepts general structured content: non-string content becomes empty.
  `developer`, documents, and media are not special roles or inputs.
- The Jinja surface is bounded: loops, reverse slices, assignment, conditionals,
  `namespace` mutation, `defined`/`false`/`string` tests, `length` and `tojson`,
  and string `split`/`strip`/prefix/suffix methods. There is no
  `raise_exception` or `strftime_now`.

Class B is based on complete behavior, not template complexity: the existing
envelope needs typed reasoning, tool-call, and tool-result fields plus the
`enable_thinking` option. After those additions, parameterized native
formatters are plausible. No Python-only processing was found.

#### Gemma 3 text and multimodal

The official API exposed immutable revisions and exact paths, but anonymous
access to both template sources returned HTTP 401. Official Transformers
[`processing_gemma3.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/models/gemma3/processing_gemma3.py)
(7,212 bytes, SHA-256
`fc8f0e56849b46194c57613f51f5ae3da9c40b9d4ce02aef336c5d68cc9dbd0a`)
shows that image fetching, pan-and-scan crop-dependent text mutation, image
placeholder expansion, tokenization, and tensor creation occur after Jinja
when tokenization is requested. That supports the architectural boundary, but
it cannot establish exact render-only behavior, hashes, roles, or errors.
Both variants are now Class X under Section 7.4. The recorded evidence remains
useful to the architectural boundary, but Templarity will not retrieve the
gated templates, infer one variant from the other, or pursue implementation,
registry, fixture, fallback-qualification, or conformance work for Gemma 3.

#### Gemma 4 dense and MoE

All currently published `-it` sizes were checked. There are two raw identities:
12B/31B/26B-A4B share one, while E2B/E4B share another. The 114-byte difference
changes observable whitespace and the non-thinking generation prompt, so these
are only two candidate structural groups, not one canonical group.

Both templates support `system` and `developer` as an initial instruction,
`user`, `assistant`/model, `tool`, string or structured content, function
declarations, calls and results, `reasoning`/`reasoning_content`,
`enable_thinking`, `preserve_thinking`, `add_generation_prompt`, and
image/image_url, video, audio/input_audio blocks. Documents are not consumed.
The template emits literal `<|image|>`, `<|video|>`, or `<|audio|>` once per
content block. Tool-call arguments must already be mappings; a string produces
`raise_exception`.

Its bounded but broad Jinja surface includes macros and assignment blocks,
`namespace` mutation, range and forward scans, mapping/sequence/string/boolean/
none/defined tests, `default`, `dictsort`, `length`, `list`, `map`, `trim`, and
`upper`, plus recursive macro formatting. It uses `raise_exception`, not
`tojson` or time. This is implementable as a purpose-built formatter; it does
not imply implementing general Jinja.

Official
[`processing_gemma4.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/models/gemma4/processing_gemma4.py)
(13,912 bytes, SHA-256
`504d0edc6477731f825efb9bc077e0c99d9ae5cadc94f574bdee094f310d45eb`)
performs media-dependent replacement after rendering. Image and video soft
token counts depend on processed dimensions/metadata; audio count depends on
the feature mask after convolution arithmetic. Pixel, video, and audio feature
construction is processor/model work. The 12B repository selects the distinct
official
[`processing_gemma4_unified.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/models/gemma4_unified/processing_gemma4_unified.py)
(14,528 bytes, SHA-256
`8f63d7c0328b81d171ae304e326b92c7c9d415dd9c19574a3ba6cf5977a2b91d`),
so a shared raw template does not imply a shared host processor contract. The
tokenizer config also carries a response parser contract for thinking and tool
calls. Response parsing is not prompt rendering and remains outside this
renderer, but a host must retain that authenticated contract.

Class B therefore requires structured content and placeholder annotations, not
media I/O or tensor construction. Template length and multimodality are not
fallback reasons.

#### Llama 3.x text, tools, and vision

The four official Meta repositories are gated, and every exact template file
request returned HTTP 401. The public model API establishes revisions, paths,
ownership, and licenses but not the source bytes. Official Transformers
[`processing_mllama.py`](https://github.com/huggingface/transformers/blob/b3a36037d3feb22e3f0174b3dd4248fcc0f0f722/src/transformers/models/mllama/processing_mllama.py)
(14,454 bytes, SHA-256
`7881aad106405f2f63ad2e17895c68cdf78f6ebffa0cc5d587c855de4ca0b50b`)
confirms that vision tile processing and cross-attention-mask construction are
post-render host/processor work. It does not prove the gated templates'
render-only contract. All four are now Class X under Section 7.4. The historical
processor finding remains an architectural input, but Templarity will not
retrieve the gated templates, borrow a community copy, assume cross-version
equivalence, or pursue implementation, registry, fixture,
fallback-qualification, or conformance work for Llama 3.x.

#### Mistral and Mixtral instruct variants

The legacy 1,058-byte identity supports one optional initial system string and
alternating user/assistant strings, emits BOS and EOS itself, and explicitly
raises on invalid alternation or roles. It ignores `add_generation_prompt` and
has no tools, structured content, reasoning, documents, or media. This compact
surface is Class A and is a strong first-native candidate.

The v0.3/Mixtral-8x22 and Nemo identities add schemas, assistant tool calls,
`tool`/`tool_results`, nine-character call-ID validation, `namespace`,
`selectattr`, `tojson`, and mapping/string conversion. Whitespace differs
between v0.3 and Nemo. Complete behavior is Class B because the envelope needs
typed calls/results and must preserve JSON member order where the template
iterates `.items()`. `add_generation_prompt` remains unused.

Modern Mistral Small 3.2 publishes no HF Jinja source and directs formatting
through official `mistral-common`, where normalization, validation, media, and
tokenization are coupled. The official Python source reference is
[`mistral-common@693adfb4...`](https://github.com/mistralai/mistral-common/tree/693adfb43bcb4d91d0ecf6d9a96a67f3d7723795),
Apache-2.0; relevant files include
[`instruct.py`](https://github.com/mistralai/mistral-common/blob/693adfb43bcb4d91d0ecf6d9a96a67f3d7723795/src/mistral_common/tokens/tokenizers/instruct.py)
(57,169 bytes, SHA-256
`7e9577814818f27fb4b85cd7b99f93e2191747f2952afe29f106426e2f9bc766`)
and
[`normalize.py`](https://github.com/mistralai/mistral-common/blob/693adfb43bcb4d91d0ecf6d9a96a67f3d7723795/src/mistral_common/protocol/instruct/normalize.py)
(27,263 bytes, SHA-256
`b35c14809c289b68b08c70e9db54f5d808907b9c50cc005cf777c53659a5c39c`).
Because the initial API requires authenticated template source and authorizes
dispatch by its renderer-computed raw identity, this complete library-owned
variant is Class O. The ordinary Python/Jinja fallback cannot express it and
must not synthesize a source or overload a compatibility profile to do so. Its
official Jinja generator is useful future evidence, but generated structural
similarity cannot authorize a native entry without an authenticated model-side
raw identity and parity fixtures. Direct support would require a separately
designed provider request carrying an authenticated
`formatter_provider_identity`, with its own dispatch, versioning, capability,
and result contracts.

#### GPT-OSS and Harmony

The two HF repositories share one Jinja identity. The template supports a
generated system message, an initial system/developer instruction, user and
assistant messages, analysis/commentary/final channels, function tools,
built-in browser/Python tools, calls and results, `reasoning_effort`,
`model_identity`, `add_generation_prompt`, and conversation-of-thought
retention rules. It uses macros, `namespace`, mapping/iterable/string/none/
defined tests, `join`, `length`, `tojson`, `raise_exception`, and
`strftime_now("%Y-%m-%d")`. The last helper makes output environment-dependent
unless the compatibility profile supplies an explicit date or freezes an
equivalent clock contract.

OpenAI's official
[`harmony@abd677f7...`](https://github.com/openai/harmony/tree/abd677f7ac962629c808197caa1feb9e3e95d2b0)
is Apache-2.0 and implements rendering and response parsing primarily in Rust.
Its relevant exact sources are
[`src/chat.rs`](https://github.com/openai/harmony/blob/abd677f7ac962629c808197caa1feb9e3e95d2b0/src/chat.rs)
(17,376 bytes, SHA-256
`f265e41650cef6bee887e7f21b52a73f92dbcc34b1e2c4150606fd537a7fdc8a`)
and
[`src/encoding.rs`](https://github.com/openai/harmony/blob/abd677f7ac962629c808197caa1feb9e3e95d2b0/src/encoding.rs)
(66,027 bytes, SHA-256
`788675d601fe782e0c9aa7b1111166498a3ab380ca885b7d164e27f7438184ed`).
Harmony renders directly to tokens with its own tiktoken encoding and parses
completion tokens; the HF Jinja path renders UTF-8 and lets the HF tokenizer
run afterward. Canonical equivalence between these paths is **not** asserted.

Class C means first evaluate a version-pinned Rust adapter, not automatically
rewrite Harmony in C++. The current official API's token-returning boundary is
not directly admissible in the production renderer. A development-only
qualification adapter may render tokens, decode them, and compare those bytes
and IDs with HF Jinja plus the host tokenizer, but it cannot authorize a
production backend. Production reuse requires an official or jointly audited
UTF-8 formatting surface that leaves tokenizer selection and token IDs with the
host. Otherwise use a raw-identity-qualified HF formatter or the HF Jinja
Python fallback; do not extend the stable renderer API to return tokens merely
to accommodate Harmony.

### 19.5 Render-only multimodal responsibility split

The exact equivalence target for this project is the formatted string from
`apply_chat_template(..., tokenize=False)`, including processor-side message
normalization that occurs before Jinja. At the pinned Transformers revision,
processor rendering normalizes OpenAI-style `image_url` blocks to HF-style
`image` blocks even when `tokenize=False`. It does **not** load the referenced
media in that mode.

That normalization is part of dispatch identity, not an implicit consequence
of `raw_hash`. The request carries an authenticated
`render_input_normalizer_identity`; the registry binds the identity to exact
normalization semantics, and the successful result reports the identity
actually applied. Profiles with no pre-Jinja normalization use an explicit
non-empty `none` identity bound to the exact profile and semantic-file digest.
This is required because Gemma 4 demonstrates
that one raw template can be paired with distinct official processor
implementations. A raw hash match with a missing or different normalizer
identity fails closed.

| Stage | Renderer | Host tokenizer/processor | Media subsystem / model |
|---|---|---|---|
| Validate roles, structured blocks, media kind and opaque identifier/annotation | yes | may revalidate | no |
| Normalize `image_url` block shape when required by profile | yes | no | no |
| Jinja emission of one authenticated literal placeholder per block | yes | no | no |
| Open file, URL, base64 payload, or audio/video stream | never | processor only when requested | loader |
| Determine crops, resized dimensions, frames, duration, or feature-mask length | no | yes | media processors |
| Expand one annotation into dynamic soft-token placeholders | no | yes, under returned contract | no |
| Tokenize UTF-8 and validate special-token atomicity/count | no | yes | no |
| Construct pixel/audio/video tensors, masks, or model inputs | no | yes | processor/model |
| Parse generated reasoning/tool responses | no | host/application | optional official parser |

`load_audio_from_video=True` is especially outside render-only equivalence: with
`tokenize=True`, Transformers loads audio and mutates the message by appending
an audio block before Jinja. A host requesting that behavior must do the
mutation before calling this renderer or use a host integration profile that
defines the derived block. The renderer never opens the video.

### 19.6 Forward structured-content schema

The v1 schema freezes an extensible discriminated content model now, even if
T2 initially enables only string content. A representative shape is:

```json
{
  "schema": "templarity.render-request.v1",
  "template": {
    "owner": "processor",
    "bundle": {
      "kind": "single",
      "source": "{% for message in messages %}...{% endfor %}"
    },
    "selection": {"mode": "profile_default"}
  },
  "render_input_normalizer_identity": "urn:templarity:normalizer:hft-b3a36037:processor-openai-image-url:v1:sha256:c1f415d46ee0a5f913e246a15b61888f53185a2882cd731140d60a0434538a9f",
  "processor_identity": "urn:templarity:processor:sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
  "messages": [
    {
      "role": "assistant",
      "content": [{"type": "text", "text": "done"}],
      "reasoning": {
        "source": "reasoning_content",
        "state": "value",
        "content": "internal"
      },
      "tool_calls": [
        {
          "id": "abc123xyz",
          "type": "function",
          "function": {
            "name": "lookup",
            "arguments": {
              "representation": "object",
              "value": {
                "kind": "object",
                "members": [{"name": "q", "value": "x"}]
              }
            }
          }
        }
      ]
    },
    {
      "role": "tool",
      "tool_call_id": "abc123xyz",
      "name": "lookup",
      "content": [{"type": "text", "text": "result"}]
    },
    {
      "role": "user",
      "content": [
        {"type": "text", "text": "describe"},
        {
          "type": "media",
          "media_kind": "image",
          "media_id": "mid:image-0",
          "source_shape": "image_url",
          "metadata": {
            "kind": "object",
            "members": [
              {"name": "width", "value": null},
              {"name": "height", "value": null}
            ]
          }
        }
      ]
    }
  ],
  "documents": [],
  "special_tokens": [],
  "tokenizer_identity": "urn:templarity:tokenizer:sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "options": {
    "add_generation_prompt": true,
    "enable_thinking": false,
    "preserve_thinking": false,
    "reasoning_effort": "medium",
    "model_identity": "urn:templarity:model:sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "current_date": "2026-08-02",
    "builtin_tools": []
  }
}
```

T0.2 freezes these distinctions in
[`REQUEST_RESULT_CONTRACT.md`](REQUEST_RESULT_CONTRACT.md). Absent, explicit
source-qualified null, empty string, and empty list remain distinct. Every
template-visible arbitrary object uses ordered unique member pairs, and its
numbers are signed 64-bit integers. Duplicate JSON keys and unknown blocks fail
before capability gating. `media_id` is opaque declarative host data, never
permission to inspect media.

The request never contains placeholder occurrence, literal, or output-span
fields. Those values are determined only after normalization and rendering and
appear in the result annotation below. A request that attempts to assert them
is rejected as an unknown field under v1 rather than compared or trusted.

### 19.7 Media placeholder and host-processor contract

For each rendered media occurrence, the result's tokenization contract adds an
ordered annotation with:

- message and content-block index, opaque `media_id`, and media kind;
- exact literal emitted by the template and its UTF-8 output span;
- whether the literal must be an atomic tokenizer token;
- expansion owner and pinned processor/tokenizer identity;
- required authenticated metadata and whether counts are fixed or dynamic;
- a profile-defined count-validation rule; and
- a statement that the host must preserve occurrence order and reject
  missing, extra, or mismatched media.

T0.2 further freezes original pre-normalization request indices, half-open
UTF-8 byte spans, non-overlap and exact-literal checks, authenticated processor
and tokenizer identities, constant host expansion ownership, and fixed versus
dynamic count contracts. The machine-readable shape is
`templarity.tokenization-contract.v1`.

The renderer does not return expanded placeholder text because that value can
depend on decoded media. The host processor returns the expanded text/token
IDs and media tensors together and verifies their counts. Final integration
fixtures compare Jinja bytes before expansion, annotation order, expanded token
IDs, and complete final model inputs as separate assertions.

### 19.8 Formatter capability gating and reuse policy

Native registry entries need logical capabilities finer than family names:

```text
StringContent NullContent StructuredContent System Developer
GenerationPrompt ContinueFinalMessage
ThinkingInput ThinkingOption ReasoningEffort ModelIdentity
ToolDefinitions ToolCalls ToolResults Documents
ImagePlaceholder VideoPlaceholder AudioPlaceholder
EnvironmentDate OrderedObjectObservation ResponseContract
BuiltInTools
```

Dispatch first matches profile, renderer-computed raw hash, authenticated
render-input normalizer identity, authenticated processor identity or null,
renderer-derived required capabilities, and registry semantic version, then
proves that every input field and option is within the entry's supported set.
T0.2 freezes these 22 logical names and their presence-sensitive derivation;
T0.3 maps them to public bits. Caller-supplied
names or bits never authorize a formatter.
An unused-but-supplied value is rejected unless the pinned profile and entry
explicitly verify ignore semantics. `media_id`, structured blocks, or a tools
array never cause a text-only raw identity to be upgraded by similarity.

Official implementation reuse follows this order:

1. Apply Section 7.4 first, then prefer a small verified native formatter for
   an eligible raw identity with complete rendered-byte and error fixtures.
2. For an official native implementation such as Harmony Rust, evaluate a
   pinned adapter and license/ABI/update surface before reimplementation.
3. Preserve the UTF-8 plus host-tokenization boundary. A token-producing
   official API may be used for development qualification, but a production
   adapter must expose formatting without making the renderer select a
   tokenizer or own token IDs, and must report its implementation identity.
4. Use the pinned Transformers/Jinja worker for unknown or unqualified raw
   identities. Never translate community formatter code into a registry entry.
5. Keep library-owned formatters without authenticated template source outside
   the initial API. Supporting one later requires a distinct provider mode
   keyed by an authenticated `formatter_provider_identity`; it is not an
   ordinary Python/Jinja fallback or a synthetic raw-template match.

### 19.9 Recommended implementation tiers

These are candidate tiers, not a final support commitment.

The inventory totals are A=3, B=14, C=2, D=0, E=0, X=6, and O=1 exact
repository variants. Counts describe this bounded audit only; they are not
product support counts. A, B, or C classification is necessary but not
sufficient: Section 7.4 license admission still precedes every implementation
or distribution decision.

- **Tier 1 candidate:** the 1,058-byte Mistral/Mixtral legacy identity. It is
  Class A, has explicit role errors, a small surface, and three official raw
  repositories for differential evidence.
- **Tier 2 candidates:** Qwen 3 Instruct-2507, Qwen hybrid/thinking, and
  Mistral v0.3/Nemo after the common tool/reasoning schema is frozen. Their
  accessible official sources make them suitable Class B native formatters.
- **Tier 3 candidate:** Gemma 4 after structured content, ordered tool schemas,
  placeholder annotations, and processor-contract fixtures exist. Its size is
  not a reason to defer it to Python.
- **Adapter track:** GPT-OSS/Harmony, in parallel with an HF-Jinja oracle.
- **Out-of-scope API track:** modern library-owned Mistral Small remains
  unsupported by the initial template-source API.
- **Policy-excluded:** Gemma 3 and Llama 3.x are Class X. They are not an
  evidence backlog, future support tier, or ordinary fallback qualification
  target.

### 19.10 Concrete impact on T0-T6

- **T0:** T0.1 pinned exact Transformers/Python/Jinja identities and qualified
  tokenizer/processor selection. T0.2 froze logical structured content,
  source-qualified reasoning, tools, media annotations, ordered objects,
  explicit date, capability names/derivation, authenticated normalizer
  and processor identities, request/result correlation, bounds, and ownership.
  T0.3 froze errors/status, fallback states, capability bits, lifetime, limits,
  the candidate C ABI, and the managed-worker handshake/IPC contracts.
- **T1:** gate acquisition and fixture capture on the Section 7.4 allowlist;
  use the versioned in-tree or qualifying immutable model-card evidence route;
  record publisher authority, immutable revision/tree/path/byte count/raw hash,
  human coverage/conflict/per-file decisions, license, attribution, and notice
  obligations; T1.2 retained the exact Mistral legacy request/result and error
  fixtures; T1.3 retained parser-bound AST-surface reports, versioned
  raw/canonical identities, and a same-raw candidate group without granting
  runtime authority; T1.4 retained one inspectable development-only candidate
  with three provenance members and a four-observation offline reproducibility
  report, still without native, accepted-registry, or dispatch authority;
  generate fixtures for errors, undefined
  values, JSON ordering, time, and render-only processor normalization. Label
  hash-sharing sets as candidate structural groups until oracle proof exists.
- **T2:** start with the Tier 1 candidate, then parameterized Qwen and Mistral
  Class B candidates. Native dispatch remains exact-raw,
  exact-input-normalizer, exact-processor-or-null, capability-gated, and
  fail-closed. Do not acquire or add Gemma 3 or Llama 3.x source, identities,
  constants, formatters, or fixtures.
- **T3:** support profile-pinned Transformers/Jinja worker mode and pass an
  explicit date for deterministic GPT-OSS fallback. Do not add
  `mistral-common`; it has no template-source identity representable by the
  initial request contract. Mechanically rendering a caller-supplied unknown
  template does not qualify or advertise support for its model family.
- **T4:** keep Harmony adapter artifacts optional and separately versioned;
  publish their Rust/license/SBOM identity and verify that native-only packages
  without the adapter or Python still work. Package only allowlisted template
  material and carry all recorded attribution and `NOTICE` obligations.
- **T5:** Vulformer supplies authenticated template, render-input normalizer,
  processor, tokenizer, and media identities; performs media loading and
  expansion; consumes placeholder annotations; retains response-parser
  metadata; and proves final token-ID parity. No Vulformer change is made by
  this audit.
- **T6:** qualify Gemma 4 structured tools and image/video/audio occurrence
  rendering before host expansion; keep Gemma 3 and Llama 3.x excluded unless
  Section 7.4 is explicitly changed first; consider documents and response
  parsing as separate capabilities, with response parsing remaining outside
  the renderer unless a future design explicitly changes that non-goal.

### 19.11 Unresolved evidence and open decisions

- Gemma 3 and Llama 3.x exact template bytes, hashes, and render-only errors
  remain unknown in this historical audit. This is no longer an evidence task:
  Section 7.4 classifies both families as X and prohibits gated-source
  acquisition and model-specific support work unless the policy is explicitly
  changed first.
- T0.1 subsequently froze the audit source as profile
  `hf-transformers-b3a36037-cpython314-jinja316-v1`; exact environment and
  behavior evidence is in
  [`REFERENCE_PROFILE_QUALIFICATION.md`](REFERENCE_PROFILE_QUALIFICATION.md).
- T1.2 established for the Mistral legacy raw identity that enabled
  content-field continuation removes the final EOS suffix, while disabled and
  null continuation match ordinary rendering across all three exact revisions.
  This result is limited to the retained raw identity and exercised fixtures.
- Gemma 4's two hashes, the three Qwen hash pairs, the Mistral v0.3 pair, and
  the GPT-OSS pair are only candidate structural groups pending exact output
  and error parity. T1.3 records the Mistral legacy triple as a same-raw group
  with exact parity evidence for only the retained T1.2 27-case plan; its
  canonical and AST identities do not broaden that exercised scope.
- Harmony HF-Jinja versus Rust equivalence, deterministic current-date
  injection, lossless token decode/re-tokenize behavior, error mapping, and
  response parser ownership remain adapter blockers.
- Modern `mistral-common` model-version selection and any generated Jinja/raw
  identity binding need a dedicated audit before a native candidate exists.
  Any direct library-owned path additionally requires a separately reviewed
  authenticated `formatter_provider_identity` mode; it is not part of T0-T6.
- T0.2 resolved template-visible object order universally through explicit
  unique ordered member pairs and froze renderer-side pre-expansion placeholder
  spans. Authenticated processor semantic manifests for future processors,
  behavior after host-owned dynamic expansion, and final model-input fixture
  format remain later host-integration evidence decisions.

The audit finds no reason to expand the renderer's fundamental responsibility:
it can remain a bounded UTF-8 renderer that never tokenizes, opens media, builds
tensors, or performs inference. This draft now incorporates the required
request/result schema and host-contract changes. An optional official
native-adapter backend remains admissible only when it preserves the same UTF-8
and host-tokenization boundary internally as well as externally.
