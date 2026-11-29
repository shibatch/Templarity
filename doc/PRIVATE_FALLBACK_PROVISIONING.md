# Private fallback provisioning

T4.5.5 added Templarity-owned installation and maintenance tooling for the
optional ABI v0.2 Jinja fallback. This is a private installer boundary, not a
public C ABI, stable command-line interface, worker protocol, package-layout
promise, or runtime discovery mechanism. The machine contract is
[`provisioning-contract.json`](../contracts/t4.5.5/provisioning-contract.json).

## Modes and operations

Top-level installation uses `TEMPLARITY_FALLBACK_POLICY`, whose default is
`AUTO`:

- `OFF` completes native installation without discovering or executing Python,
  inspecting a wheelhouse, creating an environment, or modifying an existing
  managed fallback.
- `AUTO` attempts provisioning during the explicit parent install. A failure
  reports `native_only` and does not fail the native installation. It never
  implies network authority.
- `REQUIRED` fails the parent install unless a complete validated environment
  is already ready or is published successfully.

The private provisioner has the closed operations `install`, `rebuild`,
`status`, and `remove`. An explicit maintenance operation reports its own
failure; it is not softened merely because a parent installation might have
selected `AUTO`. `status` performs bounded readiness validation without
repair. `remove` is idempotent for an absent root and recursively removes only
an exact destination carrying the expected ownership marker. Install,
rebuild, and remove require an application-controlled quiescent boundary;
live hot-swap is unsupported.

Operation, policy, and context are validated together by the CMake entry and
the shared Python entry. Only `install` accepts a policy or the
`parent_install` context. A rejected closed-value combination reports
`invalid_invocation` and performs no destination validation or mutation.

Every operation emits one closed JSON report described by
[`report-schema.json`](../contracts/t4.5.5/report-schema.json). Temporary paths,
timestamps, process IDs, CPython patch versions, and kernel releases do not
participate in normalized report identity.

## Interpreter and dependency inputs

T4.5.6 installation tooling accepts GIL-enabled standard-ABI CPython 3.11,
3.12, 3.13, and 3.14 by implementation and major/minor on qualified Linux
x86_64 with glibc 2.17 or newer. Automatic discovery probes the deterministic
preference order 3.14, 3.13, 3.12, then 3.11 and skips unqualified candidates;
an explicitly configured interpreter is never replaced and fails closed when
unqualified. Tooling neither
compares CPython patches nor uses a Linux kernel release as a selector, and it
never installs or changes machine-wide Python. The broad behavioral policy is
described in [`FALLBACK_SUPPORT.md`](FALLBACK_SUPPORT.md).

