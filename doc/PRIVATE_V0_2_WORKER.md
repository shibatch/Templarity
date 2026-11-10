# Private ABI v0.2 worker integration

T4.5.4 implements the frozen public C declarations and the effective ABI v0.2
logical authority with a private, replaceable local process component. This
document describes implementation facts; it does not add a public worker,
discovery, readiness, protocol, or package contract.

The effective public authority is the byte-identical frozen T4.5.2 and T4.5.3
contracts plus the narrow
[`precedence-amendment.json`](../contracts/t4.5.4/precedence-amendment.json)
and the cumulative [`strftime_now`](STRFTIME_NOW_AMENDMENT.md) and
[`finite JSON-number`](JSON_NUMBER_AMENDMENT.md) successors.
The amendment changes only the conflicting phase boundary. Native ingress owns
strict context, operation-ID, template/bundle selection, generic wrapper
reserved-name/default projection, and projected-tree re-accounting before
policy resolution. Jinja syntax, static environment, AST, and include graph
checks occur only after a selected backend is actually available to evaluate
them. Consequently `NativeOnly`, native-ineligible `CompareWithPython`, and an
unavailable fallback do not start Python merely to inspect Jinja.
The successor enables one additional Jinja global for the qualified Python
fallback without changing that phase boundary or the public ABI.

The renderer deep-copies the optional managed-fallback root at creation and
performs no filesystem or process work then. A render that actually needs
fallback derives the platform-local interpreter path inside that root and
executes it directly as `<root>/bin/python -I -m templarity_worker` on the
qualified POSIX implementation. It never invokes a shell or searches `PATH`,
the current directory, environment variables, package-relative locations, or
global Python installations. Windows process support remains unimplemented.

The child communicates only through inherited standard-input, standard-output,
and diagnostic pipes. Frames have a four-byte little-endian payload length and
a 50,677,404-byte hard payload maximum. This is the exact worst-case valid
success frame: fixed envelope, six-byte JSON escaping of every byte in a
256-byte operation ID and 8 MiB rendered result, and 8,192 maximum-sized valid
span objects plus separators. Strict closed JSON messages bind the private
protocol identity `templarity-private-pipe-v0.2.1`, a startup nonce, a strictly
increasing request number, and the exact public operation ID. The handshake
also runs a fixed compatibility self-test. Malformed framing, duplicate JSON
members, incompatible handshake data, EOF, exit, oversized data, stale or
mismatched correlation, and invalid result spans invalidate the session. They
remain the single public logical observation
`FallbackUnavailable/QualifiedFallbackUnavailable`.

One worker is lazy and persistent per renderer. Current failed work is never
retried. A later independent render may start a new child. The renderer drains
bounded stderr while reading or writing protocol traffic, applies the one
public operation deadline throughout startup and I/O, and terminates and reaps
an unusable child. Close drains admitted renders, requests orderly child
shutdown, and uses a private two-second termination/reap bound if necessary.
Positive fractional milliseconds are rounded up only for poll and worker-budget
transport; the monotonic clock comparison remains the sole expiry authority.
Every exit after operation-registry publication uses one locked completion
linearization, so an accepted cancel always publishes
`Cancelled/HostCancellation`, including an allocation failure racing it. For
an operation that contacted the worker, the same linearization point clears
the active-operation association. If cancellation or a completion deadline
wins publication, it also invalidates/reaps that generation before worker
serialization is released; a later independent render therefore starts a new
generation at request ID one. Ordinary successful completion retains the
ready generation.

Once `fork()` registers a generation, startup holds an exception-safety guard
until the exact handshake has been parsed and Ready is published. Any
exception in that interval invalidates and reaps the generation. Frame receipt
also invalidates and reaps if an exception occurs after its four-byte length
prefix has been consumed, so unread payload bytes can never become the next
response frame.

T4.5.7 completes the private Linux lifecycle qualification. Every pipe is
close-on-exec, each child closes every endpoint it does not own, and the real
worker watches HUP on a duplicate of its sole inherited stdin control channel.
The duplicate is not another channel and retains no parent writer. It ensures
abrupt owner death terminates a worker even while the main worker thread is
blocked. Qualification observes adoption and exact reap with a Linux
subreaper and proves unrelated later `exec` operations retain no endpoint. It
also closes the production worker's control input while the main thread is
blocked writing a response larger than stdout pipe capacity, then observes
exit and exact reap within the private two-second bound. A terminated
generation is observed and reaped before reuse; request numbering restarts
inside each fresh generation, while current failed work is not retried.

The bounded shutdown exchange is a no-throw cleanup boundary. Allocation,
framing, parsing, or other exceptions while constructing, sending, receiving,
or validating shutdown are caught internally, the worker is invalidated and
reaped, and close publishes Closed with `INVOKE_INTERNAL_FAILURE`. A concurrent
close already joined to Closing receives that same finalized status. A later
call made after Closed remains idempotent `INVOKE_OK` as frozen by the ABI v0.2
C contract.

The production module under `worker_v0_2/` imports only the Python standard
library, Jinja2, and MarkupSafe. It does not import the historical worker,
development tools, Transformers, tokenizers, model code, installers, network
clients, or user plugins. Exact dependency versions in T4.5.4 qualification
are historical reproducibility evidence only. T4.5.5 provides the separate private
installation/maintenance boundary described in
[`PRIVATE_FALLBACK_PROVISIONING.md`](PRIVATE_FALLBACK_PROVISIONING.md);
T4.5.6 publishes the qualified range and platform matrix described in
[`FALLBACK_SUPPORT.md`](FALLBACK_SUPPORT.md). T4.5.7 evidence is described in
[`WORKER_LIFECYCLE_QUALIFICATION.md`](WORKER_LIFECYCLE_QUALIFICATION.md).

The authenticated private protocol description is
[`private-worker-protocol.json`](../contracts/t4.5.4/private-worker-protocol.json).
The implementation manifest retains the exact production source and direct
tests, while the qualification evidence manifest retains the independent case
inventory, expected report, environment observation, and verifier. The full
qualification executes 132 uniquely registered cases through the compiled
shared library and real subprocess. A separately inventoried 17-case positive
selection reproduces under a second hash seed and non-UTC timezone. These are
Linux x86_64 implementation observations, not the future CPython/platform or
Jinja2/MarkupSafe support policy.
