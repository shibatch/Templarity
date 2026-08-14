# Templarity implemented C API (ABI v0.1 candidate)

This guide is the consumer entry point for the currently implemented C API.
The project now classifies it as the unreleased ABI v0.1 candidate, despite
the existing numeric `TEMPLARITY_API_VERSION == 1`,
`TEMPLARITY_ABI_VERSION == 1`, package version `1.0.0`, and SONAME 1. Those
values and the behavior documented here are retained historical facts, not a
stable-v1 release or a compatibility promise. ABI v0.2 may replace this API;
see the [approved ABI v0.2 direction](ABI_V0_2_DIRECTION.md).

This guide explains how to call the API safely without requiring readers to reconstruct
the rules from the project plan or qualification artifacts. The
[public header](../include/templarity/templarity.h) is the compile-checkable
declaration. The frozen
[T0.3 error, ABI, and worker contract](ERROR_ABI_WORKER_CONTRACT.md) is
normative for C ownership, lifecycle, threading, errors, limits, and fallback
behavior, and the frozen
[T0.2 request/result contract](REQUEST_RESULT_CONTRACT.md) is normative for the
logical JSON request, result, and host-tokenization contract. If this guide
disagrees with either normative contract, the normative contract controls and
the disagreement is a documentation defect.

The companion [external Doxygen reference](C_API_REFERENCE.dox) associates
documentation with every public declaration while leaving the frozen header
unchanged.

## Scope and version identities

The implemented candidate defines the externally observable behavior of the
public C declarations: values, structure layout and extension rules, calling
convention, ownership, lifetime, failure publication, threading, and renderer
state behavior. It does not stabilize an internal implementation, registry
contents, model-specific support, worker implementation identity, transport
framing, queue data structure, or qualification evidence.

The following identities are deliberately independent:

- `TEMPLARITY_API_VERSION` identifies the source-level public C API revision;
- `TEMPLARITY_ABI_VERSION` identifies the binary layout and calling contract;
- the native package has its own release version, currently `1.0.0`;
- the optional worker and development packages have their own versions;
- each compatibility profile has its own semantic identity; and
- registry and worker protocol identities have separate contracts.

A documentation clarification that changes no declaration or externally
observable meaning does not change the candidate's numeric values. This does
not promote them to a stable release. ABI v0.2 has no compatibility obligation
to this candidate and will define its own consumer-detectable revision,
extension, and SONAME/SOVERSION policy. Native package, API, and ABI version
numbers remain independent.

## Linking and integration

Static and shared libraries expose the same semantic API. Shared-library
visibility and import/export details are expressed by `TEMPLARITY_API`, and
`TEMPLARITY_CALL` fixes the calling convention. C++ consumers receive C
linkage from the header.

The intended Vulformer integration pins an exact Templarity Git submodule
commit and uses the source-tree target:

```cmake
add_subdirectory(external/templarity EXCLUDE_FROM_ALL)
target_link_libraries(vulformer PRIVATE Templarity::templarity)
```

Static linkage is the initial integration default. A parent project's
`BUILD_SHARED_LIBS` and `BUILD_TESTING` do not implicitly change Templarity's
linkage or enable its tests. Independent installed consumers may instead use:

```cmake
find_package(Templarity 1.0.0 EXACT CONFIG REQUIRED)
target_link_libraries(consumer PRIVATE Templarity::templarity)
```

These source-checkout documents are not currently part of the closed native
archive inventory. Adding a documentation payload to native packages requires
a separate packaging decision.

## Handles and ownership

The API has five opaque handle types:

| Handle | Created by | Owner and release |
|---|---|---|
| `templarity_renderer` | `templarity_renderer_create()` | Caller; `templarity_renderer_release()` |
| `templarity_render_result` | successful `templarity_renderer_render()` | Caller; `templarity_render_result_release()` |
| `templarity_error` | a failing call when non-null `out_error` is supplied | Caller; `templarity_error_release()` |
| `templarity_fallback_requirements` | `templarity_renderer_create_requirements()` | Caller; `templarity_fallback_requirements_release()` |
| `templarity_fallback_snapshot` | fallback probe or lookup | Caller; `templarity_fallback_snapshot_release()` |

