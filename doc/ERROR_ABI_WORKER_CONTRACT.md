# Templarity Error, ABI, and Managed-Worker Contract v1

## Status and authority

This is the normative T0.3 contract. The words **must**, **must not**,
**required**, and **rejected** are normative. It maps the frozen T0.2 logical
request/result contract into public errors, the candidate ABI v1, lifecycle,
limits, registry configuration, and a managed-worker protocol. It does not
change any T0.1 or T0.2 byte or semantic rule and does not implement a renderer
or worker.

The compile-checkable ABI declaration is
[`include/templarity/templarity.h`](../include/templarity/templarity.h). Exact
numeric maps and protocol metadata under `contracts/t0.3/`, and the closed
worker schema under `schemas/`, are normative parts of this contract. If prose
and a machine-readable value disagree, T0.3 is internally inconsistent and
must not be implemented until corrected; neither silently overrides the other.

## 1. Public status and error mapping

`templarity_status_code` and `templarity_detail_code` are signed 32-bit
integers. Their exact names, values, valid pairings, classifications, and
diagnostic rules are frozen in `contracts/t0.3/status-details.json` and the
public header. Status values 0 through 23 are:

```text
0 Ok                         12 MissingVariable
1 InvalidArgument            13 NativeFormatterFailure
2 InvalidUtf8                14 FallbackDisabled
3 InvalidRequest             15 FallbackUnavailable
4 ResourceLimit              16 TemplateFailure
5 UnsupportedProfile         17 WorkerFailure
6 UnsupportedTemplate        18 IncompatibleRegistry
7 UnsupportedNormalizer      19 QueueSaturated
8 UnsupportedProcessor       20 RendererClosed
9 UnsupportedCapability      21 ConformanceMismatch
10 MissingTemplate           22 OutOfMemory
11 AmbiguousTemplate         23 InternalFailure
```

Invalid pointers, structure prefixes, ABI versions, enum values, reserved
bytes, views, and unknown capability bits are `InvalidArgument`. Invalid UTF-8
is distinct from JSON syntax, duplicate keys, lexical/range errors, schema
failure, and semantic rejection. Duplicate source keys are
`InvalidRequest/JsonDuplicateKey`; all strict JSON failures map as listed by
`status-details.json`.

Every T0.2 bound has one stable `ResourceLimit` detail from 1000 through 1046
in T0.2 order. Unsupported profile, template, normalizer, processor, and
capabilities remain distinct statuses. Missing default/name, ambiguous
selection, missing variable, template-defined failure, and native invariant
failure remain distinct. Worker discovery, startup, handshake, protocol,
loss, invalid response, timeout, queue, and general failures use their exact
details. `CompareWithPython` returns `ConformanceMismatch` with result- or
error-mismatch detail and publishes neither backend result.

An error with status `FallbackDisabled`, `FallbackUnavailable`,
`UnsupportedProfile`, `UnsupportedNormalizer`, `UnsupportedProcessor`, or
`UnsupportedCapability` owns and exposes the exact immutable requirements
tuple and observed fallback state. A `WorkerFailure` from a
requirements-scoped render does the same; a `WorkerFailure` from close has no
tuple and uses `Unknown`.
Every other error has no tuple and uses `Unknown`. Registry semantic identity
uses the explicit information state: available, unknown, or not applicable.
Diagnostic text is valid bounded UTF-8, truncated before a code point that
would exceed the effective limit.
Its prose is not stable. It contains no raw worker stderr/stdout, traceback,
host path, environment value, or credential.

Primary output-handle and getter-output pointers are required; `out_error` is
optional. The library writes null to every non-null output-handle location
before validating other arguments. Success returns `Ok`, one complete primary
handle, and null `out_error`. With a non-null `out_error`, failure returns a
null primary handle and one independently owned error. If that error allocation
fails, the function returns `OutOfMemory` and leaves `out_error` null. With a
null `out_error`, the original status is returned and no error allocation is
attempted. No global or thread-local last-error storage is used. Getters
publish no partial view on failure.

