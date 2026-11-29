# Worker and development candidate packages

This document records the exact historical ABI v0.1 distribution evidence.
It is not the production deployment plan for ABI v0.2. In ABI v0.2,
Templarity provisions an application-private fallback environment during
installation or explicit maintenance, and Transformers is retained as a
development/reference oracle unless a demonstrated semantic gap is separately
approved. See [current installation and platform support](INSTALL.md).

Rebuild these exact historical artifacts at the T4.3 revision listed in
[historical qualifications](VERIFICATION.md#historical-qualifications);
they are not the Templarity 1.0.0 release packages.

T4.5.5 introduced that production provisioning boundary. T4.5.6 publishes the
separate Linux x86_64 support matrix and current exact release selection; see
[`FALLBACK_SUPPORT.md`](FALLBACK_SUPPORT.md). Its inputs are not inherited from
the historical T4.3 development bundle. The production
environment excludes pip, setuptools, Transformers, tokenizers, retained T1
tools, and this development package. Offline and explicitly authorized
acquisition, failure-atomic maintenance, and runtime handoff are documented in
[`PRIVATE_FALLBACK_PROVISIONING.md`](PRIVATE_FALLBACK_PROVISIONING.md).

T4.3 qualified two candidate distribution boundaries, independently versioned
from each other and from the native library:

- `templarity-worker-0.1.0-linux-x86_64-cpython314.tar.gz`
- `templarity-development-0.1.0-linux-x86_64-cpython314.tar.gz`

The qualified environment is Linux x86_64 with an externally provisioned
CPython 3.14.4. These names are candidate-qualification names, not a stable
release naming policy. Windows remains unqualified and is assigned to the
future Windows integration phase coordinated with Vulformer.

## Worker boundary

The worker archive contains the unchanged `templarity-worker` 0.1.0 wheel, a
new wheel built offline from exact Transformers commit
`b3a36037d3feb22e3f0174b3dd4248fcc0f0f722` and tree
`28cbc41359c860a1e1727958ca5037d2abf3a01b`, and the exact 28 runtime wheels
from the frozen profile lock. Its generated `worker-requirements.txt` lock
closes the 30-wheel installed-worker inventory; the companion
`reference-requirements.txt` closes the exact 29-wheel frozen reference
environment without installing the worker distribution. It also contains applicable license files,
attribution and NOTICE status, an SPDX 2.3 JSON SBOM, an unsigned provenance
record, and a closed member manifest.

CPython, the OS, and a virtual environment are external prerequisites. Offline
installation into a fresh environment is a deployment operation. Runtime does
not invoke an installer, create an environment, access the network, or search
`PATH`; the host selects the exact absolute executable through
`ExplicitExecutable`.

The Transformers wheel is a T4.3 build artifact. Its wheel bytes need not match
the historical T0.1 qualification wheel; the authenticated source commit,
tree, and retained/installed semantic file identities must match the frozen
profile. Worker implementation, protocol, profile, nine requirements tuples,
and 17-success/10-error T3.5 behavior remain unchanged.

## Development boundary

The development archive contains an explicit closed repository-like tree for
the retained T0.1, T0.3, T1.1--T1.4, T3.3, and T3.5 verification, plus the
five exact T0.3 qualification dependency wheels. It depends on the exact
worker archive rather than duplicating its runtime wheelhouse. The tree
deliberately excludes `.git`, production native source and tests, CMake build
implementation, native libraries, build trees, virtual environments, model
weights, tokenizer vocabulary/merges, and inference material.

The retained T1.2 `tokenizer_config.json`, repository evidence, admission
records, and oracles remain development evidence under their recorded
Apache-2.0 decisions. They are not runtime tokenizer assets or a general model
support declaration. The development NOTICE retains the three exact Mistral
AI repository/revision attributions and records the admission evidence's
upstream-NOTICE absence.

Frozen T1 verifiers contain historical Git queries. The package-aware driver
uses assembly-time Git-blob path, byte-count, and SHA-256 evidence for every
referenced baseline and compares those identities with the extracted files
because the archive intentionally contains no `.git`. A focused one-byte
mutation proves that the shim reports a real frozen-path difference. All
semantic checks and exact artifact/manifests remain active. This is
reproducibility evidence, not a security boundary against a repository writer.

## Assembly and verification

[`package_bundles.py`](../tools/t4_3/package_bundles.py) accepts only the
repository's fixed source selection and exact pre-acquired wheel inputs. It
performs no network access, rejects non-regular inputs, writes deterministic
regular-file-only archives without overwriting an existing output, and
publishes no partial output on failure. Acquisition is a separate explicit
`pip download --require-hashes` and exact-source checkout phase.
Generated worker and Transformers wheels use the descriptor's fixed
`SOURCE_DATE_EPOCH`; the provenance records that build input.

The bundle manifest covers every regular member except itself and the
provenance record, avoiding circular identities. Wheel projects, the
third-party ledger, SPDX packages and checksums, license expressions, and
retained license paths are correlated as exact sets. The project-owned worker
SPDX package is directly checked for its exact name, purl and version,
BSL-1.0 expression, Templarity copyright, and retained license path. The pair
verifier reads each supplied archive once and requires the development
dependency record to identify the actual worker archive name, byte count, and
SHA-256 and the actual worker SBOM namespace, byte count, and SHA-256. The
development SPDX external document reference must identify that same SBOM;
the worker archive identity remains a separate dependency identity. The
completed archive byte count and SHA-256 are external observations. SBOM,
manifest, and provenance are unsigned distribution/reproducibility evidence;
none is runtime dispatch, registry, signature, or independent trust authority.

[`qualification/t4.3/verify.py`](../qualification/t4.3/verify.py) checks both
closed archives and exactly nine environment-independent negative categories,
including self-consistent ledger/SBOM mutations, a synchronized but incorrect
development-worker identity substitution, project-owned worker SPDX metadata
mutations, and the Git-baseline byte mutation. It obtains its wheel test input
from the supplied development archive. The extracted-tree driver is
[`qualify_development_bundle.py`](../tools/t4_3/qualify_development_bundle.py).

T4.4 subsequently exercised native package `1.0.0`, numeric C ABI 1,
`SOVERSION 1`, and same-major native CMake behavior. Those candidate facts do
not change, rebuild, or relabel these independently versioned `0.1.0` worker
and development packages. Final archive naming beyond the qualified names
remains a release decision. Independent clean Linux x86_64 qualification was
not available and is not claimed; it is not a gate for the superseding ABI
v0.2 work.
