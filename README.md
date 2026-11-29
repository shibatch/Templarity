# Templarity

Templarity renders caller-supplied Jinja chat templates against a bounded JSON
context. It returns UTF-8, optional generation byte spans, and tokenization
metadata. The caller chooses the template, prepares messages and tool data,
and performs tokenization, media processing, and inference.

Use [C ABI v0.2](doc/API.md) in new applications.
[Qualified Gemma 4, SmolLM3, Qwen2.5, Mistral/Mixtral, and Qwen3
templates](doc/NATIVE_FORMATTERS.md) render natively without Python. Other
templates use an optional local Jinja worker when
permitted; rendering has no runtime network access. The library itself
neither links Python nor requires it to build. The [legacy v0.1 API](doc/C_API.md)
is also shipped.

## Install and render

On Linux x86_64, build with CMake and a C++17 toolchain. For the
[native example](doc/INSTALL.md#render-without-python), Python is not
needed. To run the generic Jinja example instead, make a supported CPython
(3.11–3.14, standard GIL-enabled ABI) available:

```sh
prefix="$HOME/.local/templarity"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DTEMPLARITY_BUILD_TESTS=OFF \
  -DTEMPLARITY_FALLBACK_POLICY=REQUIRED -DTEMPLARITY_FALLBACK_ALLOW_ACQUISITION=ON
cmake --build build --parallel
cmake --install build --prefix "$prefix"

cmake -S examples -B example-build -DCMAKE_PREFIX_PATH="$prefix"
cmake --build example-build
./example-build/templarity-render "$prefix/share/Templarity/private-fallback-v0.2"
```

The example prints `Hello Templarity!`. The opt-in download occurs only during
installation and fetches the two exact dependency wheels if needed, not
CPython. For an offline wheelhouse, Python-free installation, CMake embedding,
or an Ubuntu 22.04 system with only its default Python 3.10, see
[installation and platform support](doc/INSTALL.md).

- [C API: requests, errors, ownership, and limits](doc/API.md)
- [Release contents, ABI compatibility, and packages](doc/NATIVE_PACKAGING.md)
- [Tests and exact-model qualification](doc/VERIFICATION.md)
- [Architecture and renderer boundaries](doc/ARCHITECTURE.md)

Templarity code and its own documentation use the
[Boost Software License 1.0](LICENSE_1_0.txt). See [copyright](COPYRIGHT.txt),
[third-party notices](THIRD_PARTY.md), and [contributing](CONTRIBUTING.md).
