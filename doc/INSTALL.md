# Installation and platform support

Templarity builds with CMake 3.16 or newer and a C++17 compiler and standard
library that provide integer and floating-point `std::from_chars`.
C11 and C++ consumers use the same exported target,
`Templarity::templarity`. There is no Python discovery while configuring
or building the project. CMake, a compiler toolchain, and optionally Ninja
are sufficient for a native-only build.

## Platform and interpreter

The first release targets Linux x86_64, including Ubuntu 22.04 LTS.
Prebuilt binaries target the Ubuntu 22.04 system C/C++ runtimes or
compatible newer runtimes. This is distinct from the
[fallback dependency matrix](FALLBACK_SUPPORT.md), whose Linux x86_64
wheel floor is glibc 2.17. There is no exact kernel, kernel patch, or
CPython patch matching requirement. Windows, macOS, musl, and non-x86_64
release binaries and worker behavior are not qualified.

The worker needs an existing stable, GIL-enabled standard-ABI CPython
3.11–3.14 with `venv`. Ubuntu 22.04's system Python 3.10 is not supported
by the worker; do not replace it. Install a compatible interpreter
separately and provide its durable absolute executable path. Templarity
does not download or bundle CPython. The optional acquisition flag
downloads the exact dependency wheels only.

## Standalone source install

Use separate build directories and prefixes for static and shared
variants. Static is the default; add `-DTEMPLARITY_BUILD_SHARED=ON` for
shared. For an offline managed worker:

```sh
prefix="$HOME/.local/templarity"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DTEMPLARITY_BUILD_TESTS=OFF \
  -DTEMPLARITY_FALLBACK_POLICY=REQUIRED \
  -DTEMPLARITY_FALLBACK_INTERPRETER=/absolute/path/to/python3.11 \
  -DTEMPLARITY_FALLBACK_WHEELHOUSE=/absolute/path/to/wheelhouse
cmake --build build --parallel
cmake --install build --prefix "$prefix"
```

The offline wheelhouse contains exactly the two wheels for the interpreter's
minor listed in the [active release lock](../contracts/json-number-v1/release-lock.json).
If intentionally installing online, omit `TEMPLARITY_FALLBACK_WHEELHOUSE`
and add `-DTEMPLARITY_FALLBACK_ALLOW_ACQUISITION=ON` at configure time.
The flag is off by default. The installer verifies the selected exact
wheel filenames, tags, sizes and digests. It does not contact a package
index or change a system environment. No renderer call uses the network.

- `REQUIRED` fails installation unless the worker is ready.
- `AUTO` (default) attempts provisioning and permits native-only
  installation on failure; it does not grant permission to download.
- `OFF` installs without Python discovery or execution. Add
  `-DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF` as well to omit the
  provisioner, worker sources and validator from a native-only prefix.

Pass the printed managed root to the C API or to the
[sample](../examples/render.c). With default GNUInstallDirs it is
`$prefix/share/Templarity/private-fallback-v0.2`. Keep the base interpreter
at its recorded path for the worker's installed lifetime. Use
[explicit maintenance](PRIVATE_FALLBACK_PROVISIONING.md) to inspect,
rebuild, or remove an environment; stop renders before changing it.

```sh
cmake -S "$prefix/share/doc/Templarity/examples" -B example-build \
  -DCMAKE_PREFIX_PATH="$prefix"
cmake --build example-build
./example-build/templarity-render "$prefix/share/Templarity/private-fallback-v0.2"
./example-build/templarity-native-only
```

The first invocation prints `Hello Templarity!`. The C++ sample
deliberately supplies an unknown template without a managed root and
prints `FallbackDisabled/DisabledByPolicy`.

## Render without Python

Install either linkage with `TEMPLARITY_FALLBACK_POLICY=OFF` and
`TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF`, or extract a native
binary archive. Build the examples from the prefix as above, then run:

```sh
./example-build/templarity-render --native /path/to/qualified-gemma4/chat_template.jinja
```

Supply unchanged bytes from an [exact supported template](NATIVE_FORMATTERS.md).
The source tree's `fixtures/t6/gemma4/standard.jinja` adaptation also works.
The sample prints Gemma turn markers and the sample text; it neither loads
the model nor needs a managed root. Generic Jinja still requires the worker.

## Embed in a CMake build

```cmake
add_subdirectory(external/templarity EXCLUDE_FROM_ALL)
target_link_libraries(my_application PRIVATE Templarity::templarity)
```

Embedding defaults to static linkage, without Templarity tests, standalone
install rules, CPack, or embedded fallback install registration. The
application's `BUILD_SHARED_LIBS` and `BUILD_TESTING` do not change those
defaults. An embedding parent that needs worker support registers it
explicitly; see [embedded registration](PRIVATE_FALLBACK_PROVISIONING.md#embedded-parent-registration).
This is independent of installed config-mode `find_package(Templarity 1 CONFIG REQUIRED)`.
