# Templarity

Templarity is an independent, bounded Hugging Face chat-template renderer
project. Phase T1 reference and registry-candidate tooling and T2.1's native
build/test skeleton and bounded core interfaces are complete. The remaining T2
native-formatter work is paused. T3.1--T3.4 now provide the first integrated,
bounded Python-worker path, including lifecycle, concurrency, deadline, and
WorkerLost handling; T3.5 fallback/comparison integration is the current next
task. No production native formatter or accepted native registry entry has
been implemented.

Project documents:

- [Project plan](doc/PROJECT_PLAN.md)
- [First reference-profile qualification](doc/REFERENCE_PROFILE_QUALIFICATION.md)
- [Frozen T0.1 profile manifest](profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json)
- [Retained T0.1 qualification evidence](qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json)
- [Frozen logical request/result contract](doc/REQUEST_RESULT_CONTRACT.md)
- [T0.2 contract manifest](contracts/t0.2/contract-manifest.json)
- [T0.2 logical bounds](contracts/t0.2/bounds.json)
- [Frozen T0.3 error, ABI, and worker contract](doc/ERROR_ABI_WORKER_CONTRACT.md)
- [Candidate public C header](include/templarity/templarity.h)
- [T0.3 contract manifest](contracts/t0.3/contract-manifest.json)
- [T1.1 reference and admission tooling](doc/T1_REFERENCE_TOOLING.md)
- [Historical T1.1 v1 contract manifest](contracts/t1.1/contract-manifest-v1.json)
- [Current T1.1 v2 contract manifest](contracts/t1.1/contract-manifest-v2.json)
- [T1.2 oracle-capture contract manifest](contracts/t1.2/contract-manifest.json)
- [T1.2 retained fixture manifest](fixtures/t1.2/fixture-manifest.json)
- [T1.3 identity and candidate-tooling contract manifest](contracts/t1.3/contract-manifest.json)
- [T1.3 retained fixture manifest](fixtures/t1.3/fixture-manifest.json)
- [T1.4 registry-candidate contract manifest](contracts/t1.4/contract-manifest.json)
- [T1.4 retained candidate-package manifest](fixtures/t1.4/package-manifest.json)
- [T1.4 offline reproducibility report](qualification/t1.4/reproducibility-report.json)
- [T3.3 worker package](worker/README.md)
- [Native source map](doc/CODEMAP.md)

The native library builds offline with CMake and has no external dependencies:

```sh
tools/run_with_deadline.sh 10m \
  cmake -S . -B build-debug -G Ninja -DCMAKE_BUILD_TYPE=Debug
tools/run_with_deadline.sh 10m cmake --build build-debug
tools/run_with_deadline.sh 10m \
  ctest --test-dir build-debug -j "$(nproc)" \
  --output-on-failure --no-tests=error
```

The first frozen reference profile identifies the exact audited Transformers
source revision, CPython/Jinja environment, bounded observable helper surface,
and a platform-specific qualification lock. T3.3 packages a separately
installed worker for that exact profile; the profile itself remains evidence,
not a formatter, tokenizer, or inference integration.

T0.2 freezes the logical request, successful result, host-tokenization,
normalizer, processor identity, capability, correlation, bounds, and
host-ownership contracts. T0.3 freezes exact errors, capability bits, the
candidate C ABI, ownership/lifecycle/limits, registry configuration, fallback
observations, and the managed local-worker protocol. T1.1 adds a
development-only pinned offline reference runner and fail-closed, versioned
exact-file source-admission foundation. Apache-2.0 evidence may use an
authenticated in-tree license or qualifying exact immutable official
model-card metadata; both routes retain explicit human coverage and conflict
decisions. T1.2 admits three exact Mistral/Mixtral legacy revisions and retains
deterministic rendered-byte, structured-error, host-tokenization, correlation,
and exercised-scope equivalence fixtures. T1.3 adds bounded raw-identity,
development canonicalization, parser-bound AST-surface, and same-raw
candidate-group tooling. T1.4 publishes one closed development-only registry
candidate for that shared raw identity, with three ordered provenance members,
separate contract/package/qualification manifests, and a four-configuration
offline reproducibility report. It adds no formatter identifier, supported-
capability claim, native conformance, runtime registry loader, or dispatch
authority.

T2.1 adds portable C++17 checked arithmetic, strict UTF-8 ingress handling,
failure-atomic bounded output construction, typed internal status propagation,
and a formatter interface over validated facts. The frozen C ABI is linkable
from C11 and C++. An authenticated entry-free ProjectDefault registry now
permits renderer creation while continuing to authorize no native lookup or
dispatch.

T3 now precedes the remaining T2 work so that a Python-enabled installation can
become useful before native formatters are available. T3.1--T3.4 add the common
bounded request front end, immutable requirements, entry-free registry,
renderer lifecycle, exact worker package and deterministic discovery, bounded
local process/pipe protocol, tuple-specific probe, and the first synchronous
`AllowPython` render, plus bounded concurrent admission and worker queuing,
complete monotonic operation deadlines, no-retry WorkerLost invalidation and
later explicit restart, close-status propagation, result correlation, and
locale-neutral protocol integers. Rendering requires the separately installed
exact worker selected through PackageRelative or ExplicitExecutable discovery;
an arbitrary system Python is never searched or accepted. The executable
worker path is currently qualified on Linux x86_64. T3.5 is next; T2.2 and T2.3
remain paused, not cancelled.

Templarity's own project license and contribution policy remain open decisions.
Model-template material is governed separately by the Apache-2.0-only initial
allowlist and exact file-level provenance policy in the project plan; Gemma 3
and Llama 3.x are explicitly excluded from official support.