## 2. Capability mapping and requirements derivation

The 22 T0.2 names map bijectively and in their frozen order to bits 0 through
21 of `uint64_t`; `TEMPLARITY_CAPABILITY_ALL_KNOWN` is `0x003fffff`. Exact
constants are in `contracts/t0.3/capability-bits.json` and the header. Zero is
valid. Bits 22 through 63 are reserved and rejected in ABI v1.

The public API never accepts a host-authored mask. The host supplies a complete
`templarity_render_request`; `templarity_renderer_create_requirements` strictly
decodes it, validates the T0.2 schema and semantics, derives capabilities, and
deep-copies this exact tuple into an opaque immutable requirements handle:

```text
compatibility_profile
render_input_normalizer_identity
processor_identity_or_null
renderer_derived_required_capability_bits
```

Mutation or release of caller request bytes cannot change the handle. Probe
and non-probing get accept only that handle. Rendering accepts the complete
request again, independently validates and re-derives it, and never treats a
requirements handle or returned bit mask as authority. A readiness query
cannot upgrade, weaken, or substitute a later render request.

For a valid requirements handle, probe returns `Ok` and a snapshot for every
availability state, including operational and unsupported states; those states
are observations, not probe-call failures. Only invalid API input, renderer
lifecycle rejection, allocation failure, or a failure that prevents publishing
a coherent observation makes probe itself fail. Non-probing get likewise
returns `Ok` with `Unknown` generation 0 whenever no observation for that exact
tuple is currently retained, whether it was never observed or was evicted.
When a render cannot begin Python fallback because its current observation is
non-ready, it returns the matching support status or `FallbackUnavailable`
detail. Loss after a worker render is admitted is instead
`WorkerFailure/WorkerLost`; no result is published and no retry occurs.

## 3. ABI v1 structure and value rules

The public prefix is `templarity_`; API and ABI versions are 1. Public enum
storage typedefs are `int32_t`. Every versioned structure begins with
`struct_size`, `abi_version`, and a required-zero reserved word. A structure
smaller than the documented v1 size is rejected. The exact size is accepted.
A larger structure is accepted only when every extension byte beyond the v1
size is zero. Unknown versions, enums, bits, named reserved words, or nonzero
extension bytes are rejected.

For `templarity_string_view`, `{NULL,0}` is an empty value only where that
field permits empty. `{NULL,n}` for nonzero `n` is invalid. Nonzero size
requires readable storage through the synchronous call. Textual input must be
UTF-8 and obey its narrower logical rule.

`templarity_optional_string` freezes logical presence:

| State | Meaning | View |
|---|---|---|
| `Absent` | member absent | `{NULL,0}` |
| `Null` | explicit JSON null | `{NULL,0}` |
| `Value` | present string | empty or non-empty view |

Thus present empty is not absent or null. `templarity_information_string`
separately distinguishes information that is not applicable, unavailable or
unknown, and available. Not-applicable and unknown require `{NULL,0}`.
Available empty is allowed only for a field that permits an empty value.
The requirements `processor_identity` permits only Null or a non-empty Value;
Absent and present-empty are invalid because T0.2 makes the nullable field
required.

Every `templarity_optional_string` field in `templarity_render_result_info`
likewise maps a required nullable T0.2 member: it permits only Null or a
non-empty Value, never Absent or present-empty. Compatibility profile,
normalizer identity, hashes, identity values, and tokenization-contract JSON
ordinary views are non-empty. Available worker/session/registry information
identities are non-empty; diagnostic and rendered UTF-8 views may be empty.
The outer `request_json` and `compatibility_profile` are non-empty.

