# Native Source Map

This map covers the native Templarity implementation and its direct tests. The
frozen logical and ABI contracts remain authoritative; this file records source
ownership rather than duplicating their rules.

Consumer-facing documentation for the current ABI v0.2 is in
[`API.md`](API.md). The legacy ABI v0.1 is documented in
[`C_API.md`](C_API.md), with complete
external declaration documentation in
[`C_API_REFERENCE.dox`](C_API_REFERENCE.dox). These source-checkout documents
summarize the frozen contracts and are not production modules or installed
native-package members.

| Module | Ownership | Direct tests |
|---|---|---|
| `include/templarity/templarity.h` | Implemented ABI v0.1 candidate with numeric API/ABI 1, unchanged from frozen T0.3 | `tests/c11_smoke.c`, `tests/cpp_smoke.cpp`, `tests/abi_tests.cpp`, `qualification/t4.4/abi_layout.c` |
| `include/templarity/templarity_v0_2.h` | Self-contained installed declaration with the exact frozen T4.5.3 ABI v0.2 body | declaration comparison and standalone sample builds in `qualification/release/verify.sh`, `tests/v0_2_tests.cpp` |
| `src/checked_arithmetic.h` | Checked unsigned size arithmetic | `tests/core_tests.cpp`; limit normalization in `tests/abi_tests.cpp` |
| `src/status.h` | Typed internal status/detail propagation | `tests/core_tests.cpp`, `tests/abi_tests.cpp` |
| `src/utf8.h`, `src/utf8.cpp` | Single-pass strict UTF-8 ingress validation and typed validated views | `tests/core_tests.cpp`; ABI view validation in `tests/abi_tests.cpp` |
| `src/bounded_output.h`, `src/bounded_output.cpp` | Failure-atomic bounded rendered-byte construction | `tests/core_tests.cpp` |
| `src/formatter.h` | Internal formatter interface preserving validated Absent/Null/Value message-content and named special-token facts | `tests/core_tests.cpp` |
| `src/json.h`, `src/json.cpp` | Private bounded decoder for the closed T0.2 request language, cumulative v0.2 finite JSON decimals/exponents, and bounded worker messages | `tests/core_tests.cpp`, worker paths in `tests/abi_tests.cpp`, historical real v0.2 ingress/protocol cases in `qualification/t4.5.4/verify.py`, current number cases in `qualification/json-number-v1/verify.py` |
| `src/sha256.h`, `src/sha256.cpp` | Narrow selected-template byte identity calculation | `tests/core_tests.cpp` |
| `src/request.h`, `src/request.cpp` | Strict T0.2 request validation, selection, immutable typed facts, and all 22 derived capability bits | `tests/core_tests.cpp`, `tests/abi_tests.cpp` |
| `src/result.h`, `src/result.cpp` | Independent bounded worker-result validation, effective result-field limits, and request/result correlation | `tests/core_tests.cpp`, `tests/abi_tests.cpp` |
| `src/registry.h` | Retained entry-free ProjectDefault registry semantic identity; no entry or native authority | `tests/abi_tests.cpp` |
| `src/worker.h`, `src/worker.cpp` | Exact discovery, synchronous managed process/pipe session, complete wire deadlines, bounded stderr draining and failure cleanup/reap, locale-neutral protocol encoding, handshake, atomic WorkerLost observations, probe, render, and shutdown | `tests/abi_tests.cpp`, using `tests/mock_worker.cpp` for deterministic terminal, reap, synchronization, and timing behavior |
| `worker/templarity_worker/main.py`, `worker/package-manifest.json` | Separately installed exact-profile worker, the nine evidence-derived T1.2 requirements tuples, narrow reference-render error mapping, and authenticated implementation descriptor | `qualification/t3.3/verify.py`, `qualification/t3.5/verify.py`, `tests/abi_tests.cpp` |
| `src/abi.cpp` | C linkage, owned handles/errors/results, entry-free renderer lifecycle, bounded concurrent request admission and single-worker queueing, requirements, availability, probe, and render dispatch | `tests/abi_tests.cpp`, both linked smoke consumers |
| `src/v0_2.cpp` | Nine frozen ABI v0.2 functions, owned renderer/result/failure objects, amended generic-projection/backend authority split, strict native ingress including the finite JSON-number successor, policy dispatch, single operation-completion linearization, deadline/cancellation/close lifecycle, and private POSIX worker launch/framing/correlation/reap | `tests/v0_2_tests.cpp`, allocation/cancel fault injection in `tests/v0_2_fault_tests.cpp`, `tests/v0_2_lifecycle_tests.cpp`, historical `qualification/t4.5.4/verify.py` and `qualification/t4.5.7/verify.py`, current `qualification/json-number-v1/verify.py` |
| `src/native_formatter.h`, `src/native_dispatch.cpp`, `src/native_text.cpp` | Closed exact-source dispatch, bounded output, native observation, loop budget, and shared continuation | native ABI tests in `tests/v0_2_fault_tests.cpp`, and the model suites below |
| `src/gemma4.cpp`, `src/chatml.cpp`, `src/smollm3_preambles.h`, `src/mistral_legacy.cpp` | Gemma 4 standard/edge/Unsloth, SmolLM3, Qwen2.5, Qwen3 hybrid/Instruct-2507, and legacy Mistral/Mixtral formatting over the decoded JSON | ABI/worker/oracle checks in `qualification/t6/verify_gemma4.py`, `verify_gemma4_unsloth.py`, `verify_derived.py`, `verify_qwen3.py`, and `verify_legacy_text.py`; local native checks in `tests/v0_2_fault_tests.cpp` |
| `worker_v0_2/templarity_worker/` | Standalone production Jinja2/MarkupSafe engine and private length-prefixed worker module, with cumulative `strftime_now` and finite JSON-number successors; no Transformers, model, tokenizer, plugin, installer, filesystem-loader, or network dependency | historical real subprocess cases in `qualification/t4.5.4/verify.py`; helper cases in `qualification/time-helper-v1/verify.py`; current number/lock/real-ABI cases in `qualification/json-number-v1/verify.py` |
| `provisioning/provision.py`, `contracts/t4.5.6/support-policy.json`, `contracts/t4.5.6/release-lock.json` | Private install/maintenance operations, Linux x86_64 and CPython-minor support selection, exact per-minor closed wheel authentication/extraction, isolated environment staging, versioned marker ownership, and failure-atomic Linux publication/removal | 70-case full and 45-case positive-only `qualification/t4.5.6/verify.py`; historical 92/48-case T4.5.5 qualification at its exact predecessor revision |
| `provisioning/validate.cpp` | Prepublication readiness helper that drives two real renders through the existing ABI v0.2 worker handshake/self-test and persistent renderer | install/runtime-handoff cases in `qualification/t4.5.5/verify.py` |
| `cmake/TemplarityEmbeddedFallback.cmake`, `cmake/TemplarityProvision.cmake`, `cmake/TemplarityInstallProvision.cmake.in`, `cmake/TemplarityProvisionInstalled.cmake.in` | Embedded-parent registration/query, optional support-only registration for parent-owned interpreter selection, and self-locating maintenance for private `AUTO`, `REQUIRED`, and `OFF`. No configure/build-time Python discovery; the current install selects the cumulative JSON-number successor release lock | historical generic `EXCLUDE_FROM_ALL` parent, relocation, policy, staging, path-leak, and sanitizer cases in `qualification/t4.5.8/verify.py`; current install/real-ABI checks in `qualification/json-number-v1/verify.py` and `qualification/t5/verify.py` |
| `cmake/templarity.exports.map` | ELF shared-library export restriction to 16 legacy ABI v0.1 and nine ABI v0.2 symbols | installed export inspection in `qualification/release/verify.sh` |
| `CMakeLists.txt`, `cmake/TemplarityConfig.cmake.in`, `LICENSE_1_0.txt`, `COPYRIGHT.txt` | Standalone 1.0.0 install, package version and exported target; separate optional embedded fallback install | release-archive qualification, `qualification/t5/verify.py`, and historical T4.4/T4.5.8 packaging checks |

