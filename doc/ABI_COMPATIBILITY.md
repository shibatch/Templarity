# Pre-release native ABI status

The implemented public C interface is the unreleased ABI v0.1 candidate. Its
header and T0.3 contract use numeric `TEMPLARITY_API_VERSION == 1` and
`TEMPLARITY_ABI_VERSION == 1`, and the T4.4 packaging exercise used native
version `1.0.0` and `SOVERSION 1`. Those are exact historical implementation
and qualification facts. They do not constitute a formal stable-ABI v1 release
or a compatibility promise.

The public declaration and observable candidate behavior in
[`templarity.h`](../include/templarity/templarity.h) are unchanged by this
reclassification. Consumers of the current source should start with the
[implemented C API guide](C_API.md); the
[external Doxygen reference](C_API_REFERENCE.dox) documents every declaration
without modifying the header. T4.5.3 separately froze the definition-only
[ABI v0.2 public C contract](ABI_V0_2_C_CONTRACT.md); its contract-local header
is not installed or implemented. The broader architecture is recorded in
[ABI v0.2 and managed Jinja fallback](ABI_V0_2_DIRECTION.md).

## Version identities

The native package version, C API version, C ABI version, compatibility-profile
identity, registry semantic identity, worker version, and development-package
version are independent. The historical ABI v0.1 candidate has:

- `TEMPLARITY_API_VERSION == 1`;
- `TEMPLARITY_ABI_VERSION == 1`;
- shared-library `VERSION 1.0.0` and `SOVERSION 1`; and
- Linux SONAME `libtemplarity.so.1`.

The worker and development packages remain independently versioned at `0.1.0`.

The definition-only ABI v0.2 contract independently sets
`TEMPLARITY_V0_2_API_VERSION == 2` and
`TEMPLARITY_V0_2_ABI_VERSION == 2`, with exactly nine
`templarity_v0_2_` declarations. Those numbers mean the second public API and
binary-layout generation; they do not decide a package version, SONAME,
SOVERSION, or stable-ABI promise.

## Compatibility policy

There is no compatibility obligation from ABI v0.1 to ABI v0.2. The next ABI
may replace the current functions, structures, values, worker boundary,
package-version behavior, and SONAME/SOVERSION. It must use new versioned
contracts rather than editing the retained T0.2/T0.3 artifacts in place.
Formal stable ABI and future-version compatibility policy will be decided only
after ABI v0.2 is implemented and qualified. The definition-only T4.5.3
contract therefore creates an implementation target, not a compatibility
promise for a shipped library.

## API revision policy

A documentation clarification that changes no public declaration or
externally observable meaning does not change the candidate's numeric values.
This rule does not promote those values to a stable release. ABI v0.2 has its
own consumer-detectable numeric API/ABI identities and exact-size T4.5.3
structure rule; no forward-compatible extension tail is accepted by this
definition.

Native package version, API version, and ABI version are independent and need
not advance together or have equal numeric values. The worker, compatibility
profiles, and registry semantics continue to use their own identities.

The current installed CMake metadata uses same-major compatibility. Consumers
may request the candidate exactly:

```cmake
find_package(Templarity 1.0.0 EXACT CONFIG REQUIRED)
```

or exercise the candidate's current 1.x config-version behavior. This is a
qualification fact, not a promise that ABI v0.2 will preserve these identities.

## Historical ABI v0.1 symbol baseline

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
records the current classification rather than duplicating that contract. The
16-symbol list is a retained regression baseline, not a symbol set that ABI
v0.2 must preserve.