External registry path and digest views must both be empty outside External
mode; External requires a non-empty exact path and 64-byte lowercase hex
digest; the path must be absolute. `worker_executable` must be empty in Disabled and PackageRelative
modes. ExplicitExecutable permits empty to produce `NotConfigured`; a
non-empty value must be absolute or creation fails
`InvalidArgument/InvalidStringView`. A nonempty view in a mode that does not use
it is `InvalidArgument/InvalidStringView`, not silently ignored. Missing or
non-absolute or lexically invalid External path/digest configuration is instead
`IncompatibleRegistry/RegistrySource`.

The ABI retains the frozen bounded JSON request rather than replacing it with
a C union. Render result optional fields use logical presence; worker/session
and registry observations use information state. All structure field order and
types are frozen by the header.

Every render request explicitly supplies `NativeOnly`, `AllowPython`, or
`CompareWithPython`, preserving the frozen T0.2 outer-call contract. Renderer
configuration has no default fallback policy and cannot override, infer, or
silently substitute the request policy.

## 4. Ownership, allocation, and linkage

Renderer, result, error, requirements, and snapshot handles are allocated by
the Templarity library instance that creates them and released through that
same instance. No allocation crosses a Windows CRT boundary. There are no host
allocator, logging, execution, or general callback interfaces.

Synchronous inputs are borrowed. Anything retained is deep-copied before the
call returns. Result, error, requirements, and snapshot handles are immutable;
their getters may run concurrently, and returned views remain valid until the
owning handle is released. There is no global or thread-local mutable result or
error buffer. No C++ exception may cross the C boundary.

Static and shared builds expose identical semantic functions. `TEMPLARITY_API`
provides Windows import/export and ELF visibility, `TEMPLARITY_CALL` freezes
the Windows C calling convention, and `extern "C"` is used under C++. A
native-only program needs neither Python nor a worker package. Missing worker
installation never prevents renderer creation or a verified native render.
ABI v1 requires 8-bit bytes, exact 32/64-bit integer typedefs, and a flat 32-
or 64-bit object-pointer ABI with same-width `size_t`; producer and consumer
must target the same platform architecture ABI. Capability-pointer ABIs are
outside v1.

## 5. Renderer state, concurrency, close, and release

The exact state machine is Open, Closing, Closed. Creation publishes no handle
until configuration and registry validation complete. Worker startup is not
part of creation. One renderer admits concurrent native renders up to the
effective `concurrent_renders` limit. One worker session processes one request
at a time; the renderer owns the bounded queue.

Admission atomically checks Open and increments the admitted-operation count.
The first close changes Open to Closing and rejects every later render,
requirements-creation, or probe with `RendererClosed/RendererClosing` without
worker interaction. Non-probing lookup remains available from retained
observations. Already admitted native work and worker queue entries drain.
After draining, close sends shutdown, waits by the monotonic shutdown limit,
then reaps the worker. Timeout forces termination/reaping, returns
`WorkerFailure/WorkerTimeout`, and still reaches Closed. Worker loss during
close returns `WorkerFailure/WorkerLost`, performs no restart, and reaches
Closed.

Concurrent close calls join the same close operation and return its same final
status. Close on Closed is `Ok`; it is idempotent. No wait is unbounded.
`templarity_renderer_release` must not race any other renderer call. It
consumes the handle, invokes the same bounded close if necessary, frees the
renderer, and returns that close status. It has no error-object output because
the handle is consumed. Other releases are nonblocking and cannot fail.
Passing null to a void handle-release function is a no-op. Passing null to
renderer release returns `InvalidArgument`; passing null to close returns
`InvalidArgument/NullPointer` in an owned error when allocation permits.
Requirements pointers borrowed from a snapshot or error are valid until that
owner is released and must not themselves be released.

Worker loss fails the active request and every queued worker request. No
render is transparently retried. A later explicit render or probe while Open
may create one new session under the deterministic discovery policy. T0.3 adds
neither streaming nor request cancellation.

## 6. Limits and deadlines

