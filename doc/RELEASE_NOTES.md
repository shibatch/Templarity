# Templarity 1.0.0

First release of the standalone bounded Jinja chat-template renderer.

- New users should use C ABI v0.2 with an optional, application-private
  Linux worker. Rendering returns UTF-8, generation byte spans, and
  host-tokenization metadata. It does not tokenize or run inference.
- The library includes the legacy C ABI v0.1 for existing integrations.
  Both headers use the same installed CMake target and library.
- Source builds can provision the worker with an existing supported
  CPython; native-only static and shared Linux x86_64 archives require
  no Python. Ubuntu 22.04 LTS is a release target.
- The source includes qualification tools and exact-model evidence for
  selected Mistral/Mixtral, SmolLM3, Qwen2.5, Qwen3, and Gemma 4 revisions. These
  claims are scoped to the documented cases and do not imply model
  dispatch, general media/processor support, or inference compatibility.

The [native formatters](NATIVE_FORMATTERS.md) support exact Gemma 4
standard/edge, SmolLM3, Qwen2.5, legacy Mistral/Mixtral and Qwen3
hybrid/Instruct-2507 templates without Python. Eligible renders can be
compared with the optional worker, which also handles unqualified
templates. There is no qualified Windows package. See [installation](INSTALL.md),
[C API](API.md), and [verification](VERIFICATION.md).
