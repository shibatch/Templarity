# First Reference Profile Qualification

## Outcome

T0.1 qualified and froze the first Templarity reference compatibility profile:

```text
hf-transformers-b3a36037-cpython314-jinja316-v1
```

The profile is bounded to the exact Transformers source, CPython, Jinja2,
MarkupSafe, and behavior described below. It is not a claim of general Jinja
compatibility. Its qualification lock is specific to Linux x86_64 and does not
establish equivalent artifacts or behavior on another platform.

The machine-readable profile is
[`profile.json`](../profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json).
The complete qualification environment is recorded by
[`environment-lock.json`](../profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/environment-lock.json)
and the hash-checking pip input
[`qualification-requirements-linux-x86_64-cpython-3.14.txt`](../profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/qualification-requirements-linux-x86_64-cpython-3.14.txt).
These are T0.1 evidence formats, not the future runtime registry schema.

## Identity layers

The qualification keeps the following identities distinct:

- The semantic compatibility profile pins CPython 3.14.4, Jinja2 3.1.6,
  MarkupSafe 3.0.3, packaging 26.2, and the exact Transformers Git commit.
- The Git commit and tree authenticate the official Transformers source.
- Individual source-file byte counts and hashes authenticate the files used to
  derive observable behavior.
- Installed distribution versions and wheel hashes identify the actual
  qualification environment.
- The environment lock identifies the complete transitive runtime environment
  and the build toolchain used for the Transformers qualification wheel.
- Platform-specific CPython and binary wheels are qualification artifacts, not
  universal profile artifacts.

No claim is made that the generated Transformers wheel or complete environment
is byte-reproducible. The official source commit and tree remain authoritative;
the generated wheel hash identifies only the artifact installed for this
qualification run.

## Official Transformers authority

| Field | Frozen value |
|---|---|
| Repository | `https://github.com/huggingface/transformers.git` |
| Commit | `b3a36037d3feb22e3f0174b3dd4248fcc0f0f722` |
| Tree | `28cbc41359c860a1e1727958ca5037d2abf3a01b` |
| Declared distribution version | `5.15.0.dev0` |
| Commit date | `2026-08-01T16:46:16Z` |
| License | Apache License 2.0 |

The commit was fetched directly by full object ID from the official GitHub
repository. It was not resolved through a branch, tag, release name, installed
package, or community mirror.

### Source identities

| Path at the frozen commit | UTF-8 bytes | SHA-256 |
|---|---:|---|
| `src/transformers/utils/chat_template_utils.py` | 26,143 | `3125114cf05646e7bc526ec30a6838da15bc9aa4591e42527e1012eaca3d276d` |
| `src/transformers/tokenization_utils_base.py` | 182,540 | `97341112deb0fddb89aeba99289f30f75bdc126530e43e2544a673d0df826df3` |
| `src/transformers/processing_utils.py` | 118,640 | `77386cb128481c3bc5bd330f6a6687d69822e9eacb8072d2f3c3fc930f426483` |
| `src/transformers/utils/import_utils.py` | 120,482 | `e318738bfb300c41a34b687ce59243737fd3dd7c285549b61fd4a5c7bcb177f9` |
| `src/transformers/__init__.py` | 41,741 | `ef4501a91ea73c54e6cf7957ce4bd466b332c0458e8eb45dec5178e652300e3f` |
| `src/transformers/dependency_versions_table.py` | 3,142 | `d66078bb8ae54ddcad853a8659355f7760a4478ebd98c89093f0a39b810ef23a` |
| `setup.py` | 12,999 | `9fcd7544d873564e80e07a62a1521e57107a86ef8136b61565c322cb89b540ea` |
| `pyproject.toml` | 6,238 | `664853c1634a81a724b796beb78c93ec35bea93347d74ded440425df630c02e4` |
| `LICENSE` | 11,418 | `77fd4710def9ec3c0f6225800e0235f15a425abd4a8b03559127fcd782612049` |

The first three values exactly match the hashes previously recorded by the
supportability audit in `doc/PROJECT_PLAN.md`. A source-file hash is not a
repository, archive, built wheel, or installed-distribution identity.

### Declared package constraints

The frozen source declares Python 3.10 through 3.14 and generates
`python_requires >=3.10.0`. Its hard runtime dependencies are
`huggingface-hub>=1.5.0,<2.0`, `numpy>=1.17`, `packaging>=20.0`,
`pyyaml>=5.1`, `regex>=2025.10.22`, `tokenizers>=0.22.0,<=0.23.0`,
`typer`, `safetensors>=0.8.0`, and `tqdm>=4.60`. The `chat_template` extra adds
`jinja2>=3.1.0`, which in turn requires MarkupSafe.

