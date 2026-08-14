# Private ABI v0.2 worker integration

T4.5.4 implements the frozen public ABI v0.2 with a private, replaceable local
process component. This document describes implementation facts; it does not
add a public worker, discovery, readiness, protocol, or package contract.

The renderer deep-copies the optional managed-fallback root at creation and
performs no filesystem or process work then. A render that actually needs
fallback derives the platform-local interpreter path inside that root and
executes it directly as `<root>/bin/python -I -m templarity_worker` on the
qualified POSIX implementation. It never invokes a shell or searches `PATH`,
the current directory, environment variables, package-relative locations, or
global Python installations. Windows process support remains unimplemented.

The child communicates only through inherited standard-input, standard-output,
and diagnostic pipes. Frames have a four-byte little-endian payload length and
a 16 MiB hard payload maximum. Strict closed JSON messages bind the private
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

The production module under `worker_v0_2/` imports only the Python standard
library, Jinja2, and MarkupSafe. It does not import the historical worker,
development tools, Transformers, tokenizers, model code, installers, network
clients, or user plugins. Exact dependency versions in T4.5.4 qualification
are reproducibility evidence only. Provisioning and support ranges remain
T4.5.5 and T4.5.6 work.

The authenticated private protocol description is
[`private-worker-protocol.json`](../contracts/t4.5.4/private-worker-protocol.json).
The implementation manifest retains the exact production source and direct
tests, while the qualification evidence manifest retains the independent case
inventory, expected report, environment observation, and verifier. The full
qualification executes 124 uniquely registered cases through the compiled
shared library and real subprocess. A separately inventoried 17-case positive
selection reproduces under a second hash seed and non-UTC timezone. These are
Linux x86_64 implementation observations, not the future CPython/platform or
Jinja2/MarkupSafe support policy.