Each handle must be released through the same Templarity library instance that
created it. Result, error, requirements, and snapshot handles are immutable.
Their getters may be used concurrently for immutable reads. A release must not
race another use of the same handle.

Two getters return borrowed requirements handles:

- `templarity_fallback_snapshot_get_requirements()` returns a handle owned by
  the snapshot; and
- `templarity_error_get_info()` may return a handle owned by the error.

Do not release either borrowed handle. It remains valid only until its owning
snapshot or error is released.

## String and information values

`templarity_string_view` is a pointer and byte count. It is never implicitly
NUL-terminated. `{NULL, 0}` represents an empty value only where that field
permits empty; `{NULL, nonzero}` is invalid. A nonzero textual view points to
readable UTF-8 bytes for the required lifetime.

`templarity_optional_string` distinguishes three logical states:

- `TEMPLARITY_PRESENCE_ABSENT`: a member was absent;
- `TEMPLARITY_PRESENCE_NULL`: an explicit logical null; and
- `TEMPLARITY_PRESENCE_VALUE`: a present value, which may be empty only where
  the field permits it.

The nullable fields in `templarity_render_result_info` and the processor
identity in `templarity_requirements_info` permit only Null or a non-empty
Value. They do not use Absent or a present empty value.

`templarity_information_string` describes knowledge rather than logical JSON
presence:

- `TEMPLARITY_INFORMATION_NOT_APPLICABLE`: the information does not apply;
- `TEMPLARITY_INFORMATION_UNKNOWN`: no value is available; and
- `TEMPLARITY_INFORMATION_AVAILABLE`: a value is available.

NotApplicable and Unknown carry `{NULL, 0}`. Available identity fields are
non-empty. This distinction matters for registry and worker observations.

### Input and returned-view lifetime

Caller-owned configuration, request structures, and referenced bytes are
borrowed only for the synchronous call. The caller must keep them readable and
must not mutate them until the call returns. Any value retained by Templarity
is deep-copied before return; later mutation or release of caller storage does
not change a renderer or requirements handle.

Getter output structures remain caller-owned, but every pointer view inside a
successful getter result is borrowed from the immutable source handle. Those
views remain valid until that result, error, requirements, or snapshot handle
is released. Copy bytes that must outlive the handle.

## Versioned structure initialization

Every versioned public structure begins with `struct_size`, `abi_version`, and
a reserved word. Initialize structures with all bytes zero, then set the size
and ABI version:

```c
templarity_render_result_info info = {0};
info.struct_size = sizeof(info);
info.abi_version = TEMPLARITY_ABI_VERSION;
```

Set every named reserved field to zero. A structure smaller than the v1 size,
an unsupported ABI version, or any nonzero named reserved field is rejected.
A larger structure is accepted by the ABI v0.1 candidate only when every
extension byte beyond the v1 structure is zero. This makes zero-extension
explicit; it does not allow an older implementation to interpret an unknown
nonzero field.

`templarity_renderer_config` contains a nested `templarity_limits_v1`, so the
nested structure also needs its own size and ABI version. A zero limit value
selects the portable default; a nonzero value may lower but never raise the
hard maximum.

Initialize a getter output structure before every getter call. On success, the
library publishes one complete value. On failure it publishes no borrowed
view. If the output structure itself passes prefix validation, the getter
clears it before validating the source handle.

## Failure-atomic output publication

Functions that create a primary handle require its output pointer.
`out_error` is optional. At entry, every non-null handle-output location is set
to null before other argument validation.

