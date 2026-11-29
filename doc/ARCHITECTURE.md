# Architecture and trust boundaries

Templarity is a rendering library, not a tokenizer, model runtime, or media
processor. The application selects a template, assembles its JSON data and
render options, and provides the tokenizer identity and special-token
choice. Templarity returns exact UTF-8 and optional generation byte spans.
The application owns media loading and soft-token expansion, final token IDs,
tool execution, inference, and response parsing. No model metadata can select
an executable, command, interpreter, argument, environment value, or endpoint.

The [public v0.2 API](API.md) validates and projects requests in native code
before selecting a backend. Jinja syntax, environment, AST, and include-graph
checks run only after a usable backend has been selected. The worker is a
private renderer-managed local process over anonymous pipes with bounded
framing, timing, shutdown, and restart. Installation is separate: rendering,
probing, and recovery have no network or provisioning authority. A process
boundary is not advertised as an OS sandbox against arbitrary Python code.

The v0.2 [native formatter table](NATIVE_FORMATTERS.md) is closed and
separate from the legacy v0.1 ProjectDefault registry, which is entry-free.
For legacy requests the source identity,
normalizer and processor identities, required capabilities, and profile
remain independent facts; identity does not grant support to a template or
authorize fallback for another combination. Development registry candidates
are not runtime dispatch data.

## Engineering controls

An abusive client can control messages, roles, tools, metadata, and other
logical inputs. It does not by default control the application's template or
registry selection, executable, installer configuration, or filesystem.
Applications that delegate those powers create separate trust boundaries.
Treat externally supplied requests, templates, registry artifacts, worker
responses, and installer inputs as untrusted at their actual ingress. Apply
size, arithmetic, schema, identity, authority, and lifecycle checks there,
then carry validated typed facts; do not reparse or reauthenticate them
inside the same process. Independently mutable worker frames and results
are checked at the process boundary. A corrupt or lost worker does not
trigger automatic retry of the active render.

Authorized dependency inputs become trusted after exact source, filename,
tags, byte count, and digest checks. The managed fallback root is
installer-owned configuration. Marker and status checks establish ownership,
compatibility, and reproducibility, not protection against an independent
writer with installation authority. Likewise, a repository writer is not an
independent adversary to an in-repository self-check.

Before adding an engineering control, identify a concrete actor, protected
asset, reachable authority, consequence, gap in existing controls, and
runtime, CI, and maintenance costs. Material costs require measurement and
project-owner approval. Do not introduce retries, rollback, repeated
validation, duplicate authoritative state, or internal-bug mutation matrices
solely as defense in depth. Preserve the documented lifecycle results.
Environment-independent negative cases run once; new environment or hash
configurations repeat only the checks that depend on those differences.

See the [native source map](CODEMAP.md), [provisioning guide](PRIVATE_FALLBACK_PROVISIONING.md),
and [template admission policy](TEMPLATE_ADMISSION.md).
