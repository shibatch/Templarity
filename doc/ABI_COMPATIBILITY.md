# Native ABI compatibility

Templarity native release `1.0.0` adopts the existing public C ABI v1 as the
first stable ABI. The T4.4 audit found no defect or contradiction that requires
changing the candidate ABI frozen by T0.3. Stabilization therefore changes no
public declaration or observable meaning in
[`templarity.h`](../include/templarity/templarity.h).
Consumers should start with the [C API v1 guide](C_API.md); the
[external Doxygen reference](C_API_REFERENCE.dox) documents every frozen
declaration without modifying the header.

## Version identities

The native package version, C API version, C ABI version, compatibility-profile
identity, registry semantic identity, worker version, and development-package
version are independent. Native `1.0.0` has:

- `TEMPLARITY_API_VERSION == 1`;
- `TEMPLARITY_ABI_VERSION == 1`;
- shared-library `VERSION 1.0.0` and `SOVERSION 1`; and
- Linux SONAME `libtemplarity.so.1`.

The worker and development packages remain independently versioned at `0.1.0`.

## Compatibility policy

Later ABI-compatible native releases in the 1.x series preserve the existing
16 public functions, signatures, calling convention, ownership, lifetime,
thread-safety, status/detail values, structure fields, version/size handling,
and meanings. Existing valid inputs and declared compatibility-profile
semantics do not change within ABI v1.

A compatible addition uses a new function or an existing size/version
extension mechanism exactly as permitted by the frozen contract. Existing
structure fields and enum values are not removed, reordered, retyped, or
reinterpreted. A breaking public ABI change requires a new ABI major, a new
SONAME/SOVERSION, and an explicit project-owner decision.

## API revision policy

A documentation clarification that changes no public declaration or
externally observable meaning changes neither `TEMPLARITY_API_VERSION` nor
`TEMPLARITY_ABI_VERSION`. A future source-level public addition must advance
`TEMPLARITY_API_VERSION` so source consumers can detect the added API. It may
retain ABI v1 only when the addition is ABI-compatible under the rules above.
A breaking binary change advances the ABI major and SONAME/SOVERSION.

Native package version, API version, and ABI version are independent and need
not advance together or have equal numeric values. The worker, compatibility
profiles, and registry semantics continue to use their own identities.

Installed CMake metadata uses same-major compatibility. Consumers may request
the release exactly:

```cmake
find_package(Templarity 1.0.0 EXACT CONFIG REQUIRED)
```

or request compatible 1.x behavior through normal config-version semantics.
The 1.x package does not claim compatibility with 2.x.

## Stable symbol baseline

The shared-library baseline contains exactly these 16 C symbols and no
internal C++ export:

```text
templarity_error_get_info
templarity_error_release
templarity_fallback_requirements_get_info
templarity_fallback_requirements_release
templarity_fallback_snapshot_get_info
templarity_fallback_snapshot_get_requirements
templarity_fallback_snapshot_release
templarity_renderer_close
templarity_renderer_create
templarity_renderer_create_requirements
templarity_renderer_get_fallback_info
templarity_renderer_probe_fallback
templarity_renderer_release
templarity_renderer_render
templarity_render_result_get_info
templarity_render_result_release
```

The normative ownership, failure atomicity, threading, extension, lifecycle,
and worker meanings remain in
[`ERROR_ABI_WORKER_CONTRACT.md`](ERROR_ABI_WORKER_CONTRACT.md). This document
records the release compatibility policy rather than duplicating that contract.
