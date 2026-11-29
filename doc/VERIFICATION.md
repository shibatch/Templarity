# Verification

## Routine regression tests

The native build and normal CTest suite use neither model inputs nor Python.
Use Debug to keep the assertion-based tests active:

```sh
tools/run_with_deadline.sh 10m cmake -S . -B build-test \
  -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_FALLBACK_POLICY=OFF
tools/run_with_deadline.sh 10m cmake --build build-test --parallel
tools/run_with_deadline.sh 10m ctest --test-dir build-test \
  -j "$(nproc)" --no-tests=error --output-on-failure
```

Passing those tests alone does not qualify the real worker. If a worker is
already provisioned, configure with
`-DTEMPLARITY_V0_2_TEST_MANAGED_ROOT=/absolute/path/to/root` to exercise its
render and lifecycle paths as part of CTest.

## Release archive check

Use a clean tracked commit and prepare an existing compatible CPython and
the [closed wheelhouse](INSTALL.md#standalone-source-install). Create a
complete source tarball and run:

```sh
mkdir -p "$HOME/tmp"
stage=$(mktemp -d "$HOME/tmp/templarity-artifacts.XXXXXX")
mkdir "$stage/output"
git archive --format=tar.gz --prefix=templarity-1.0.0/ \
  --output="$stage/source.tar.gz" HEAD
tools/run_with_deadline.sh 20m bash qualification/release/verify.sh \
  "$stage/source.tar.gz" "$stage/output" "$CPYTHON" "$WHEELHOUSE"
```

The check builds, installs, packages and tests from the extracted source
without Git or the producer checkout. It verifies native-only static and
shared archives, both public headers, the ELF exports and SONAME, installed
license files, independently configured installed C/C++ sample projects,
native Gemma 4 rendering without an interpreter on PATH, and real-worker
CTest and rendering. External consumers run after the producer source
and builds have been moved. A focused finite-number worker
qualification also runs before that move. The script does not download
anything; its worker install uses the supplied wheels. Its output directory
contains the archives and SHA-256 checksums; remove the scratch directory
once those outputs are no longer needed.

The release workflow exercises Ubuntu 22.04 with CPython 3.11 and
Ubuntu 24.04 with CPython 3.14. Only the 22.04 job provides binary release
artifacts. Workflow runs are not an automatic publishing mechanism.

## Exact-template and feature qualification

These are separate from CTest. They require the pinned reference environment
and, for host token-ID comparisons, the named independent tokenizer probe.
They are not required to build or run Templarity.

| Evidence | Qualified scope and reproduction |
|---|---|
| Mistral and Mixtral | [Three exact legacy Instruct text revisions](LEGACY_TEXT_QUALIFICATION.md) |
| SmolLM3 and Qwen2.5 | [Two exact Apache-2.0 adaptations](DERIVED_TEMPLATE_QUALIFICATION.md), including continuation and whitespace |
| Qwen3 | [Three exact official revisions](QWEN3_TEMPLATE_QUALIFICATION.md), hybrid and Instruct-2507, with native/worker/host parity |
| Gemma 4 | [Five exact instruction revisions](GEMMA4_TEMPLATE_QUALIFICATION.md), native/worker parity, Vulformer CHAT render handoff and HF token IDs, not HTTP, processor or media expansion parity |
| Unsloth Gemma 4 31B | [Exact GGUF template member](GEMMA4_TEMPLATE_QUALIFICATION.md#unsloth-gemma-4-31b-gguf-template), native/worker and reference render parity; no GGUF token-ID or host qualification |
| Linked Apache admission | [Offline v3 model-card link validation](LINKED_APACHE_ADMISSION.md), including NOTICE handling |
| Private worker and bounded inputs | [Worker lifecycle](WORKER_LIFECYCLE_QUALIFICATION.md), [fallback matrix](FALLBACK_SUPPORT.md), [time-helper](STRFTIME_NOW_AMENDMENT.md) and [finite numbers](JSON_NUMBER_AMENDMENT.md) |
| Reference oracles and admission | [Frozen reference profile](REFERENCE_PROFILE_QUALIFICATION.md) and [T1 tools](T1_REFERENCE_TOOLING.md) |

## Historical qualifications

The source release includes the original tools and machine authorities. Some
tools intentionally authenticate the exact implementation, package inventory,
or documents of an earlier Git revision. Do not update the expected hashes
or rewrite the old runner to make it accept the release tree. For these tools
clone (or fetch) the project history, use a detached worktree at the relevant
revision, then run its own documented commands with the required external
environment. A standalone release tarball does not include Git history.

| Historical tooling | Matching Git revision |
|---|---|
| T0.3 / T1.1 v2 / legacy T3.5 | `f4a9edf1a32768f33545d3687c99260aabe790e7` / `e6536de9cbadeaf918c0198e7add6f90418a8437` / `fb14442` |
| T4.1 / T4.2 / T4.3 / T4.4 | `d283169` / `8910d05` / `5a708c754da49074f2b49916cbe234a4e0d016e1` / `8600b3f` |
| T4.5.2 / T4.5.3 definition qualification | `865a6f0483331868cb7300c5960c3d420fbb872c` / `0494a4383c120f1c7e3e4270e9415c0cfe20e54d` |
| T4.5.4 / T4.5.5 / T4.5.6 | `672ea709c1bd38fb2492ea67b2baaf4d40f4b955` / `0fc03f6` / `7f66a15` |
| T4.5.7 / T4.5.8 | `7175c7f` / `e08c478` |
| Time-helper predecessor | `94848c34954b3f4dd0a6bfdfffaa68693fce326b` |

For example:

```sh
git worktree add --detach "$HOME/tmp/templarity-t453" 0494a43
```

For example, T4.5.2 tests that editing the then-current direction document
does not change the frozen contract identity. The old direction document is
intentionally absent from the current release tree.

The [supportability audit at the pre-release baseline](https://github.com/shibatch/Templarity/blob/092defa6b728a044207860217ae3b08d7ace56d2/doc/PROJECT_PLAN.md#19-supportability-audit-2026-08-02)
is unchanged in Git history. It records observations and candidate research,
not today's feature or support guarantees.
