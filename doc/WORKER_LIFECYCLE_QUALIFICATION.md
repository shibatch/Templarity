# Private worker lifecycle qualification

T4.5.7 completes the Linux x86_64 lifecycle qualification for the private ABI
v0.2 Jinja2/MarkupSafe worker. It adds no public worker object, state, status,
field, callback, PID, protocol value, or lifecycle option. The frozen public
surface remains numeric API/ABI identities 2, three opaque owning objects, and
nine `templarity_v0_2_` functions.

The authenticated private model is
[`private-lifecycle.json`](../contracts/t4.5.7/private-lifecycle.json). One
renderer owns at most one lazy worker generation. Successful sequential calls
reuse it, concurrent fallback calls serialize only their private pipe traffic,
and separate renderers share no process, request counter, nonce, descriptor, or
cleanup responsibility. Loss never retries the current request. Cleanup first
invalidates and reaps the unusable generation; one later independent request
may then start a fresh generation whose request counter begins at one.

The direct fault test fixes the same cleanup result when accepted cancellation,
an exact completion boundary, or an after-boundary completion deadline wins
publication after a worker response. It also injects allocation exceptions
after successful worker exec but before Ready and after a response length
prefix but before payload allocation. Each case proves the contacted
generation is reaped and the next independent render starts a new generation
at request ID one; numeric PID reuse is allowed.

Every created worker pipe endpoint begins close-on-exec. The child duplicates
only its input, output, and diagnostic endpoints onto the standard descriptors
that intentionally survive worker exec, then closes the originals. The real
worker watches HUP on a duplicate of the same inherited stdin control channel.
This is not a second control channel: it lets the worker exit if the renderer
owner dies while template work or a read is blocked. Qualification uses a
separate owner and a Linux subreaper for exact `waitpid` observation of both
the production worker and a protocol-controlled blocked peer. It proves that
the production worker exits and is exactly reaped within the private
two-second bound when control EOF arrives while its main thread is blocked
writing a response larger than stdout pipe capacity. It also proves that
unrelated later `exec` does not retain an endpoint.

Private cleanup allows at most two seconds for the graceful shutdown exchange
and two further seconds for forced termination and reap. Stderr accounting
retains at most 65,536 bytes per exchange and drains at most 16,384 bytes per
ready observation. These are private Linux facts, not caller timeouts or public
ABI promises. Close drains admitted renders without implicit cancellation,
rejects later renders with the frozen Closing/Closed statuses, and publishes
Closed even when private cleanup returns `INVOKE_INTERNAL_FAILURE`.

The direct fault test also pauses after consuming a real shutdown response
prefix, admits a second close caller to the existing Closing transition, and
then injects allocation failure. It proves both joined close callers return
the same `INVOKE_INTERNAL_FAILURE`, the worker is reaped, renderer operations
observe Closed, and a later close on Closed retains the frozen idempotent
`INVOKE_OK` result.

The closed full inventory executes 98 cases exactly once through the compiled
public ABI and real subprocesses. The separately inventoried 22-case
positive-only run repeats lazy launch, reuse, distinct renderer ownership,
concurrent rendering, orderly close/reap, owner-independent observations, and
real control EOF under a different hash seed and non-UTC timezone. PIDs,
descriptor numbers, nonces, timestamps, and scheduler order are normalized;
generation separation, attempt counts, exact reap, ownership, and public
outcomes are not.

T4.5.7 and Phase T4.5 are complete. Templarity is ready for an exact-commit
Vulformer Git-submodule and CMake `add_subdirectory()` integration trial.
Integration feedback may identify a later narrow correction, but this work
does not speculatively widen the public ABI. Formal stable-ABI, 1.0,
SONAME/SOVERSION, installed-package compatibility, Windows fallback, and
coordinated Windows/Vulformer packaging decisions remain future work.
