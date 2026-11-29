# Package and ABI compatibility

`1.0.0` is the first formal Templarity release. The installed CMake package
version is `1.0.0` and config-mode version selection accepts the requested
version or a newer version within major 1. Requests for another major are
not accepted. The Linux shared-library SONAME is `libtemplarity.so.1`.

Both C generations are shipped by the same library:

| Generation | Installed header | API and ABI constants | Public exports |
|---|---|---|---:|
| Recommended | `<templarity/templarity_v0_2.h>` | 2 and 2 | 9 |
| Legacy | `<templarity/templarity.h>` | 1 and 1 | 16 |

Package major, SONAME, and C API/ABI identifiers are independent. Releases
within major 1 preserve the installed headers and CMake target, public C
symbol names and calling conventions, existing structure layouts and numeric
values, and documented calling behavior. This does not identify the
pre-release builds that used the same labels as supported release artifacts.
Legacy does not mean that a v0.1 worker can be used with v0.2 or vice versa.

The legacy API is retained without feature expansion. New applications use
[v0.2](API.md). Worker protocol, discovery and environment internals, build
tree details, private maintenance CLI, diagnostics text, development tools,
and qualification artifact formats are not covered by the public C ABI
promise. No promise is made for unqualified operating systems or loaders.
