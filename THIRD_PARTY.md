# Third-party material

The [Boost license](LICENSE_1_0.txt) applies to Templarity-authored material
except where otherwise noted. It does not relicense upstream material.

- [Apache License 2.0](LICENSES/Apache-2.0.txt) accompanies the reviewed
  Mistral/Mixtral [source and admission inventory](fixtures/t1.2/fixture-manifest.json)
  and the attributed, modified
  [SmolLM3 and Qwen2.5](fixtures/t6/derived/THIRD_PARTY.md) and
  [Gemma 4](fixtures/t6/gemma4/THIRD_PARTY.md) templates. Consult the
  per-source evidence and records for exact publisher attribution and
  applicable notices. These are development and verification files, not
  an installed template registry. The [Gemma 4 native renderer](src/gemma4.cpp)
  is also an Apache-2.0 adaptation. Native packages install the Apache license
  and [Gemma 4 notices](LICENSES/Gemma4-NOTICE.txt) but not the template sources.
  The SmolLM3, Qwen2.5, Qwen3 and Mistral/Mixtral native C++ adaptations are governed
  by the same Apache license and [text-template attribution](LICENSES/ChatML-NOTICE.txt).
- The optional worker installs Jinja2 and MarkupSafe, both BSD-3-Clause.
  Their exact [locked wheels](contracts/json-number-v1/release-lock.json)
  carry their license files, which remain inside the installed environment.
  The source and native binary archives do not redistribute those wheels.
- The legacy worker and development oracles depend on separately supplied
  packages. The historical [worker/development bundle guide](doc/WORKER_DEVELOPMENT_PACKAGING.md)
  describes the generated bundle's per-distribution license and NOTICE
  inventory. No such bundle or Python interpreter is included in the
  first release archives.

No model weights or external tokenizer assets are bundled.