`templarity_limits_v1` contains exactly one field for every one of the 47 T0.2
logical bounds, plus seven T0.3 operational bounds. The exhaustive name,
field, unit, hard maximum, portable default, enforcement stage, and detail
mapping are frozen in `contracts/t0.3/limits.json`. Zero selects that field's
portable default. A nonzero value may lower but never raise its hard maximum.
Effective limits are immutable after creation. Exact fit succeeds; one over
fails atomically. All additions, products, and conversions are checked.
At renderer creation, a logical configured value over its hard maximum is
`ResourceLimit` with that limit's detail. An operational value over its hard
maximum, or a frame limit below the checked formula for the effective logical
limits, is `InvalidArgument/InvalidLimitConfiguration`. Creation publishes no
renderer in either case.

Input bounds are enforced before decode where measurable, during strict decode
for nodes/depth, and before backend selection for decoded and aggregate
limits. Rendered bytes are checked during construction. All result metadata,
annotation, and identity bounds are rechecked before immutable publication,
including worker output.

The effective retained-observation limit also bounds the number of unique
complete combinations in worker hello before handshake publication; duplicate
combinations are invalid.

Renderer hello carries all 54 normalized effective values, not only an
artifact identity. Their canonical serialization is a UTF-8 JSON object whose
properties occur in the exact 47-logical-then-7-operational order in
`contracts/t0.3/limits.json`, with the listed property names, no whitespace,
minimal unsigned decimal integers without leading zeros, and no trailing
newline. `limits_identity` is lowercase `sha256:` plus SHA-256 of exactly those
bytes. The worker validates every value and cross-field relation, recomputes
the digest, and echoes it as `accepted_limits_identity`.
`maximum_frame_payload_bytes` must equal the effective
`worker_frame_payload_bytes`. A mismatch is an incompatible handshake; a
digest of `limits.json` itself is not an effective-limits identity.

Startup, handshake, render, and shutdown defaults are respectively 10 s,
10 s, 120 s, and 10 s; hard maxima are 60 s, 60 s, 600 s, and 60 s. All use a
monotonic clock and are renderer/worker operation deadlines, never inference
deadlines. Expiry terminates and reaps the worker, fails affected work,
invalidates Ready observations, and does not retry the failed render.
For an explicit probe, startup and handshake expiry instead publishes
`StartFailed` or `HandshakeFailed` and returns `Ok` with that snapshot; for a
lazy render, either expiry is `WorkerFailure/WorkerTimeout`.
The worker render deadline begins when a queued operation becomes the sole
active wire request. Queue wait is bounded by the effective queue count and
the bounded deadlines of earlier requests. Thus drain is finite even at a full
queue; one worker timeout terminates the session and fails the remaining queue.

The hard worker payload maximum is 453,050,368 bytes, excluding its four-byte
prefix. It is the checked upper bound
`6*67,108,864 + 6*8,388,608 + 65,536`: worst-case JSON escaping of rendered
UTF-8 and logical result metadata plus the closed envelope. This is below the
32-bit prefix capacity and does not claim equality between wire and decoded
sizes. An effective frame limit must also satisfy the same formula using the
effective rendered/result limits.

## 7. Registry source

ABI v1 supports project-default embedded registry, explicitly selected
embedded registry, or an external immutable registry. External mode requires
an exact host-configured path and expected lowercase SHA-256 digest of the
artifact's exact bytes; digest verification completes before parsing. Missing
identity, mismatch, invalid registry semantics, or version mismatch fails
closed as `IncompatibleRegistry` with its exact detail. Model metadata cannot
select a path, registry mode, or digest. Online update and signing are outside
v1. Native results expose the authenticated registry semantic identity; error
information reports its explicit availability state.

## 8. Fallback observations

Fallback state values 0 through 12 are Unknown, Disabled, NotConfigured,
NotInstalled, StartFailed, HandshakeFailed, IncompatibleProtocol,
UnsupportedProfile, UnsupportedNormalizer, UnsupportedProcessor,
UnsupportedCapabilities, Ready, and WorkerLost. Their exact values and
meanings are frozen in `contracts/t0.3/fallback-states.json`.