- Success returns `TEMPLARITY_STATUS_OK`, publishes exactly one complete
  primary handle, and leaves `out_error` null.
- Failure with a non-null `out_error` leaves the primary handle null and
  normally publishes one independently owned error handle.
- If allocating that error fails, the call returns
  `TEMPLARITY_STATUS_OUT_OF_MEMORY` and leaves `out_error` null.
- Failure with a null `out_error` returns the original status and performs no
  error allocation.

There is no global or thread-local last-error object. Always release a
published error handle, and do not expect one in the emergency out-of-memory
case.

## Renderer lifecycle and threading

A renderer has three states:

```text
create succeeds -> Open -> close begins -> Closing -> close completes -> Closed
```

Creation validates and deep-copies configuration and authenticates the
registry before publishing the renderer. It does not start the optional
worker.

While Open, one renderer may accept concurrent requirements creation, probes,
and renders. Render/request admission is bounded by `concurrent_renders`.
One worker session processes one operation at a time; additional admitted
worker operations use a bounded renderer-owned queue. Reaching either limit
returns `TEMPLARITY_STATUS_QUEUE_SATURATED` with the corresponding detail. The
API does not expose or stabilize the internal queue or lock implementation.

The first `templarity_renderer_close()` atomically changes Open to Closing,
stops new render, requirements, and probe admission, drains already admitted
operations, performs bounded worker shutdown, and reaches Closed even when
shutdown reports a worker failure. Concurrent close calls join the same close
and receive the same final status. Close on Closed succeeds and is idempotent.
Non-probing fallback lookup remains available from retained observations while
Closing or Closed.

`templarity_renderer_release()` consumes the renderer. If needed, it performs
the same bounded close, frees the handle, and returns the close status. It has
no error-object output. Release must not race any other operation using the
renderer. Call close when an error object or explicit shutdown point is useful;
call release exactly once to destroy the renderer in all cases.

Result, error, requirements, and snapshot release functions are nonblocking,
cannot fail, accept null as a no-op, and must not race another use of the same
handle.

## Render and fallback policies

Every `templarity_render_request` explicitly selects one fallback policy. A
renderer configuration has no default and never substitutes another policy.

- `TEMPLARITY_FALLBACK_NATIVE_ONLY` (`NativeOnly`) permits only an authenticated verified
  native formatter. Lack of a suitable formatter fails without worker
  contact.
- `TEMPLARITY_FALLBACK_ALLOW_PYTHON` (`AllowPython`) permits Python fallback when native
  dispatch cannot satisfy the request. It may lazily discover, start,
  handshake, and use the separately installed exact worker.
- `TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON` (`CompareWithPython`) is a development policy. It
  requires native and Python outcomes to agree under the frozen comparison
  rules and publishes no result on mismatch.

No policy implies that a native formatter, registry entry, or worker is
present. Callers must handle support and availability statuses normally.

### Requirements and availability

`templarity_renderer_create_requirements()` strictly validates a complete
request and creates an immutable requirements tuple containing:

```text
compatibility profile
render-input normalizer identity
processor identity or null
Templarity-derived required capability bits
```

The host never authors the capability mask. A requirements handle is only a
query key; rendering reparses and independently derives the request and does
not treat prior readiness as authorization.

`templarity_renderer_probe_fallback()` may wait for worker discovery, startup,
handshake, and self-test. For a valid handle it normally returns Ok with a
snapshot for both ready and non-ready availability states. A non-ready state
is an observation, not by itself a probe-call error.

`templarity_renderer_get_fallback_info()` is non-probing. It never starts or
contacts a worker. If no current observation is retained for the exact tuple,
it returns Ok with Unknown generation 0. It remains usable during Closing and
Closed, provided it does not race renderer release.

A snapshot is immutable historical evidence. Its generation, session
identity, and state do not promise that the worker will remain live or that a
later render will succeed. Worker loss, observation replacement, or eviction
does not mutate an existing snapshot.