The qualification resolves those ranges to exact artifacts. Packages pulled
only as transitive runtime dependencies remain in the environment lock but do
not become semantic profile identities merely because they were installed.

## Qualification environment

The semantic versions are:

| Component | Exact identity | Role |
|---|---|---|
| Python | CPython 3.14.4 | language/runtime semantics |
| Transformers | commit `b3a36037d3feb22e3f0174b3dd4248fcc0f0f722`; installed version `5.15.0.dev0` | wrapper and helper source |
| Jinja2 | 3.1.6 | parser, environment, sandbox, filters, tests, undefined behavior |
| MarkupSafe | 3.0.3 | escaping and markup behavior used by Jinja2 |
| packaging | 26.2 | version comparison used by the Jinja availability check |

The qualification platform was Ubuntu 26.04, Linux 7.0.0-28-generic,
x86_64, glibc 2.43, and ABI `cpython-314-x86_64-linux-gnu`. The CPython
installation was identified as Ubuntu package version `3.14.4-1ubuntu0.1`; the
five Python interpreter/stdlib/venv Debian artifact hashes and the executable
hash are in `environment-lock.json`.

The runtime environment contained 29 distributions including Transformers.
Every non-Transformers artifact is exactly pinned with its selected wheel hash
in the qualification requirements file. Transformers was built from the exact
Git commit and tree in a network-isolated build step with exactly:

- setuptools 80.9.0, wheel SHA-256
  `062d34222ad13e0cc312a4c02d73f059e86a4acbfbdea8f8f76b28c99f306922`;
- wheel 0.45.1, wheel SHA-256
  `708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248`;
- packaging 26.2, wheel SHA-256
  `5fc45236b9446107ff2415ce77c807cee2862cb6fac22b8a73826d0693b0980e`.

The resulting qualification wheel was
`transformers-5.15.0.dev0-py3-none-any.whl`, SHA-256
`eb33fa92c16035b369f1d3aac34f997ece88802bb26d06483dcf8bad94691dc0`.
That wheel hash is evidence for this run, not the source authority and not a
promise that an independent future build will reproduce identical wheel bytes.

Pillow and torch were deliberately absent. Their presence affects optional
callable-tool type conversion in the reference helper. Templarity production
does not accept executable callables, so those optional conversions are not
part of the frozen production input contract.

## Bounded Jinja surface

The exact environment is `jinja2.sandbox.ImmutableSandboxedEnvironment` with
`trim_blocks=True`, `lstrip_blocks=True`, and ordinary
`jinja2.runtime.Undefined`. The enabled extensions are Jinja's loop-control
extension and Transformers' local `AssistantTracker` extension implementing
the `generation` tag.

The complete global set observed in both clean environments was:

```text
cycler dict joiner lipsum namespace raise_exception range strftime_now
```

The complete filter set was:

```text
abs attr batch capitalize center count d default dictsort e escape
filesizeformat first float forceescape format groupby indent int items join
last length list lower map max min pprint random reject rejectattr replace
reverse round safe select selectattr slice sort string striptags sum title
tojson trim truncate unique upper urlencode urlize wordcount wordwrap xmlattr
```

The complete test set was:

```text
!= < <= == > >= boolean callable defined divisibleby eq equalto escaped even
false filter float ge greaterthan gt in integer iterable le lessthan lower lt
mapping ne none number odd sameas sequence string test true undefined upper
```

Transformers replaces Jinja's HTML-escaping `tojson` filter with a direct call
to `json.dumps`. Defaults are `ensure_ascii=False`, `indent=None`,
`separators=None`, and `sort_keys=False`; templates may supply those four
options. Unicode therefore remains literal by default, and mapping insertion
order is observable when sorting is not requested.

`raise_exception(message)` raises `jinja2.exceptions.TemplateError`.
`strftime_now(format)` calls the process-local `datetime.now().strftime(format)`.
The `generation` extension records Python string character offsets, not UTF-8
byte offsets or token offsets. Qualification rendered `pre雪xpost` and observed
the generated character range `(3, 5)`.

### Undefined, null, and whitespace

A missing value stringifies to an empty string and is false in a condition.
Arithmetic on the same undefined value raises `UndefinedError`. An explicit
Python `None` is not undefined: `{{ value is none }}` is true and direct
stringification produces `None`. The wrapper and future request schema must
therefore preserve missing versus null.

With the frozen whitespace options, the qualification template
`A\n{% if true %}\nB\n{% endif %}\nC` rendered exactly `A\nB\nC`.
Jinja emits Python Unicode strings; UTF-8 encoding is the renderer boundary
defined by the project plan.

### Observable Python attributes and methods

The sandbox permits public attributes unless Jinja classifies an attribute as
an internal Python attribute. Names beginning with `_` are rejected. Callables
are permitted unless marked `unsafe_callable` or `alters_data`. String public
methods such as `strip`, `split`, `startswith`, `endswith`, and case conversion
are consequently observable, as are non-mutating mapping methods such as
`items`.

