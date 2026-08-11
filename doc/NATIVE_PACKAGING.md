# Native-only package qualification

T4.2 used CMake install rules and the standard CPack Archive generator. It did
not use a custom archive writer. That historical candidate version was
`0.1.0`, and its static and shared archives came from separate build trees.

T4.4 advances only the native project/package to `1.0.0`, adopts the unchanged
public C ABI v1 as stable, and uses same-major CMake compatibility. The worker
and development packages remain independently versioned at `0.1.0`. Historical
T4.1/T4.2 identities below remain unchanged.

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

## T4.4 stable native layout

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
`libtemplarity.so.1`, and exactly the 16 stable C ABI exports. It has no
`libpython`, RPATH, or RUNPATH dependency. The exact policy is recorded in
[Native ABI compatibility](ABI_COMPATIBILITY.md).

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
separately installed optional worker remains part of the native library.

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
made the native-only stable ABI/SONAME decisions without rebuilding or
relabeling the T4.3 packages. Final archive naming beyond the qualified T4.4
names remains a release decision.