## Requests, results, and host tokenization

`templarity_render_request` carries two typed outer-call values and one bounded
JSON envelope:

- `compatibility_profile` selects the exact semantic profile;
- `fallback_policy` selects backend policy; and
- `request_json` conforms to `templarity.render-request.v1`.

The JSON contains messages, template bundle and selection, authenticated
normalizer/processor/tokenizer identities, special-token facts, and other
closed logical inputs. See the
[request/result contract](REQUEST_RESULT_CONTRACT.md) and its schemas for the
complete shape. Templarity strictly validates UTF-8, JSON, bounds, schema,
semantics, identities, selection, and derived capabilities before backend
dispatch.

A successful immutable result contains complete rendered UTF-8 and a
`templarity.tokenization-contract.v1` JSON value. The host owns tokenization,
media processing, final token-ID validation, model execution, and inference.
Templarity does not return token IDs or perform inference.

## Status, detail, and diagnostics

The numeric status and detail values in the public header and
[`status-details.json`](../contracts/t0.3/status-details.json) are exact ABI
v0.1 candidate values. Use both `status` and `detail` for programmatic
classification when calling that implementation. Some
fallback- and worker-related errors also own the exact requirements tuple and
observed fallback state; inspect `has_fallback_requirements` before using the
borrowed pointer.

`diagnostic` is bounded valid UTF-8 intended for people. Its prose is not
stable and must not be parsed, matched, or used as a programmatic contract.

## Example: NativeOnly render and cleanup

This strict C11 example accepts a complete request from its caller. It does not
assume that native dispatch succeeds. Both success and every ordinary failure
release their published handles.

```c
#include <templarity/templarity.h>

#include <stddef.h>

static templarity_string_view view(const char *data, size_t size) {
  templarity_string_view value = {data, size};
  return value;
}

static void inspect_error(const templarity_error *error) {
  templarity_error_info info = {0};
  if (error == NULL) {
    return;
  }
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_ABI_VERSION;
  if (templarity_error_get_info(error, &info) == TEMPLARITY_STATUS_OK) {
    /* Branch on info.status and info.detail; do not parse info.diagnostic. */
    (void)info.status;
    (void)info.detail;
  }
}

templarity_status_code example_native_only(const char *request_json,
                                            size_t request_json_size,
                                            const char *profile,
                                            size_t profile_size) {
  templarity_renderer_config config = {0};
  templarity_render_request request = {0};
  templarity_renderer *renderer = NULL;
  templarity_render_result *result = NULL;
  templarity_error *error = NULL;
  templarity_status_code render_status;
  templarity_status_code close_status;
  templarity_status_code release_status;

  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_ABI_VERSION;
  config.worker_discovery = TEMPLARITY_WORKER_DISABLED;
  config.registry_source = TEMPLARITY_REGISTRY_PROJECT_DEFAULT;
  config.limits.struct_size = sizeof(config.limits);
  config.limits.abi_version = TEMPLARITY_ABI_VERSION;

  render_status = templarity_renderer_create(&config, &renderer, &error);
  if (render_status != TEMPLARITY_STATUS_OK) {
    inspect_error(error);
    templarity_error_release(error);
    return render_status;
  }

  request.struct_size = sizeof(request);
  request.abi_version = TEMPLARITY_ABI_VERSION;
  request.request_json = view(request_json, request_json_size);
  request.compatibility_profile = view(profile, profile_size);
  request.fallback_policy = TEMPLARITY_FALLBACK_NATIVE_ONLY;

  render_status = templarity_renderer_render(renderer, &request, &result, &error);
  if (render_status == TEMPLARITY_STATUS_OK) {
    templarity_render_result_info info = {0};
    info.struct_size = sizeof(info);
    info.abi_version = TEMPLARITY_ABI_VERSION;
    if (templarity_render_result_get_info(result, &info) == TEMPLARITY_STATUS_OK) {
      /* Copy info.rendered_utf8 before releasing result if it must outlive result. */
      (void)info.rendered_utf8;
      (void)info.tokenization_contract_json;
    }
  } else {
    inspect_error(error);
  }
  templarity_render_result_release(result);
  templarity_error_release(error);

  error = NULL;
  close_status = templarity_renderer_close(renderer, &error);
  inspect_error(error);
  templarity_error_release(error);
  release_status = templarity_renderer_release(renderer);

  if (render_status != TEMPLARITY_STATUS_OK) {
    return render_status;
  }
  return close_status != TEMPLARITY_STATUS_OK ? close_status : release_status;
}
```