Because the environment is immutable, mutating methods are rejected for the
known mutable ABCs and `deque`. This includes set `add`/`update` operations,
mapping `clear`/`pop`/`setdefault`/`update`, sequence
`append`/`extend`/`insert`/`pop`/`remove`/`reverse`/`sort`, and deque mutation.
The probe confirmed that list `append` raises `SecurityError`. This is the
bounded Jinja 3.1.6 sandbox surface; it is not permission to expose arbitrary
host objects or a claim of compatibility with general Jinja applications.

## Transformers wrapper semantics

### Template ownership and selection

Tokenizer-owned lookup behaves as follows:

1. If the tokenizer has a template map and the explicit string equals a map
   key, that named template is selected.
2. Without an explicit string, any non-null `tools` value, including an empty
   list, selects `tool_use` when that key exists.
3. Otherwise `default` is selected when it exists.
4. A map with neither applicable key raises `ValueError` and lists sorted
   available names.
5. An explicit string that is not a map key is treated as template source, not
   as a missing-name error.
6. A single stored template is used when no explicit template is supplied;
   absence of both raises `ValueError`.

Processor-owned lookup differs:

1. An explicit string equal to a map key selects that template; a non-key
   string is treated as template source.
2. Without an explicit string, only `default` is selected from a map.
3. `tools` does not implicitly select `tool_use`.
4. A map without `default`, or complete absence of a template, raises
   `ValueError`.

Tokenizer loading accepts one standalone `chat_template.jinja` as `default`
and additional named `.jinja` files as a map. Processor loading also recognizes
the legacy `chat_template.json`; combining that legacy file with separate named
templates is rejected. Exact file acquisition remains host-authentication work
for Templarity rather than an implicit renderer filesystem operation.

### Wrapper preprocessing and options

The reference wrapper converts Python functions and methods into JSON-schema
tool descriptions using type hints and Google-style docstrings. Other non-dict
tool values raise `ValueError`. Templarity production requests accept only
data-only tool schemas and reject executable callables; callable conversion is
reference qualification behavior, not a production input feature.

When `documents` is present, each element must be a dict or the wrapper raises
`TypeError`. The wrapper does not itself enforce the recommended `title` and
`text` keys.

`add_generation_prompt` is passed to the template without adding output by
itself. For `continue_final_message`, the wrapper deep-copies the conversation,
selects `content` or the caller-named final field, appends a private marker,
and requires that field name to appear textually in the template. Structured
content uses the last block containing `text`. After rendering, absence of the
final value or marker raises `ValueError`; otherwise the marker and following
suffix are removed, preserving spacing when possible and using `rstrip` when
the template trimmed marker spacing. Combining `continue_final_message` with
`add_generation_prompt` raises `ValueError` before rendering.

Tokenizer tokenization is outside Templarity but the reference wrapper, when
asked to tokenize, always passes `add_special_tokens=False`. Templarity stops
at rendered UTF-8 plus its host-tokenization contract.

### Processor render-only normalizer

Before Jinja and even when `tokenize=False`, processor rendering replaces each
OpenAI-style block

```json
{"type":"image_url","image_url":{"url":"opaque:image-0"}}
```

with

```json
{"type":"image","url":"opaque:image-0"}
```

The reference mutates the copied/provided message structure in place at that
stage and does not load the media when tokenization is false. This behavior is
distinct from tokenizer-owned rendering and must be represented by a distinct
render-input normalizer identity. The final identity naming scheme remains a
T0.2 decision; the behavioral distinction is frozen by this profile.

## Determinism classification

| Input or environment source | Classification for this profile |
|---|---|
| Explicit `current_date` request field | Bounded request data. Deterministic only when the template consumes this value directly. |
| `strftime_now` | Rejected for qualified production/fallback comparison. It reads the process-local current clock; equivalence to explicit `current_date` has not been proven. |
| Locale | Probe environment frozen to `LC_ALL=C`; templates depending on locale-sensitive date formatting are rejected. |
| Timezone | Probe environment frozen to `TZ=UTC`; this does not make the current clock deterministic. |
| JSON/mapping insertion order | Observable and retained as ordered input unless the template explicitly sorts. |
| Python hash randomization | Irrelevant to the qualified ordered inputs; probes with seeds `1` and `987654` were identical. |
| Filesystem paths | Rejected as implicit template-visible input. |
| Environment variables | Rejected as implicit template-visible input. |
| Package discovery | Frozen by the complete lock and the recorded absence of Pillow and torch. |
| Platform behavior | Qualification is Linux x86_64 only; other platforms remain unqualified. |

