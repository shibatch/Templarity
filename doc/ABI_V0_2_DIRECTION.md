# ABI v0.2 and managed Jinja fallback direction

## Status

This document records the project-owner decisions that supersede the planned
release interpretation of the current native ABI and Python worker. The
implemented header, T0.2 logical contract, T0.3 ABI/worker contract, worker,
and T4 qualification artifacts remain unchanged historical ABI v0.1 candidate
evidence until ABI v0.2 is implemented. They are not a formally released or
compatibility-supported ABI v1.

T4.5.2 froze the implementation-independent logical contract in
[`ABI_V0_2_LOGICAL_CONTRACT.md`](ABI_V0_2_LOGICAL_CONTRACT.md). T4.5.3 froze
the definition-only public C boundary in
[`ABI_V0_2_C_CONTRACT.md`](ABI_V0_2_C_CONTRACT.md): numeric API and ABI
identities 2, three opaque objects, and nine versioned functions. T4.5.4 now
implements those declarations in the source-tree library and supplies the
production Jinja2/MarkupSafe-only worker plus the qualified private Linux
pipe/process integration. The private protocol remains replaceable and is
documented in [`PRIVATE_V0_2_WORKER.md`](PRIVATE_V0_2_WORKER.md). T4.5.5 is
complete and
implements application-private provisioning as documented in
[`PRIVATE_FALLBACK_PROVISIONING.md`](PRIVATE_FALLBACK_PROVISIONING.md).
T4.5.6 support-matrix publication is complete and remains separate from exact
release artifact selection. T4.5.7 lifecycle qualification and Phase T4.5 are
complete. The exact-commit integration trial exposed one narrow CMake install
coupling; T4.5.8 now separates standalone installation from embedded private
fallback support and qualifies that boundary with a generic parent fixture.
Vulformer implements the Linux host integration. The agreed on-demand CPython
policy and local Ubuntu 22.04 destination-install qualification are recorded in
[`PROJECT_PLAN.md`, Phase T5](PROJECT_PLAN.md#phase-t5-vulformer-integration).
There is no requirement to preserve ABI v0.1 symbols, structures, worker discovery modes,
worker protocol, package names, `VERSION`, `SOVERSION`, or CMake package
compatibility. Formal stable-ABI and 1.0 release decisions remain future work.

The frozen T4.5.2/T4.5.3 bytes and identities remain historical authorities.
The project-owner-approved
[`precedence-amendment.json`](../contracts/t4.5.4/precedence-amendment.json)
supersedes only their conflicting ordering of Jinja-dependent validation and
backend resolution. Generic native context, operation-ID, selection, wrapper
projection/default, and projected-tree accounting checks remain before policy.
Jinja-dependent checks run only through an actually available selected
backend; they never require Python for `NativeOnly` or a future native backend.
The later [`strftime_now` successor contract](STRFTIME_NOW_AMENDMENT.md)
supersedes only the T4.5.2 exclusion of that one Jinja global for the qualified
Python fallback; it does not edit either frozen contract or the precedence
amendment.
The cumulative [`finite JSON-number successor`](JSON_NUMBER_AMENDMENT.md)
supersedes only T4.5.2's non-integer spelling and negative-decimal-zero rule.
It retains the frozen artifacts, public ABI, bounds, and non-finite rejection.

## Native portability boundary

The native core is usable without Python. Its target is a conforming hosted
C++17 implementation with working standard-library threads and synchronization.
C++20 may be adopted when a concrete implementation need justifies raising the
minimum; ABI v0.2 does not raise it merely as part of this redesign.

With Python fallback disabled or unavailable, the native core must not require:

- a Python interpreter, Python headers, or `libpython`;
- Jinja2, MarkupSafe, Transformers, or another Python package;
- a worker executable or Python environment;
- process creation, pipe, or worker-lifecycle support; or
- runtime filesystem, environment, installer, or network access.

Platform-specific process code belongs to the optional fallback implementation
and must not restrict native-only compilation. A platform may support the
native core without qualifying Python fallback.

## Execution paths

One renderer API retains three policies:

- `NativeOnly` permits only an eligible accepted native formatter;
- `AllowPython` prefers eligible native execution and otherwise permits the
  managed Python fallback; and
- `CompareWithPython` requires an eligible native formatter and compares it
  with the managed Python fallback under a separately qualified comparison
  contract.

Native dispatch remains limited to accepted exact template identities and
their declared capabilities. Python fallback may evaluate a host-authorized
template without OSS admission. Template admission governs retained evidence,
native code, registry entries, and official native-support claims; it is not a
runtime copyright, license, attribution, or provenance check on fallback.

The host/model-loading boundary owns the template source and special-token
facts. Chatbot-user-controlled messages and other logical context values are
hostile input. A chatbot user does not select an interpreter, environment,
executable, module, endpoint, command, or network resource.

## ABI v0.2 render input

ABI v0.2 must not encode one historical Mistral message matrix as the general
Jinja interface. A render request carries:

- one UTF-8 template source or a bounded named template bundle and selection;
- a bounded JSON-compatible template context;
- a fallback policy and operation deadline; and
- the correlation and output bounds required by the common native front end.

At the C boundary, template source, template-bundle members, selection, and
context are supplied as bounded UTF-8 byte views. The context is one strict
JSON text rather than a frozen family of per-variable C structures. A named
bundle is a closed ordered collection of unique name/source pairs; includes,
imports, inheritance, and macro lookup resolve only within that supplied
bundle. Filesystem or package template loading is not implied.

The context supports ordered objects, arrays, strings, canonical integers,
finite JSON numbers, booleans, null, and missing object members. It preserves
the difference between missing and null and rejects duplicate object names,
invalid UTF-8, non-finite numbers, and values outside the documented byte,
depth, node, and aggregate bounds. `messages`, `tools`, `documents`, special
tokens, multimodal placeholders, and later template variables are context
data rather than separately frozen C structure fields.
T4.5.2 originally restricted finite non-integers to a canonical decimal
subset. The later cumulative successor accepts standard JSON decimal and
exponent spellings, including signed decimal zero, under the same binary64
and number-token bounds.

"Complete Jinja support" means the complete standard Jinja language over that
JSON-compatible value domain, plus the documented Templarity chat-template
environment. It does not mean arbitrary Python objects, caller-supplied Python
callbacks, arbitrary Jinja plugins, model or tokenizer loading, tokenization,
or inference. The frozen logical environment includes standard Jinja filters
and tests, loop controls, JSON rendering, template-controlled errors,
generation tracking, generation-prompt behavior, final-message continuation,
and named-template selection. T4.5.2 originally exposed no time helper; the
later narrow successor adds only `strftime_now(format)` to qualified Python
fallback using the worker's process-local wall clock. Host-supplied dates and
times remain ordinary bounded context data and are not an equivalent
replacement. The original environment and observable errors were qualified
by T4.5.2, with this one subsequent exception.

The production result remains rendered UTF-8 plus the host-tokenization and
correlation facts needed by the caller. Host tokenization uses the host-owned
exact tokenizer and does not ask Python fallback to load tokenizer assets or
return token IDs.

The open-source coverage roadmap uses this common ABI to qualify exact
templates and host input paths across Vulformer's supported model families.
The selection criteria, candidate order and evidence requirements are in
[`PROJECT_PLAN.md`, Phase T6](PROJECT_PLAN.md#phase-t6-open-source-model-coverage-and-extended-capabilities).

## Production Python implementation

The production fallback uses Jinja2, MarkupSafe, and a Templarity-owned
worker module. Transformers is not a Jinja dependency. The current ABI v0.1
worker calls an exact Transformers helper because it was built as a retained
reference/oracle path. T4.5.1 established that the required documented helper
semantics can be implemented by a thin Jinja2 environment: all 27 retained
T1.2 cases, 55 additional reference/candidate cases, and ten candidate-only
closed-bundle cases passed without Transformers in the candidate environment.
The retained evidence and remaining contract inputs are documented in
[`T4_5_1_JINJA_COMPATIBILITY.md`](T4_5_1_JINJA_COMPATIBILITY.md).
Transformers therefore remains a development and qualification oracle and is
not installed in the production fallback environment. Reversing that decision
requires a specific demonstrated semantic gap and a new project-owner
decision.

The managed worker runs in a separate process using the application-private
environment's interpreter, conceptually:

```text
<managed-environment>/python -I -m templarity_worker
```

There is no globally installed or `PATH`-discovered `templarity-worker`
executable and no machine-wide daemon. The worker starts lazily, is reused
within its owning renderer/session, and is terminated and reaped with that
owner. A failed render is not retried automatically. A later request may start
a new worker after loss. The process protocol, interpreter path, environment
layout, worker identity, generation counters, handshake details, and restart
mechanics are private implementation details rather than stable ABI surface.
The worker treats loss of its sole control channel as shutdown and must not
remain an intentionally detached daemon. Launchers must prevent unrelated
processes from retaining that channel; abnormal-parent-death behavior and
bounded orphan cleanup are qualified per supported platform.

On qualified Linux, the worker watches HUP on a duplicate of the same stdin
control channel so abrupt owner death remains observable even while the main
worker thread is blocked. This adds neither a second control channel nor a
public process contract. T4.5.7 authenticates the private ownership, cleanup,
restart, descriptor, and reap model and its execution-backed evidence.

## Application-private installation

Python fallback is a standard optional capability, not a prerequisite for
Templarity. Installation has three modes:

- `AUTO` (default): create fallback when a compatible interpreter is
  available; otherwise complete a native-only installation;
- `REQUIRED`: fail installation unless fallback is created successfully; and
- `OFF`: perform a native-only installation without attempting fallback.

Templarity owns dependency selection and managed environment provisioning. A
host installer supplies an application-private destination and can name a
base interpreter as an explicit input. Environments
are not shared between unrelated applications and are never installed into a
global or user site-packages directory. A typical layout is:

```text
<application-prefix>/
  libexec/
    templarity/
      python-fallback/
        <private environment>
```

ABI v0.2 accepts an opaque managed-fallback root so static, shared,
relocated, source-tree, and installed integrations do not infer application
identity from a process name or a global library location. CMake and installer
integration normally supply that root; the host does not select or inspect
individual Python packages or worker files.

Provisioning may create a fresh `venv` only during explicit install or
maintenance operations. The T4.5.5 implementation extracts its two exact
authenticated wheels without retaining or invoking pip. Runtime rendering,
probing, restart, and recovery do
not install, download, upgrade, or repair dependencies. Official qualified
installers may carry a platform wheelhouse; source installation may acquire
the exact Templarity-selected dependencies at install time when a wheelhouse
is not supplied. Runtime network access remains prohibited.

The provisioner does not install or replace a machine-wide CPython runtime.
`AUTO` uses an already installed compatible interpreter or omits fallback;
`REQUIRED` reports failure when none is available. The Vulformer product
installer can provide a qualified CPython as an explicit provisioning input
under the on-demand acquisition policy in
[`PROJECT_PLAN.md`, Phase T5](PROJECT_PLAN.md#phase-t5-vulformer-integration).

Templarity provides explicit install, rebuild, status, and remove operations.
Rebuild creates a fresh environment rather than upgrading a live environment
in place, validates the replacement before publication, and leaves the prior
usable environment untouched on failure. This is explicit installation
maintenance, not automatic runtime recovery.

The managed root is trusted application installation configuration, not
chatbot-user input. Runtime does not repeatedly hash the environment, validate
SBOM or provenance records, or inspect license and copyright metadata. Package
hashes and licenses belong to provisioning and distribution evidence;
handshake/self-test checks only implementation compatibility needed to render.

## Python support policy

Python support is a packaging and qualification matrix, not part of the C ABI
or native platform promise. Each Templarity release lists the CPython minor
versions and platform/architecture combinations actually qualified. CPython
patch releases are accepted within a qualified minor unless an identified
incompatibility requires an explicit exception. Jinja2 and MarkupSafe support
uses the broadest behaviorally qualified version ranges; exact package hashes
may make a provisioned environment reproducible but do not turn patch equality
into the public compatibility contract. Linux kernel patch equality is never
a fallback-selection condition. Platform support depends on the required
process, pipe, timing, and filesystem facilities demonstrated by platform
qualification. An absent, end-of-life, too-old, or otherwise unqualified
interpreter is treated as no compatible interpreter for `AUTO`. It does not
make native Templarity unavailable.

T4.5.6 qualifies Linux x86_64 with glibc 2.17 or newer for GIL-enabled
standard-ABI CPython 3.11 through 3.14, Jinja2
3.1.0 through 3.1.6, and MarkupSafe 3.0.3 across the complete 28-cell product.
Compatible CPython patches within each minor are accepted. Exact patches,
executables, OS data, later libc package revisions, and kernel releases remain
evidence rather than equality selectors; the artifact-derived glibc 2.17 ABI
floor is a support predicate. New provisioning separately selects exact Jinja2 3.1.6 and
minor-specific MarkupSafe 3.0.3 wheels. Offline installation requires the
exact closed two-wheel directory. Fetching the same two locked HTTPS artifacts
requires a separate explicit installation-time authorization that is never
retained by the environment or runtime. The complete consumer statement is
[`FALLBACK_SUPPORT.md`](FALLBACK_SUPPORT.md).

Templarity does not accumulate compatibility branches for obsolete Python
versions merely because a user has an old environment. Additional old-Python
profiles require explicit approval and continuous qualification. A user may
install a supported interpreter alongside an older system interpreter and
then explicitly install or rebuild the application-private fallback.

## Packaging and integration consequences

CMake continues to build a Python-free native library by default. Templarity
also supplies provisioning inputs and integration for a host's installer.
On Windows, CMake/CPack or the parent application's packaging system builds
the installer, and that installer invokes the Templarity-owned provisioning
operation. The specific Windows installer technology remains unresolved; it
does not broaden the completed Linux x86_64 fallback qualification.

Vulformer continues to pin an exact Templarity Git submodule commit and use
`add_subdirectory()`. It requests rendering through the public API and does
not choose Python packages, invoke `pip`, implement worker discovery, or own
the worker protocol. Windows qualification remains coordinated with the
future Vulformer Windows integration, while native-only Templarity remains usable on
other hosted C++17 platforms independently of that work.

The generic embedded-parent boundary uses static `Templarity::templarity` from
`add_subdirectory(... EXCLUDE_FROM_ALL)` while disabling Templarity standalone
install/export/package rules. The parent explicitly registers only private
fallback support and attaches the returned native validator prerequisite to
its normal build graph. A closed query returns a prefix-relative opaque managed
root and installed maintenance-module location derived from Templarity's
validated relative GNUInstallDirs configuration. Thus `lib64` and multiarch
library directories remain usable, while empty, absolute, or parent-escaping
data/library/libexec directories fail configuration. The interface exposes no
interpreter, worker, site-packages, executable, or protocol layout.
Templarity captures both its top-level classification and any explicit
destination during its own configuration, so later caller-scope variables
cannot change embedded registration policy.
Installation may use a different `--prefix` from configuration; the parent
resolves the same relative root against the actual application prefix and
supplies it to ABI v0.2.

The installed maintenance module is independent of installed package config
metadata and derives its prefix from its own location. Configure and normal
build remain Python-free; only install and explicit maintenance have Python
authority. Embedded-only installation adds neither `libtemplarity`, public
headers, CMake exports/config files, nor Templarity CPack state to the parent
tree.

## Historical boundary

The frozen T0.1--T1.4 evidence, source admissions, Section 19 conclusions,
T0.2/T0.3 artifacts, ABI v0.1 header, exact Transformers reference profile,
T3 worker qualification, and T4 package qualification remain valid records of
what was built and tested. They do not constrain the new ABI or make the
historical worker the production ABI v0.2 design. Implementation must create
new versioned contracts and qualification rather than editing retained frozen
artifacts in place. T4.5.4 follows that rule with a separate production module,
source-tree header, private protocol description, and authenticated
qualification while leaving the retained artifacts unchanged.
