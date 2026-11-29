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
  selected Mistral/Mixtral, SmolLM3, Qwen2.5, and Gemma 4 revisions. These
  claims are scoped to the documented cases and do not imply model
  dispatch, general media/processor support, or inference compatibility.

The [Gemma 4 native formatter](NATIVE_FORMATTERS.md) supports exact
standard and edge templates without Python and can compare eligible
renders with the optional worker. Other template families still use
the worker. There is no qualified Windows package. See [installation](INSTALL.md),
[C API](API.md), and [verification](VERIFICATION.md).