Tuple strings compare by exact decoded UTF-8 bytes, processor null is explicit
`Null`, and the capability mask compares exactly. Hashing is private and never
substitutes equality. Classification precedence follows the state list through
Ready, with profile before normalizer before processor before capabilities.
Support is advertised and cached only as complete combinations; independent
field support never implies tuple support.

A tuple with no retained observation returns immutable Unknown generation 0
without worker contact, whether never observed or evicted. Each publication event increments a checked renderer-local
`uint64_t` generation starting at 1; one worker-loss event uses one generation
for its atomic batch of replacements. Publication after `UINT64_MAX` fails
`InternalFailure/InternalInvariant` without changing the current observation. A
snapshot retains its historical generation, session information, tuple, and
state even after eviction or worker loss. Eviction does not mutate an existing
snapshot; a subsequent non-probing get creates a new Unknown generation 0
snapshot. Worker loss atomically replaces all
Ready observations for that session with WorkerLost; that remains the current
state during restart until a new session publishes a replacement. A snapshot
is evidence, not a liveness promise.

## 9. Worker discovery and process authority

ABI v1 has exactly three modes: Disabled, deterministic PackageRelative, and
ExplicitExecutable. The selected mode is the complete precedence rule; modes
do not fall through. PackageRelative resolves `templarity-worker.exe` adjacent
to the loaded DLL on Windows, and `templarity-worker` adjacent to the loaded
shared object (or static consumer executable) on POSIX. ExplicitExecutable uses
one exact host-configured absolute path. Empty explicit configuration is
NotConfigured; an absent/non-executable selected file is NotInstalled.

Discovery never searches the current directory, model metadata, arbitrary
environment variables, Python environments, endpoints, or networks. No shell
is used. The renderer starts the exact executable directly with `argv[0]` set
to the resolved path and the sole additional argument
`--templarity-worker-pipe-v1`. Model data cannot select an executable,
command, argument, environment value, endpoint, or network resource.

## 10. Managed-worker IPC

The only v1 transport is one renderer-managed local process using inherited
anonymous stdin/stdout pipes. Templarity and its worker perform no runtime
network access. Frames are a four-byte little-endian unsigned payload length
followed by exactly that many strict UTF-8 JSON bytes. The prefix is excluded
from the length. Exact maximum is accepted; one over is rejected before body
allocation and terminates the session. Partial reads/writes loop until complete
or deadline/EOF. EOF before, during, or after an active message is classified
by the frozen worker-loss rules.

Payloads reject BOM, malformed UTF-8, decoded surrogates, duplicate keys,
noncanonical protocol integers, unknown fields/messages, and unsupported
versions. The protocol is strictly sequential: one active request per session,
renderer-monotonic nonzero `uint64_t` request IDs, and one matching terminal
response. Mismatched session/request ID or out-of-order response is
`WorkerFailure/WorkerInvalidResponse` and terminates the session.
After request ID `UINT64_MAX`, the next worker operation fails
`WorkerFailure/WorkerGeneralFailure` before send, terminates the session, and
is not retried; a later explicit operation may start a new session at ID 1.

Stdout contains frames only. The renderer drains stderr into a bounded 64 KiB
internal ring solely to prevent pipe deadlock. Raw contents never enter stable
errors and no logging callback is introduced.

The closed Draft 2020-12 schema
`schemas/templarity.worker-message.v1.schema.json` defines renderer hello,
worker hello, self-test result, render request, render success, structured
render failure with an exact public numeric detail valid for its category,
shutdown request/ack, and protocol failure. A Python success
must pass that schema, the frozen logical result schema, all effective bounds,
Python/native-null combinations, exact session/request correlation, and the
complete T0.2 request/result correlation before native publication. Malformed,
oversized, semantically invalid, or mismatched output is a worker failure, not
a native/template success.

