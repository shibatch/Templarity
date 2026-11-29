# Release packages

The first release is version **1.0.0**. See the
[compatibility policy](ABI_COMPATIBILITY.md) for the two shipped C headers,
same-major CMake selection, and ELF SONAME `libtemplarity.so.1`.

| Artifact | Contents |
|---|---|
| `templarity-1.0.0-source.tar.gz` | Complete tracked source tree: both APIs and workers, tests, samples, contracts, fixtures, qualification tools and documentation, including applicable third-party license and notice records |
| `templarity-1.0.0-linux-x86_64-static.tar.gz` | Static native library, both headers, relocatable CMake config/target, sample sources, project license/copyright, and Apache-2.0 formatter attribution |
| `templarity-1.0.0-linux-x86_64-shared.tar.gz` | Same installed interface with the ELF shared library and its symlinks |
| `SHA256SUMS` | SHA-256 for the three archives |

The binary release archives are built on Ubuntu 22.04 x86_64 and are
native-only. They contain no worker executable or provisioner, CPython,
Python packages, model templates, tests, or runtime data. They can be
extracted anywhere and do not use the producer checkout or build tree.
Consumers must use a compatible target toolchain and runtime; the
fallback wheel support floor is not a binary package ABI guarantee.
No Windows package or loader qualification is claimed.

Use the [native example](INSTALL.md#render-without-python) for the exact
Gemma 4 templates or the [source install](INSTALL.md) to run general Jinja
with a managed worker. `DESTDIR` and CPack staging do not provision host
environments; `REQUIRED` is for a real install into its final prefix.

## Release verification and publication

Review the exact candidate commit. On Ubuntu 22.04 x86_64, from that
commit create the complete source archive and run the
[release qualification](VERIFICATION.md#release-archive-check).
Use those verified archives and SHA-256 values; do not attach assets
from another build or publish an unverified rebuild. GitHub Actions runs
the release checks on candidate changes and retains the Ubuntu 22.04
outputs as a workflow artifact.

Only after final approval, create annotated tag `v1.0.0` on the verified
commit and publish a GitHub Release with the
[release notes](RELEASE_NOTES.md), three archives, and `SHA256SUMS`.
Confirm the tag resolves to that commit and that the published filenames
and digests match. Repository visibility is a separate owner setting.
