# Templarity worker package

This directory defines the separately installed worker for the frozen
`hf-transformers-b3a36037-cpython314-jinja316-v1` reference profile. It is not
part of the native library and does not discover or install Python at runtime.
The renderer starts only the exact package-relative or host-configured absolute
executable selected by the frozen ABI.

The package advertises exactly the nine complete requirements combinations
exercised by the retained T1.2 Mistral/Mixtral legacy matrix: the frozen
profile, no-op render-input normalizer, null processor identity, and capability
masks `0`, `1`, `2`, `3`, `9`, `11`, `33`, `65`, and `8193`. These combinations
cover only the retained combinations of string/null content, system messages,
generation prompt, final-message continuation, and the template-rejected tool
role. They do not declare independent capability support, a general model
family, native support, or any other capability tuple.

The process boundary preserves absent, null, empty, and non-empty message and
BOS/EOS values and the exact option presence used by that matrix. Only the
pinned reference-render invocation maps `UndefinedError`, `TemplateError`, and
the retained render-time `TypeError`; protocol decoding, validation, result
construction, and serialization errors are not normalized as template errors.
Ordinary template and missing-variable failures leave the worker session ready
for the next explicit request.

Build and install the package during deployment into an already provisioned
CPython 3.14 environment matching the retained profile and environment lock.
The package metadata declares the exact three semantic dependencies, but the
renderer and worker never invoke an installer. Deployment provisions those
dependencies before selecting the executable. Qualification verifies the
retained package identity and that separately provisioned environment.

T4.3 qualified this unchanged wheel with the complete exact reference
wheelhouse and a `pip --require-hashes` lock in an independently versioned
Linux x86_64 / CPython 3.14.4 worker archive. Installation from that archive is
an offline deployment operation; it does not add installation, environment
creation, `PATH` search, or network behavior to the worker. The companion
development bundle depends on the exact worker archive and does not duplicate
its runtime wheels. See
[`doc/WORKER_DEVELOPMENT_PACKAGING.md`](../doc/WORKER_DEVELOPMENT_PACKAGING.md).

The worker performs no model loading, tokenizer loading, inference, endpoint
selection, runtime installation, filesystem lookup selected by request or
model data, environment-variable lookup, or network access. Its only runtime
transport is inherited standard input/output anonymous pipes; standard error
is diagnostic-only and never enters the protocol.

[`qualification/t3.5/verify.py`](../qualification/t3.5/verify.py) authenticates
all three admission/oracle correlations and their equivalence evidence, then
executes the 27 unique cases once through the public C ABI. It also proves that
the current entry-free registry rejects `CompareWithPython` before worker
startup. Full native/Python result and error comparison remains scheduled with
the first native formatter.
