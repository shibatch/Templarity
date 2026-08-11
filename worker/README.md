# Templarity worker package

This directory defines the separately installed worker for the frozen
`hf-transformers-b3a36037-cpython314-jinja316-v1` reference profile. It is not
part of the native library and does not discover or install Python at runtime.
The renderer starts only the exact package-relative or host-configured absolute
executable selected by the frozen ABI.

The initial package advertises one complete requirements combination: the
frozen profile, the no-op render-input normalizer, null processor identity, and
`StringContent`. It is sufficient for the first bounded `AllowPython` path; it
does not claim model-family support, native support, or capabilities outside
that tuple.

Build and install the package during deployment into an already provisioned
CPython 3.14 environment matching the retained profile and environment lock.
The package metadata declares the exact three semantic dependencies, but the
renderer and worker never invoke an installer. Deployment provisions those
dependencies before selecting the executable. Qualification verifies the
retained package identity and that separately provisioned environment.

The worker performs no model loading, tokenizer loading, inference, endpoint
selection, runtime installation, filesystem lookup selected by request or
model data, environment-variable lookup, or network access. Its only runtime
transport is inherited standard input/output anonymous pipes; standard error
is diagnostic-only and never enters the protocol.