`qualification/t3.5/verify.py` is development qualification rather than a
production module. It authenticates the three retained T1.2 records and their
exercised equivalence, drives all 27 unique cases through the public C ABI, and
checks result/error publication, session reuse, and entry-free comparison
failure.

`tools/t4_5_2/contract_model.py` and `qualification/t4.5.2/verify.py` are
development-only executable models of the new ABI v0.2 logical contract. They
do not implement a public ABI or production worker. The normative document,
closed environment and error vocabularies, bounds, v2 schemas, fixtures,
expected report, complete verifier, and retained T4.5.1 evidence root are
authenticated by `contracts/t4.5.2/contract-manifest.json`.

`contracts/t4.5.3/templarity_v0_2_candidate.h` is the unchanged contract-local,
definition-only public ABI v0.2 artifact and is not installed. The production
source-tree wrapper is mechanically checked against it before qualification.
`qualification/t4.5.3/probes/c11.c`, `probes/cpp17.cpp`, and `verify.py` are
development-only compile and contract-model checks for every new declaration,
mapping, ownership/lifetime rule, lifecycle state, and retained T4.5.2 root.
The normative document and machine inventories are authenticated by
`contracts/t4.5.3/contract-manifest.json`; the later T4.5.4 implementation does
not modify those frozen files.

