# Templarity

Templarity is an independent, bounded Hugging Face chat-template renderer
project. Phase T1 reference and registry-candidate tooling, T2.1's native
build/test skeleton and bounded core interfaces, Phase T3, T4.1 CMake
install/export qualification, T4.2 native-only package qualification, and T4.3
worker/development package qualification are complete. T4.2 is qualified by
its Linux x86_64 static/shared packages; T4.3 is qualified on Linux x86_64 with
external CPython 3.14.4.
The retained 27-case T1.2 Mistral/Mixtral evidence is reachable through the
current `AllowPython` C ABI with the exact separately installed worker. That
implementation and its T4.4 `1.0.0` packaging exercise are now classified as
the unreleased ABI v0.1 candidate, despite their existing numeric API/ABI and
SONAME values. They establish historical qualification evidence, not a stable
ABI or compatibility promise. T4.5.1 has established that the new production
fallback does not need Transformers: its independent Jinja2/MarkupSafe-only
candidate matched all 82 reference-parity cases and ten candidate-only
closed-bundle cases. T4.5.2 froze and qualified the generic logical contract
for ABI v0.2. T4.5.3 froze its definition-only public C ABI with numeric API
and ABI identities 2, three opaque objects, and nine versioned declarations.
T4.5.4 implements those declarations in the source-tree library together with
the production Jinja2/MarkupSafe-only worker and private Linux pipe/process
integration. Its real-library/full-worker qualification passes 124/124 cases,
and its positive-only reproducibility qualification passes 17/17. A
project-owner-approved T4.5.4 amendment preserves the frozen T4.5.2/T4.5.3
artifacts byte-for-byte while correcting only the conflicting boundary between
generic native validation, backend resolution, and Jinja-dependent validation;
the follow-up full qualification passes 132/132 cases. T4.5.5 is complete and implements
application-private environment provisioning with private
`AUTO`/`REQUIRED`/`OFF` install policy, closed offline or explicitly authorized
dependency inputs, failure-atomic rebuild, read-only status, and marker-gated
removal. Its final execution-backed qualification covers 92 full and 48
positive-only reproducibility cases. T4.5.6 is complete: the optional fallback
is qualified on Linux x86_64 with glibc 2.17 or newer for GIL-enabled
standard-ABI CPython 3.11 through 3.14, Jinja2 3.1.0
through 3.1.6, and MarkupSafe 3.0.3. All 28 dependency/interpreter cells run
through the real worker and ABI; see the [fallback support matrix](doc/FALLBACK_SUPPORT.md).
T4.5.7 and Phase T4.5 are complete. Its 98-case full and 22-case
positive-only qualification cover private worker ownership, reuse,
loss/restart, control EOF, abrupt owner death, bounded shutdown/reap,
deadlines, cancellation, close/drain, and resource accounting. The current
exact-commit integration trial produced one narrow CMake correction. T4.5.8
now separates standalone install/export/package rules from application-private
fallback support installed by an embedding parent. The generic
`EXCLUDE_FROM_ALL` parent fixture passes 48 full and 33 positive-only cases.
Vulformer has integrated ABI v0.2 on Linux with an exact submodule pin.
Ubuntu 22.04 LTS x86_64 is an explicit installation support target.
The Vulformer installation policy reuses compatible CPython. On-demand
acquisition of a pinned private interpreter requires an explicit, default-off
CMake option. `TEMPLARITY_FALLBACK_POLICY=OFF` selects native-only installation.
The destination-side installer passed local Ubuntu 22.04 x86_64
qualification in a Vulformer candidate. Vulformer delivery and its full
regression gate remain separate.
See [Phase T5](doc/PROJECT_PLAN.md#phase-t5-vulformer-integration).
Phase T6 plans CHAT coverage for eligible open-source releases supported by
Vulformer, with qualification by exact template, host tokenizer and feature.
The three admitted Mistral/Mixtral revisions pass the
[legacy text ABI v0.2 and host tokenizer checks](doc/LEGACY_TEXT_QUALIFICATION.md).
Two approved SmolLM3 and Qwen2.5 revisions pass scoped
[Apache-2.0 adaptation checks](doc/DERIVED_TEMPLATE_QUALIFICATION.md).
The five official Gemma 4 instruction revisions have
[scoped template and HF tokenizer qualification](doc/GEMMA4_TEMPLATE_QUALIFICATION.md).
See the [model coverage roadmap](doc/PROJECT_PLAN.md#phase-t6-open-source-model-coverage-and-extended-capabilities).
The current Python fallback additionally supports the narrowly qualified
`strftime_now(format)` Jinja global through a successor contract; the frozen
T4.5.2/T4.5.3 artifacts remain unchanged. See the
[time-helper amendment](doc/STRFTIME_NOW_AMENDMENT.md). Vulformer's current
Templarity pin includes this change.
The cumulative finite JSON-number successor also accepts standard decimal and
exponent spellings such as `1.0`, `-0.0`, and `1e-7` while retaining bounded
finite binary64 conversion. See the
[JSON-number amendment](doc/JSON_NUMBER_AMENDMENT.md).
ABI v0.2 retains a Python-free native core plus an optional,
Templarity-provisioned, application-private Jinja fallback. See the
[ABI v0.2 direction](doc/ABI_V0_2_DIRECTION.md). The remaining T2 native-
formatter work is paused. Windows build, package, extraction, PE, and runtime
qualification have not been performed. By
project-owner decision, Windows support belongs to a future Windows integration
phase coordinated with Vulformer rather than to T4.2. No production native
formatter or accepted native registry entry has been implemented.

Project documents:

- [Project plan](doc/PROJECT_PLAN.md)
- [First reference-profile qualification](doc/REFERENCE_PROFILE_QUALIFICATION.md)
- [Frozen T0.1 profile manifest](profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json)
- [Retained T0.1 qualification evidence](qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json)
- [Frozen logical request/result contract](doc/REQUEST_RESULT_CONTRACT.md)
- [T0.2 contract manifest](contracts/t0.2/contract-manifest.json)
- [T0.2 logical bounds](contracts/t0.2/bounds.json)
- [Frozen T0.3 error, ABI, and worker contract](doc/ERROR_ABI_WORKER_CONTRACT.md)
- [ABI v0.2 and managed Jinja fallback direction](doc/ABI_V0_2_DIRECTION.md)
- [T4.5.1 Jinja2-only compatibility qualification](doc/T4_5_1_JINJA_COMPATIBILITY.md)
- [ABI v0.2 logical render contract](doc/ABI_V0_2_LOGICAL_CONTRACT.md)
- [T4.5.2 contract manifest](contracts/t4.5.2/contract-manifest.json)
- [Definition-only ABI v0.2 public C contract](doc/ABI_V0_2_C_CONTRACT.md)
- [T4.5.3 ABI contract manifest](contracts/t4.5.3/contract-manifest.json)
- [Effective ABI v0.2 precedence amendment](contracts/t4.5.4/precedence-amendment.json)
- [Production ABI v0.2 source-tree header](include/templarity/templarity_v0_2.h)
- [Private ABI v0.2 worker implementation](doc/PRIVATE_V0_2_WORKER.md)
- [Private fallback provisioning](doc/PRIVATE_FALLBACK_PROVISIONING.md)
- [Optional fallback support matrix](doc/FALLBACK_SUPPORT.md)
- [T4.5.4 implementation manifest](contracts/t4.5.4/implementation-manifest.json)
- [T4.5.4 qualification evidence](qualification/t4.5.4/evidence-manifest.json)
- [T4.5.7 private lifecycle qualification](doc/WORKER_LIFECYCLE_QUALIFICATION.md)
- [T4.5.8 embedded fallback install contract](contracts/t4.5.8/embedded-install-contract.json)
- [T4.5.8 implementation manifest](contracts/t4.5.8/implementation-manifest.json)
- [T4.5.8 qualification evidence](qualification/t4.5.8/evidence-manifest.json)
- [Effective `strftime_now` successor contract](contracts/time-helper-v1/contract.json)
- [Time-helper predecessor release lock](contracts/time-helper-v1/release-lock.json)
- [Time-helper predecessor qualification](qualification/time-helper-v1/verify.py)
- [Effective finite JSON-number successor contract](contracts/json-number-v1/contract.json)
- [Current private fallback release lock](contracts/json-number-v1/release-lock.json)
- [Finite JSON-number qualification](qualification/json-number-v1/verify.py)
- [Pre-release native ABI status](doc/ABI_COMPATIBILITY.md)
- [Implemented ABI v0.1 C API guide](doc/C_API.md)
- [External Doxygen C API reference](doc/C_API_REFERENCE.dox)
- [Implemented ABI v0.1 public C header](include/templarity/templarity.h)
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
- [T3.5 public-ABI oracle qualification](qualification/t3.5/verify.py)
- [Native source map](doc/CODEMAP.md)
- [Native-only package notes](doc/NATIVE_PACKAGING.md)
- [Worker/development package notes](doc/WORKER_DEVELOPMENT_PACKAGING.md)
- [Contribution policy](CONTRIBUTING.md)

The native library builds offline with CMake and has no external dependencies:

```sh
tools/run_with_deadline.sh 10m \
  cmake -S . -B build-debug -G Ninja -DCMAKE_BUILD_TYPE=Debug
tools/run_with_deadline.sh 10m cmake --build build-debug
tools/run_with_deadline.sh 10m \
  ctest --test-dir build-debug -j "$(nproc)" \
  --output-on-failure --no-tests=error
```

The current pre-release native library can also be installed into a local CMake
prefix.
Static and shared installations must use separate prefixes; set
`TEMPLARITY_BUILD_SHARED=ON` for the shared form.

```sh
tools/run_with_deadline.sh 10m \
  cmake -S . -B build-install -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DTEMPLARITY_BUILD_TESTS=OFF \
  -DTEMPLARITY_ENABLE_PACKAGING=OFF \
  -DCMAKE_INSTALL_PREFIX=/path/to/templarity-prefix
tools/run_with_deadline.sh 10m cmake --build build-install
tools/run_with_deadline.sh 10m cmake --install build-install
```

Top-level install defaults to private fallback policy `AUTO`. Without an
explicit closed wheelhouse or explicit acquisition authorization, failure to
provision remains a successful native-only install. Select `OFF` to avoid all
install-time Python discovery and execution, or `REQUIRED` to make a validated
fallback mandatory. The exact application-private root and other private
installer options are described in
[Private fallback provisioning](doc/PRIVATE_FALLBACK_PROVISIONING.md).
`TEMPLARITY_ENABLE_INSTALL` now controls only the standalone library, header,
export, and package metadata. Top-level defaults preserve the prior behavior
by also enabling `TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL`; either facility
can be disabled independently.

An independent consumer needs only the installed package and public target:

```cmake
cmake_minimum_required(VERSION 3.16)
project(TemplarityConsumer LANGUAGES C)

find_package(Templarity 1.0.0 EXACT CONFIG REQUIRED)
add_executable(consumer main.c)
target_link_libraries(consumer PRIVATE Templarity::templarity)
```

Point `Templarity_DIR` at
`/path/to/templarity-prefix/lib/cmake/Templarity` when configuring the
consumer. The current candidate's config-version metadata provides same-major
compatibility and rejects major 2; exact `1.0.0` lookup remains supported.
This records the implemented ABI v0.1 package behavior and is not a promise
that ABI v0.2 will preserve these package or SONAME identities.
T4.1 qualified relocated local static and shared install trees with six files,
and the historical T4.2 `0.1.0` packages intentionally added the two license
files. T4.4 retains eight installed files for static linkage and adds the
standard `libtemplarity.so` -> `libtemplarity.so.1` ->
`libtemplarity.so.1.0.0` chain for a ten-member shared tree.

The installed `find_package` path remains supported for independent
consumers. Vulformer pins an exact Templarity Git commit as a submodule and
includes it with CMake `add_subdirectory()`. Its source composition uses the
following form:

```cmake
add_subdirectory(external/templarity EXCLUDE_FROM_ALL)
target_link_libraries(vulformer PRIVATE Templarity::templarity)
```

Static linkage is the integration default. Parent `BUILD_SHARED_LIBS` and
`BUILD_TESTING` do not enable Templarity shared linkage or tests. An embedding
parent that wants only its application-private fallback support uses the
following closed interface after `add_subdirectory()`:

```cmake
set(TEMPLARITY_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_ENABLE_PACKAGING OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL ON CACHE BOOL "" FORCE)
add_subdirectory(external/templarity templarity-build EXCLUDE_FROM_ALL)

templarity_get_embedded_fallback_install_info(
  OUT_ENABLED templarity_fallback_enabled
  OUT_MANAGED_ROOT_RELATIVE templarity_fallback_root_relative
  OUT_PREREQUISITE_TARGET templarity_fallback_prerequisite
  OUT_MAINTENANCE_MODULE_RELATIVE templarity_maintenance_module_relative)
templarity_register_embedded_fallback_install()
add_dependencies(application_target "${templarity_fallback_prerequisite}")
target_link_libraries(application_target PRIVATE Templarity::templarity)
```

The registration function must be called from the parent's non-excluded
directory. The query returns only the prefix-relative opaque root, prerequisite
target `templarity_embedded_fallback_prerequisite`, and prefix-relative
maintenance-module location. With default GNUInstallDirs these paths are
`share/Templarity/private-fallback-v0.2` and
`lib/cmake/Templarity/TemplarityProvisionInstalled.cmake`. Relative alternatives
such as `lib64` are reflected in the returned values. Empty, absolute, or
parent-traversing data, library, and libexec install directories are rejected
when embedded fallback support is enabled. The parent resolves the returned
root against its actual installation prefix and passes it unchanged to ABI
v0.2. It does not inspect the root's internal Python layout.
Top-level classification and any explicit fallback destination are captured
while Templarity configures its own directory; caller-scope variables after
`add_subdirectory()` cannot alter registration policy.
`cmake --install --prefix` may differ from the configure-time prefix.
Configure and normal build never discover or execute Python; the returned
prerequisite only builds the native validator.

The historical T4.3 independently versioned worker candidate carries the
unchanged worker wheel, exact rebuilt Transformers wheel, exact frozen runtime wheelhouse,
hash-locks, licenses/NOTICE status, SPDX 2.3 SBOM, and unsigned provenance. Its
development companion carries the closed validator/fixture tree and five exact
qualification wheels, and depends on the worker archive without duplicating
runtime wheels. Neither changes the native-only package or makes Python a
native dependency. See the
[worker/development package notes](doc/WORKER_DEVELOPMENT_PACKAGING.md).

Linux x86_64 static and shared native archives can be created from separate
Release build trees with the standard CPack Archive generator:

```sh
tools/run_with_deadline.sh 10m \
  cmake -S . -B build-package-static -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DTEMPLARITY_BUILD_TESTS=OFF \
  -DTEMPLARITY_BUILD_SHARED=OFF
tools/run_with_deadline.sh 10m cmake --build build-package-static
tools/run_with_deadline.sh 10m \
  cpack --config build-package-static/CPackConfig.cmake
```

The historical ABI v0.1 T4.4 Linux qualification names are
`templarity-1.0.0-linux-x86_64-static.tar.gz` and
`templarity-1.0.0-linux-x86_64-shared.tar.gz`. They contain only the native
library, public header, relocatable CMake metadata, `LICENSE_1_0.txt`, and
`COPYRIGHT.txt`. They do not contain Python, the worker, fixtures, evidence,
model material, tests, internal source, or an accepted native registry entry.
Generated archives are qualification outputs and are not committed or
published by this repository.

The first frozen reference profile identifies the exact audited Transformers
source revision, CPython/Jinja environment, bounded observable helper surface,
and a platform-specific qualification lock. T3.3 packages a separately
installed worker for that exact profile; the profile itself remains evidence,
not a formatter, tokenizer, or inference integration.

T0.2 freezes the logical request, successful result, host-tokenization,
normalizer, processor identity, capability, correlation, bounds, and
host-ownership contracts. T0.3 froze exact errors, capability bits, the then-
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

T3 preceded the remaining T2 work so that a Python-enabled ABI v0.1 candidate
could become useful before native formatters are available. T3.1--T3.4 add the common
bounded request front end, immutable requirements, entry-free registry,
renderer lifecycle, exact worker package and deterministic discovery, bounded
local process/pipe protocol, tuple-specific probe, and the first synchronous
`AllowPython` render, plus bounded concurrent admission and worker queuing,
complete monotonic operation deadlines, no-retry WorkerLost invalidation and
later explicit restart, close-status propagation, result correlation, and
locale-neutral protocol integers. T3.5 authenticates the three admitted exact
T1.2 records and their exercised equivalence, advertises only their nine
requirements tuples, and qualifies the 27 unique cases as 17 successes and ten
stable reference errors through the public C ABI. That historical path requires
the separately installed exact worker selected through PackageRelative or
ExplicitExecutable discovery; an arbitrary system Python is never searched or
accepted. The executable worker path is qualified on Linux x86_64. ABI v0.2
replaces this deployment model with a Templarity-owned application-private
environment, install/rebuild/status/remove operations, and a generic bounded
Jinja/context interface. Transformers is a development/reference oracle by
default, not a production Jinja dependency.
With no native entry or formatter, `CompareWithPython` fails closed as
`UnsupportedTemplate` before worker startup. Full native/Python comparison is
scheduled with the first native formatter rather than represented as an
implemented comparison facility.

Templarity-created source, public headers, build definitions, documentation,
tests, and qualification tooling are licensed under the
[Boost Software License 1.0](LICENSE_1_0.txt) (`BSL-1.0`). Copyright is stated
in [COPYRIGHT.txt](COPYRIGHT.txt), and contributions follow
[CONTRIBUTING.md](CONTRIBUTING.md). This project license does not relicense
third-party material. Final archive naming remains a release decision. The
current `1.0.0`, numeric ABI 1, same-major CMake behavior, and
SONAME/SOVERSION 1 are retained ABI v0.1 candidate facts, not a formal release
or compatibility commitment, as recorded in the
[pre-release ABI status](doc/ABI_COMPATIBILITY.md).
Model-template material is governed separately by the Apache-2.0-only initial
allowlist and exact file-level provenance policy in the project plan; Gemma 3
and Llama 3.x are explicitly excluded from official support.