An explicit date allows deterministic native/Python comparison for templates
written to consume that explicit field. It does not override or emulate the
pinned source's `strftime_now` global. A later worker/helper contract must be
separately qualified before templates that invoke `strftime_now` can be
accepted.

## Qualification procedure and evidence

The evidence run performed these steps without model weights, media access, or
model inference:

1. Initialized two independent official Transformers Git checkouts and fetched
   the required full commit directly.
2. Verified the commit and tree and checked every recorded source byte count
   and SHA-256.
3. Downloaded exact CPython Ubuntu artifacts and exact Python wheels, retaining
   artifact SHA-256 values.
4. Built Transformers from the second verified checkout using only the pinned,
   offline build toolchain recorded above.
5. Created two independent `venv --without-pip` runtime environments.
6. Installed the same exact wheel set offline with no dependency resolver and
   no editable or mutable source installation.
7. Ran the same temporary qualification probe under `LC_ALL=C`, `TZ=UTC`, and
   two different explicit Python hash seeds.

Both environments contained exactly the 29 distributions listed in
`environment-lock.json`. Both matched the running interpreter and installed
source identities. The probe verified:

- environment class, extensions, globals, filters, tests, whitespace options,
  and undefined behavior;
- Transformers `tojson`, Unicode, ordering, exception, public-method sandbox,
  and generation-tracking behavior;
- tokenizer and processor template-map selection differences;
- callable tool conversion and invalid tool/document errors;
- generation prompt and continuation handling, including the mutual-exclusion
  error;
- processor `image_url` normalization at `tokenize=False`; and
- exact installed byte counts and hashes for the three audit source files.

The two normalized probe outputs were byte-identical with SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
No unpinned package was present in either runtime environment or the retained
build environment.

### Retained offline probe

The exact probe, its complete expected normalized output, and its offline
verifier are retained under
[`qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/`](../qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/).
This path contains qualification evidence only. It is not production renderer
or worker code and does not establish the future test-suite layout.

| Retained artifact | Bytes | SHA-256 |
|---|---:|---|
| `probe.py` | 11,685 | `8180b49c51789aa6f3c44bf0997b75c03a0e1bb00b25caa83a4631258380991c` |
| `expected-output.json` | 6,179 | `9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0` |
| `verify_probe.py` | 4,374 | `aade42cce6331448e864fd9e5154329379d00ec98ff1b87214b6f95420b14388` |
| `evidence-manifest.json` | 2,582 | `0289437fac9b7c01acadd995943ed6d0e44d464e0508336661af893be133af3b` |

All messages, tools, documents, template maps, template source strings,
normalizer inputs, and option values are embedded in `probe.py`. The complete
expected UTF-8 output is retained rather than regenerated from a summary. Its
serialization is `json.dumps(..., ensure_ascii=False, sort_keys=True,
indent=2)` followed by the single LF emitted by `print`. The explicit hash seed
is normalized to `explicit-but-excluded-from-identity` in the output.

From the repository root, set `QUALIFICATION_PYTHON_E` and
`QUALIFICATION_PYTHON_F` to the CPython executables in two independently
reconstructed environments matching `environment-lock.json`. The exact
offline invocations are:

```text
env -i LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 "$QUALIFICATION_PYTHON_E" qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/verify_probe.py
env -i LC_ALL=C TZ=UTC PYTHONHASHSEED=987654 PYTHONDONTWRITEBYTECODE=1 "$QUALIFICATION_PYTHON_F" qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/verify_probe.py
```

The verifier checks the retained probe and expected-output hashes, installs a
Python audit hook that rejects every `socket.*` event, executes the probe, and
requires exact output bytes and 31 required observation families. It fails if
no checks are selected or executed. It performs no package installation,
network access, model or media download, inference, or scratch-output write.
Each successful invocation prints the expected output digest above.

## Reconstruction contract

A clean reconstruction must:

1. obtain CPython 3.14.4 for the recorded ABI/platform and verify its package
   artifacts;
2. fetch the official Transformers repository by the full commit, verify the
   tree and source hashes, and never substitute a branch or tag;
3. install the exact hashed build toolchain offline and build Transformers;
4. create a runtime environment without inherited site packages;
5. install the hashed qualification requirements with `--require-hashes`;
6. install the built Transformers wheel with `--no-deps`; and
7. verify the installed version and core source hashes before probing.

Reconstruction must not depend on a user site, editable installation, mutable
checkout, pip cache, or pre-existing virtual environment. A newly built
Transformers wheel may have different container bytes; that does not authorize
a changed source commit/tree or changed installed source files.

## T0 boundary

This result completes only T0.1. It does not freeze request/result schema,
limits, ownership, the final C ABI, worker handshake, registry runtime, or any
formatter. Those remain T0.2 or later work in `doc/PROJECT_PLAN.md`.