`contracts/t4.5.4/precedence-amendment.json` preserves the frozen T4.5.2 and
T4.5.3 roots byte-for-byte and replaces only their conflicting
Jinja-validation/backend-resolution order. `contracts/t4.5.4/private-worker-protocol.json` records the replaceable private
process protocol rather than a public ABI promise. The production source and
its direct tests are authenticated by
`contracts/t4.5.4/implementation-manifest.json`; the real-library/full-worker
inventory, independent expected report, environment observation, and verifier
are authenticated by `qualification/t4.5.4/evidence-manifest.json`.

`tools/t4_5_1` and `qualification/t4.5.1/verify.py` are development-only
compatibility-investigation tooling, not production modules or members of the
historical worker package. They compare the pinned Transformers reference with
an independently authenticated Jinja2/MarkupSafe-only candidate over retained,
additional parity, and closed named-bundle cases. The retained inputs,
environment delta, result, and evidence identity are under `contracts/t4.5.1`,
`fixtures/t4.5.1`, and `qualification/t4.5.1`. The T4.5.1 evidence verifier
also follows the existing profile and T1.2 evidence/contract/fixture manifests
to authenticate the retained probe, expected output, capture plan, and oracle
that the comparison reads.

`qualification/t4.1/consumer` is a standalone installed-boundary project, not
a source-tree production module. Its current T4.4 form uses only
`find_package(Templarity 1.0.0 EXACT CONFIG REQUIRED)`, the exported target,
and the public header. Its strict
C11 test exercises entry-free renderer creation, NativeOnly failure atomicity,
requirements and fallback-snapshot ownership, registry identity, and handle
cleanup; its C++17 test independently compiles, links, and runs. The ABI-layout
test records Linux x86_64 sizes, alignments, every concrete public-structure
field offset, all public `int32_t` alias widths, exact function-pointer types,
and numeric constants. All verify the static/shared compile-definition
boundary.

`qualification/t4.4/add_subdirectory` is a qualification-only C++ host
superproject. It links only `Templarity::templarity` from an arbitrary
relocated source tree and verifies that parent linkage/test policy does not
enable Templarity shared linkage, tests, installation, or packaging.
`qualification/t4.4/verify.py` checks the exact shared export/ELF surface and
the closed static/shared install and archive inventories.

`qualification/t4.5.8/parent` is the generic application-parent fixture for
the corrected embedded fallback install boundary. It uses only the public
CMake registration/query functions, links the static source-tree target,
connects the returned prerequisite to its normal build, and installs its own
ABI v0.2 consumer. `qualification/t4.5.8/verify.py` exercises fresh OFF, AUTO,
REQUIRED, `DESTDIR`, prefix-relocated, unbuilt-validator, standalone/embedded
option-combination, negative inventory, and ASan/UBSan configurations without
using host-project source. It also executes alternate relative GNUInstallDirs,
rejects absolute data/library/libexec destinations, and proves a caller-scope
top-level variable cannot bypass embedded relocation.

`tools/t4_3/package_bundles.py` is offline distribution tooling rather than a
native production module. It assembles and verifies the independently
versioned worker and development candidate archives from explicit exact inputs.
`tools/t4_3/qualify_development_bundle.py` runs retained qualification from an
extracted repository-free tree, and `qualification/t4.3/verify.py` exercises
the closed archive boundary and its focused negative cases.
