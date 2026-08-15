# Native-only package qualification

T4.2 used CMake install rules and the standard CPack Archive generator. It did
not use a custom archive writer. That historical candidate version was
`0.1.0`, and its static and shared archives came from separate build trees.

T4.4 exercised only the native project/package as `1.0.0`, with the unchanged
candidate's numeric C ABI 1 and same-major CMake behavior. The project now
classifies that work as unreleased ABI v0.1, not a stable ABI or compatibility
promise. The worker and development packages remain independently versioned at
`0.1.0`. Historical T4.1/T4.2 identities below remain unchanged. The future
packaging direction is described in
[ABI v0.2 and managed Jinja fallback](ABI_V0_2_DIRECTION.md).

## Qualified scope

T4.2 is complete based on the following packages, which were built, extracted,
and exercised on Ubuntu Linux x86_64:

- `templarity-0.1.0-linux-x86_64-static.tar.gz`
- `templarity-0.1.0-linux-x86_64-shared.tar.gz`

Windows x86_64 build, package generation, extraction, PE inspection, and
runtime execution were not performed and are not qualified. By project-owner
decision, Windows support is not an unfinished part of T4.2; it moves to a
future Windows integration phase coordinated with Vulformer. The current CMake
install/export and CPack logic retain portable intent, but that intent is not
Windows qualification.

These filenames are qualification names for the T4.2 candidate. They do not
establish stable release naming, stable ABI, future-version compatibility, or
SONAME/SOVERSION policy.

## Historical T4.4 ABI v0.1 native layout

The T4.4 Linux x86_64 outputs are
`templarity-1.0.0-linux-x86_64-static.tar.gz` and
`templarity-1.0.0-linux-x86_64-shared.tar.gz`. Static retains the eight-file
inventory below. Shared has ten filesystem members because standard library
versioning installs:

```text
lib/libtemplarity.so -> libtemplarity.so.1
lib/libtemplarity.so.1 -> libtemplarity.so.1.0.0
lib/libtemplarity.so.1.0.0
```

The shared object has `VERSION 1.0.0`, `SOVERSION 1`, Linux SONAME
`libtemplarity.so.1`, and exactly the 16 candidate C ABI exports. It has no
`libpython`, RPATH, or RUNPATH dependency. The exact policy is recorded in
[pre-release ABI status](ABI_COMPATIBILITY.md).

## Historical T4.2 closed archive inventory

Each qualified T4.2 archive has one top-level directory and exactly these eight
files, with the library suffix selected by linkage. The T4.4 shared exception
is the versioned three-member library chain documented above.

```text
include/templarity/templarity.h
lib/cmake/Templarity/TemplarityConfig.cmake
lib/cmake/Templarity/TemplarityConfigVersion.cmake
lib/cmake/Templarity/TemplarityTargets-release.cmake
lib/cmake/Templarity/TemplarityTargets.cmake
lib/libtemplarity.a                         (static)
lib/libtemplarity.so                        (shared)
share/licenses/Templarity/LICENSE_1_0.txt
share/licenses/Templarity/COPYRIGHT.txt
```

The six-file T4.1 inventory remains the correct historical result for that
phase. T4.2 intentionally adds the two applicable project-license files.

The archive contains no Python runtime, worker, Jinja2, Transformers,
dependency environment, fixture, evidence, model material, tokenizer, weight,
test, mock worker, internal source/header, build log, installer, native
formatter, or accepted registry entry. Client-side support for connecting to a
separately installed optional ABI v0.1 worker remains part of the native
library. ABI v0.2 replaces that deployment boundary with optional
application-private managed provisioning; it does not add Python to the
native-only archive.

T4.5.5 integrates the private provisioner with top-level CMake installation.
Configure and build remain Python-independent. `AUTO` is the default install
policy, `OFF` avoids Python discovery entirely, and `REQUIRED` fails unless a
validated private fallback is ready. `DESTDIR` staging defers `AUTO` and fails
`REQUIRED` rather than encoding a build-host absolute runtime root. The
provisioner, exact dependency lock, project worker source, readiness helper,
and private installed CMake maintenance function are installer assets; they
do not change the public native ABI, package version, or SONAME. See
[`PRIVATE_FALLBACK_PROVISIONING.md`](PRIVATE_FALLBACK_PROVISIONING.md).

T4.5.8 separates that fallback support from the standalone package boundary.
`TEMPLARITY_ENABLE_INSTALL` installs only the library, historical standalone
header, export/config metadata, and license files.
`TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL` controls only the private
validator, provisioning inputs, worker source, maintenance module, licenses,
and install-time provisioning. Top-level defaults enable both, preserving the
prior source-install behavior. `TEMPLARITY_ENABLE_PACKAGING` requires the
standalone install option but does not require embedded fallback support.

An `EXCLUDE_FROM_ALL` parent may disable standalone install and packaging,
enable embedded fallback support, and explicitly register that support from
the parent directory. Its install tree contains no Templarity archive/shared
library, public header, Targets/Config/ConfigVersion file, or Templarity CPack
definition. The parent application owns the statically linked executable or
library it installs. The embedded support's managed root and maintenance
module locations are install-prefix relative, including when `cmake --install
--prefix` overrides the configured prefix. `DESTDIR` and CPack staging retain
the existing deferred rules and do not create a build-host runtime root.
Embedded support validates the configured data, library, and libexec
GNUInstallDirs values as non-empty, non-escaping relative paths. The query and
installed layout follow valid alternatives such as `lib64`; absolute values
are rejected rather than bypassing the actual install prefix.

Only the Boost Software License 1.0 and Templarity copyright notice apply to
the files in this native-only package. The repository's separately licensed
Apache-2.0 template evidence is not included and is not relicensed.

## Consumer boundary

After extraction, consumers use only the public header, installed package
metadata, and imported target:

```cmake
find_package(Templarity 1.0.0 EXACT CONFIG REQUIRED)
target_link_libraries(consumer PRIVATE Templarity::templarity)
```

The static target supplies its required system link dependencies. The shared
target supplies `TEMPLARITY_SHARED_USE`. Neither target exposes a C++17
requirement to a C consumer. Config-version metadata accepts compatible 1.x
packages for a non-exact 1.0 request and rejects major 2; exact `1.0.0` remains
supported.

This installed config-mode boundary remains available for independent
consumers. By project-owner decision, future Vulformer integration instead
pins an exact Templarity Git commit as a submodule and uses CMake
`add_subdirectory()`; `find_package` is not a Vulformer integration condition.

## Independent Python-related packages

The qualified T4.3 worker and development-validator/fixture candidates are
separate packages, not additions to either native-only archive. Their versions advance
independently from the native package. The historical T4.2 inventory remains
eight files; T4.4 uses eight static or ten shared filesystem members. Neither
contains Python, worker, wheel, fixture, SBOM, or provenance. See
[Worker and development candidate packages](WORKER_DEVELOPMENT_PACKAGING.md).

T4.3 qualification used Linux x86_64 and external CPython 3.14.4. It did not
qualify Windows or change either T4.2 package implementation. T4.4 subsequently
exercised the native-only candidate ABI/SONAME layout without rebuilding or
relabeling the T4.3 packages. Final archive naming remains a future release
decision; these T4.4 names do not constrain ABI v0.2.