## 11. Handshake, comparison, loss, and shutdown

Handshake order is renderer hello, worker hello, self-test. Worker hello must
echo the exact 128-bit renderer session nonce from renderer hello. The
handshake binds protocol identity/version, worker implementation and exact reference-environment
identity, qualification evidence, worker session identity, accepted logical
and operational limits, and complete supported tuples. A discovered process
is never Ready before all three messages pass.

`protocol_failure` is a terminal worker-to-renderer report accepted only while
the renderer awaits worker hello, self-test result, a render response, or
shutdown ack, or while an established session is Ready and idle. Every reason
terminates and reaps the process and never retries or restarts the failed
operation.

Before self-test succeeds, `invalid_message`, `invalid_sequence`, and
`internal_worker_failure` publish `HandshakeFailed` for the exact queried
requirements; `unsupported_version` and `invalid_limits` publish
`IncompatibleProtocol`. An explicit probe returns `Ok` with that snapshot. A
lazy render returns respectively `FallbackUnavailable/WorkerHandshakeFailed`
or `FallbackUnavailable/WorkerIncompatibleProtocol` and publishes no result.
This rule is identical while awaiting worker hello and after a valid worker
hello while awaiting self-test; no tuple becomes Ready in either case.
Before worker hello, the report's `session_identity` is syntax-checked but is
not trusted as identity authority because no session identity is established;
after worker hello it must exactly match that established identity.

For a Ready session with an active render, `invalid_message` and
`invalid_sequence` fail it as `WorkerFailure/WorkerInvalidResponse`;
`unsupported_version` and `invalid_limits` use
`WorkerFailure/WorkerIncompatibleProtocol`; and `internal_worker_failure` uses
`WorkerFailure/WorkerGeneralFailure`. Every queued request fails as
`WorkerFailure/WorkerLost`, and all Ready observations for that session become
WorkerLost. With a Ready idle session, there is no API call to fail, but the
same observation invalidation occurs.

After close sends shutdown and waits for its ack, the same reason-to-detail
mapping used by an active render becomes the return from close. The error has
no requirements tuple, all Ready observations for the session become
WorkerLost, the process is terminated and reaped without restart, and the
renderer reaches Closed.

Explicit probe may start a worker. `AllowPython` may start one lazily only when
native dispatch cannot satisfy the request. Native success never contacts a
worker. Non-probing get never starts or contacts one. Startup, handshake,
timeout, loss, invalid response, and general process failures keep their exact
status/detail classifications.

`CompareWithPython` is development-only. Both paths receive the same immutable
validated request. Success comparison covers the entire logical result except
the intentionally backend/native-only fields, which are compared according to
their defined applicability; rendered bytes, selection/hash, profile,
normalizer, response identity, capability sets, and tokenization contract must
match exactly. Failure comparison requires identical stable status and detail;
diagnostic prose is ignored. Any disagreement returns ConformanceMismatch and
publishes no result.

Close drains admitted work, sends one shutdown request, requires the matching
ack, and then reaps. Shutdown timeout forces termination. Worker loss fails all
affected active/queued requests, invalidates Ready, and is never retried
transparently. A later explicit operation may start a new process with a new
session identity; close never restarts.

## 12. Qualification boundary

`fixtures/t0.3/` and `qualification/t0.3/` are contract evidence only. The
verifier executes the five JSON metaschema checks, nine positive worker-message
validations, and six selected negative schema mutations. The complete invalid
case set and lifecycle/availability transition set are machine-readable
contract inventories: the verifier checks their uniqueness, required fields,
layer assignment, context resolution, and selected exact mappings, but does not
execute a production parser or state machine against every entry. The hashed
qualification dependency lock makes the Python validation environment
reconstructible without granting runtime network authority. These artifacts are
not a production parser, renderer, process launcher, or worker. T4 still
performs installed-consumer and packaging verification before the first stable
release.