An application that supplies its own CPython must install it at a durable
path before provisioning the managed environment. That environment uses
the selected base interpreter for its lifetime. A product installer that
chooses its prefix at installation time must provision against the
interpreter at its final installed path. Vulformer's installer-level policy
for selecting or acquiring that interpreter is recorded in
[`PROJECT_PLAN.md`, Phase T5](PROJECT_PLAN.md#phase-t5-vulformer-integration).

The T4.5.6 release lock selects exactly Jinja2 3.1.6 and a CPython-minor-
specific MarkupSafe 3.0.3 wheel by distribution, version, filename and tags,
byte count, SHA-256, and authorized URL. Those choices are release provisioning
inputs, not the broad Jinja2 compatibility range. The managed
environment contains only those packages, the authenticated project worker,
and unavoidable distribution metadata. It contains no pip, setuptools,
Transformers, tokenizers, model code, or development dependency.

An official wheel becomes trusted installation input after its exact
authorized URL, distribution, filename and tags, byte count, and SHA-256 match
the authenticated release lock. The published managed root is installer-owned
application configuration; third-party write access to it is outside the
threat model. The ownership marker and status checks establish correctness and
reproducibility and do not claim an independent security boundary against
another writer with installation authority.

An offline wheelhouse must contain exactly the two locked wheels. The
provisioner performs no index lookup or transitive resolution. If no
wheelhouse is supplied, only an explicit `ALLOW_ACQUISITION` installation
authorization permits downloading the two exact locked HTTPS artifacts;
redirects or identity mismatches fail. That authorization and the provisioner
itself are not installed into the managed environment. Rendering, worker
launch, restart, and recovery have no install or network authority.

## Staging and publication

The caller supplies one absolute application-private destination, or top-level
CMake install derives it deterministically as
`<prefix>/<datadir>/Templarity/private-fallback-v0.2`. The provisioner rejects
empty, broad, user/global-Python, and symlink-traversing destinations. It
creates a real `venv --without-pip` under a same-parent staging name, manually
extracts the authenticated closed wheels, installs the authenticated worker,
and validates the stage before publication.

Validation runs the staged interpreter with `-I`, checks package versions and
origins inside the stage, verifies that user/global site paths and forbidden
packages are absent, then invokes a native helper linked to the actual ABI
v0.2 implementation. That helper completes the T4.5.4 handshake and self-test
and performs two real Jinja renders through one persistent renderer. Only then
is any authorized acquisition directory removed. The ownership marker is then
written and the stage published. Acquisition-cleanup failure is therefore a
prepublication failure and cannot produce a ready report or root. It may leave
only the exact task-owned acquisition path for installer-admin cleanup.

Fresh install uses one same-parent rename. On qualified Linux, rebuild keeps
the prior ready environment throughout staging and validation, then uses one
`renameat2(RENAME_EXCHANGE)` transition as the commit point and deletes the old
tree only after success. If that post-commit deletion fails, the operation
still reports the committed ready root and emits an installer diagnostic; the
exact task-owned old staging path may require installer-admin cleanup while
the application is quiescent. Every handled prepublication failure removes
only task-owned staging data; a previous ready root remains unchanged. There
is no runtime rollback, repair, or automatic maintenance service.

## CMake integration and runtime handoff

Configure and build never discover Python or provision a fallback.
`TEMPLARITY_ENABLE_INSTALL` controls only standalone native library, header,
export, and package installation.
`TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL` independently makes the private
fallback support available for registration. The fallback policy inputs are
available when that embedded facility is enabled:

```text
TEMPLARITY_FALLBACK_POLICY=AUTO|REQUIRED|OFF
TEMPLARITY_FALLBACK_DESTINATION=/absolute/application/private/root
TEMPLARITY_FALLBACK_INTERPRETER=/absolute/path/to/supported-cpython
TEMPLARITY_FALLBACK_WHEELHOUSE=/absolute/closed/wheelhouse
TEMPLARITY_FALLBACK_ALLOW_ACQUISITION=OFF|ON
```

`DESTDIR` package staging never publishes a build-host runtime root: `AUTO`
reports `deferred`, `REQUIRED` fails, and `OFF` remains native-only. Extracted
packages therefore require a later explicit maintenance install when fallback
is desired.

The installed CMake package provides the private
`templarity_installed_private_fallback_provision()` helper. It invokes the same
Python implementation and returns `OUT_REPORT`, `OUT_RESULT`, and, only for a
ready outcome, the exact `OUT_MANAGED_ROOT`. The host passes that opaque root
unchanged in `templarity_v0_2_renderer_config.managed_fallback_root`. The
native library never infers an application identity or searches for an
environment from its own location.

### Embedded parent registration

After `add_subdirectory(<Templarity> <binary-dir> EXCLUDE_FROM_ALL)`, a parent
with standalone install and packaging disabled calls
`templarity_register_embedded_fallback_install()` from its own non-excluded
directory. This explicitly registers the support assets in the parent install
graph; it does not rely on install rules from the excluded subdirectory.
Calling it twice is an error.

`templarity_get_embedded_fallback_install_info()` requires four output names
and returns:

- whether embedded fallback installation is enabled;
- an opaque managed root derived from the configured relative
  `CMAKE_INSTALL_DATADIR` and relative to the actual install prefix;
- prerequisite target `templarity_embedded_fallback_prerequisite`; and
- a maintenance-module path derived from the configured relative
  `CMAKE_INSTALL_LIBDIR`, also prefix relative.

The default root and module values are
`share/Templarity/private-fallback-v0.2` and
`lib/cmake/Templarity/TemplarityProvisionInstalled.cmake`. Alternatives such
as `lib64` or `lib/<triplet>` are supported, installed at their configured
locations, and returned exactly by the query. When embedded fallback support
is enabled, `CMAKE_INSTALL_DATADIR`, `CMAKE_INSTALL_LIBDIR`, and
`CMAKE_INSTALL_LIBEXECDIR` must be non-empty prefix-relative paths without
parent traversal. Configuration rejects an absolute or escaping value rather
than allowing installation outside a later `--prefix`.

The parent attaches the prerequisite target to one of its normal build
targets. It builds the validator and its static Templarity dependency before
install; `cmake --install` does not build missing targets and intentionally
fails if the validator is absent. This dependency performs no Python
discovery, execution, wheel inspection, acquisition, or managed-root mutation.

The embedded-only install contains the validator, provisioner, current
successor release lock, retained T4.5.6 support policy, production worker source, install
script, standalone maintenance module, and project license notices. It does
not contain `libtemplarity`, either public header, Templarity export/config
metadata, or Templarity CPack definitions. The parent executable owns its
static link result.

The installed maintenance module derives its prefix from
`CMAKE_CURRENT_LIST_DIR`; it does not require `TemplarityConfig.cmake` or
`PACKAGE_PREFIX_DIR`. It exposes resolved support-asset paths and
`TEMPLARITY_PRIVATE_MANAGED_ROOT` for explicit maintenance. Neither it nor the
installed support text embeds the source tree, build tree, or configure-time
install prefix. An explicit absolute `TEMPLARITY_FALLBACK_DESTINATION` remains
a standalone top-level installation override and is rejected by the
relocatable embedded-parent registration path. Registration uses the
top-level state captured when Templarity itself was configured; a caller-scope
variable with the same name cannot reclassify an embedded parent. The explicit
destination is captured at the same boundary, so clearing or replacing the
caller-scope `TEMPLARITY_FALLBACK_DESTINATION` after `add_subdirectory()`
cannot bypass the embedded restriction or diverge from the generated install
script.

T4.5.8 retains the T4.5.6 dependency cells byte-for-byte in a successor release
lock while authenticating the T4.5.7 lifecycle worker source. The old T4.5.6
lock and all T4.5.7 artifacts remain unchanged. Provisioning policy,
publication, staging, support-matrix, and trust semantics are unchanged.
The previous `strftime_now` successor installed
[`contracts/time-helper-v1/release-lock.json`](../contracts/time-helper-v1/release-lock.json)
instead of the historical T4.5.8 lock. Its dependency cells and provisioning
policy are unchanged; its worker source identity reflects the added Jinja
global. An already provisioned root must be explicitly rebuilt through the
installed maintenance operation to adopt the changed worker; runtime never
updates it.
The cumulative finite JSON-number successor now installs
[`contracts/json-number-v1/release-lock.json`](../contracts/json-number-v1/release-lock.json).
It retains those dependency cells and the time helper while authenticating the
worker's expanded decimal/exponent decoder. The explicit-rebuild and
runtime-no-repair rules are unchanged.

### T5 successor: parent-selected destination interpreter

An embedding parent that owns destination-side interpreter selection calls
`templarity_register_embedded_fallback_install(SUPPORT_ONLY)`. Registration
still installs the same private assets, including the installed maintenance
module and native validator, and still requires the validator prerequisite.
It omits the automatic install-script invocation. The parent can include the
installed maintenance module after installing those assets and call
`templarity_installed_private_fallback_provision` with the interpreter it
selected at the actual destination, its install policy, and separately
authorized wheel inputs. This leaves interpreter selection outside Templarity
but keeps release-lock validation, environment creation, and publication with
Templarity. A plain registration call retains its original automatic policy.
`SUPPORT_ONLY` is not a standalone registration mode.

[`qualification/t5/verify.py`](../qualification/t5/verify.py) exercises the
support-only install without selecting Python, then chooses a compatible
interpreter and locked local wheelhouse at the destination and renders through
ABI v0.2 twice. This checks the Templarity integration surface, not the host
interpreter selector or acquisition implementation.