## Example: Probe Python fallback

Package-relative discovery may produce any documented availability state; it
does not assume that a worker is installed. The requirements returned by the
snapshot getter are borrowed and are deliberately not released.

```c
#include <templarity/templarity.h>

#include <stddef.h>

static templarity_string_view view(const char *data, size_t size) {
  templarity_string_view value = {data, size};
  return value;
}

templarity_status_code example_probe_fallback(const char *request_json,
                                               size_t request_json_size,
                                               const char *profile,
                                               size_t profile_size) {
  templarity_renderer_config config = {0};
  templarity_render_request request = {0};
  templarity_renderer *renderer = NULL;
  templarity_fallback_requirements *requirements = NULL;
  templarity_fallback_snapshot *snapshot = NULL;
  templarity_error *error = NULL;
  templarity_status_code status;
  templarity_status_code close_status;
  templarity_status_code release_status;

  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_ABI_VERSION;
  config.worker_discovery = TEMPLARITY_WORKER_PACKAGE_RELATIVE;
  config.registry_source = TEMPLARITY_REGISTRY_PROJECT_DEFAULT;
  config.limits.struct_size = sizeof(config.limits);
  config.limits.abi_version = TEMPLARITY_ABI_VERSION;

  status = templarity_renderer_create(&config, &renderer, &error);
  if (status != TEMPLARITY_STATUS_OK) {
    templarity_error_release(error);
    return status;
  }

  request.struct_size = sizeof(request);
  request.abi_version = TEMPLARITY_ABI_VERSION;
  request.request_json = view(request_json, request_json_size);
  request.compatibility_profile = view(profile, profile_size);
  request.fallback_policy = TEMPLARITY_FALLBACK_ALLOW_PYTHON;

  status = templarity_renderer_create_requirements(
      renderer, &request, &requirements, &error);
  if (status == TEMPLARITY_STATUS_OK) {
    status = templarity_renderer_probe_fallback(
        renderer, requirements, &snapshot, &error);
  }
  if (status == TEMPLARITY_STATUS_OK) {
    templarity_fallback_info info = {0};
    const templarity_fallback_requirements *borrowed = NULL;
    info.struct_size = sizeof(info);
    info.abi_version = TEMPLARITY_ABI_VERSION;
    status = templarity_fallback_snapshot_get_info(snapshot, &info);
    if (status == TEMPLARITY_STATUS_OK) {
      /* info.state may be Ready or any documented non-ready observation. */
      (void)info.state;
      (void)info.observation_generation;
    }
    if (templarity_fallback_snapshot_get_requirements(snapshot, &borrowed) ==
        TEMPLARITY_STATUS_OK) {
      /* borrowed is owned by snapshot; do not release it. */
      (void)borrowed;
    }
  }

  templarity_fallback_snapshot_release(snapshot);
  templarity_fallback_requirements_release(requirements);
  templarity_error_release(error);

  error = NULL;
  close_status = templarity_renderer_close(renderer, &error);
  templarity_error_release(error);
  release_status = templarity_renderer_release(renderer);

  if (status != TEMPLARITY_STATUS_OK) {
    return status;
  }
  return close_status != TEMPLARITY_STATUS_OK ? close_status : release_status;
}
```
