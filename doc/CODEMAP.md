# Native Source Map

This map covers the native Templarity implementation and its direct tests. The
frozen logical and ABI contracts remain authoritative; this file records source
ownership rather than duplicating their rules.

| Module | Ownership | Direct tests |
|---|---|---|
| `include/templarity/templarity.h` | Frozen public C11/C++ candidate ABI | `tests/c11_smoke.c`, `tests/cpp_smoke.cpp`, `tests/abi_tests.cpp` |
| `src/checked_arithmetic.h` | Checked unsigned size arithmetic | `tests/core_tests.cpp`; limit normalization in `tests/abi_tests.cpp` |
| `src/status.h` | Typed internal status/detail propagation | `tests/core_tests.cpp`, `tests/abi_tests.cpp` |
| `src/utf8.h`, `src/utf8.cpp` | Single-pass strict UTF-8 ingress validation and typed validated views | `tests/core_tests.cpp`; ABI view validation in `tests/abi_tests.cpp` |
| `src/bounded_output.h`, `src/bounded_output.cpp` | Failure-atomic bounded rendered-byte construction | `tests/core_tests.cpp` |
| `src/formatter.h` | Internal formatter interface preserving validated Absent/Null/Value message-content and named special-token facts | `tests/core_tests.cpp` |
| `src/abi.cpp` | C linkage, structure/configuration validation, owned errors, and fail-closed T2.1 entry points | `tests/abi_tests.cpp`, both linked smoke consumers |
