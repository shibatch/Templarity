# Native-only package qualification

T4.2 uses CMake install rules and the standard CPack Archive generator. It does
not use a custom archive writer. The candidate version remains `0.1.0`, and
static and shared archives come from separate build trees.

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

## Closed archive inventory

Each qualified archive has one top-level directory and exactly these eight
files, with the library suffix selected by linkage:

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
find_package(Templarity 0.1.0 EXACT CONFIG REQUIRED)
target_link_libraries(consumer PRIVATE Templarity::templarity)
```

The static target supplies its required system link dependencies. The shared
target supplies `TEMPLARITY_SHARED_USE`. Neither target exposes a C++17
requirement to a C consumer.

This installed config-mode boundary remains available for independent
consumers. By project-owner decision, future Vulformer integration instead
pins an exact Templarity Git commit as a submodule and uses CMake
`add_subdirectory()`; `find_package` is not a Vulformer integration condition.

## Independent Python-related packages

The qualified T4.3 worker and development-validator/fixture candidates are
separate packages, not additions to either native-only archive. Their versions advance
independently from the native package. The native inventory remains eight
files and still contains no Python, worker, wheel, fixture, SBOM, or
provenance. See [Worker and development candidate packages](WORKER_DEVELOPMENT_PACKAGING.md).

T4.3 qualification used Linux x86_64 and external CPython 3.14.4. It did not
qualify Windows, change either T4.2 package implementation, decide stable
release naming, or decide stable ABI/SONAME/SOVERSION policy.
