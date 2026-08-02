# T1 Reference and Admission Tooling

## Scope

T1.1 provides development and publication tooling only. It does not add a
production renderer, registry, Python worker, fallback implementation, public
ABI, model-support claim, or runtime dependency. The runner executes only a
project-owned synthetic template during this phase; model-specific oracle
fixtures remain T1.2 work.

The tooling consumes the frozen
`hf-transformers-b3a36037-cpython314-jinja316-v1` profile without changing it.
The exact linkage is recorded in
[`environment-link.json`](../qualification/t1.1/environment-link.json). No
direct or transitive dependency was added.

## Pinned offline runner

Run the reference observation from the repository root with an independently
reconstructed frozen environment:

```sh
env -i LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 \
  "$QUALIFICATION_PYTHON" tools/t1_1/reference_runner.py \
  --input fixtures/t1.1/synthetic-repositories/notice-present/runner-input.json \
  --source-root fixtures/t1.1/synthetic-repositories/notice-present
```

`QUALIFICATION_PYTHON` is the CPython executable in a reusable environment
under `~/venv/`, reconstructed from the frozen T0.1 hashed requirements and
exact qualification wheel. The two retained qualification environments use
`~/venv/templarity-hf-b3a36037-cpython314-a` and
`~/venv/templarity-hf-b3a36037-cpython314-b`; they are reused rather than
deleted after each task. Before rendering, the runner verifies the profile,
environment lock, evidence,
interpreter build and executable, recorded Ubuntu/kernel/architecture/glibc
platform, complete installed distribution set, semantic versions, and
authoritative installed Transformers source hashes. It directly calls the
frozen Transformers chat-template helper; it does not implement Jinja.

Execution accepts only an explicit local input and repository-relative local
template path. A Python audit hook rejects socket operations. The runner never
installs a package, resolves a remote identifier, discovers model metadata, or
downloads a source, tokenizer, processor, model, or dependency. Task-relevant
network use outside this process may still be used to reconstruct pinned
dependencies or verify primary sources; that does not grant runtime network
authority.

Input and template files are size-checked before decode. JSON uses strict UTF-8,
rejects a BOM, NUL, duplicate keys, non-finite values, floating-point values,
unknown top-level fields, excessive nesting, and excessive node counts. The
input preserves member insertion order and preserves missing, null, and empty
values. Before calling the pinned helper, the process installs address-space
and CPU limits and rejects known nondeterministic Jinja globals and filters.
The logical rendered-byte bound is checked immediately after the indivisible
pinned render call, before observation publication; the process resource limit
is the pre-render allocation backstop. These are development limits, not the
frozen T0 runtime limits.

Retained observations are UTF-8 JSON with keys sorted lexicographically,
minimal separators, literal Unicode, and one final newline. Identities use
SHA-256 over exact input and template bytes. Observations contain no timestamp,
temporary path, local environment path, locale-dependent value, or hash-seed
ordering. Every observation also binds the authenticated T1.1 contract identity
and a deterministic implementation identity covering the shared strict-input
helpers and runner source that produced it.

## Exact-file source admission

The closed record shape is
[`templarity.template-source-admission.v1.schema.json`](../schemas/templarity.template-source-admission.v1.schema.json),
the mechanical policy is
[`admission-policy.json`](../contracts/t1.1/admission-policy.json), and the
development bounds are
[`development-bounds.json`](../contracts/t1.1/development-bounds.json).
Validate a candidate without publication:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tools/t1_1/admit_source.py \
  --record fixtures/t1.1/valid/notice-present-admission.json \
  --evidence-root fixtures/t1.1/synthetic-repositories/notice-present
```

Supplying `--publish PATH` writes the canonical record with exclusive creation
only after every check passes. Each invocation owns a uniquely created staging
directory below `~/tmp/`; the complete staged file is hard-linked without
overwrite to the final path. The staging and output directories must be on the
same filesystem, and the tool rejects the operation before writing when they
are not. A failed or partial write, including a failure after the link, removes
that exact target and staging directory. Candidate inspection and qualification
scratch belong under `~/tmp/`; reusable virtual environments belong under
`~/venv/`. Rejected source bytes and partial records are never retained in the
repository.

An admitted record binds an HTTPS official repository, immutable 40-hex Git
revision and tree, repository-relative source path, Apache-2.0 evidence and
exact-file coverage basis, attribution decision, present notice evidence or
authenticated absence tied to the same repository/revision/tree, public
ungated access, an explicit human admission decision, the frozen profile, the
authenticated T1.1 admission-contract identity, serialization, and record
identity. Authenticated absence uses the general closed
[`repository-tree-evidence` schema](../schemas/templarity.repository-tree-evidence.v1.schema.json),
not a synthetic-repository-only format. It must declare a complete recursive
tree, include the exact source and license-evidence paths, and prove absence of
the policy-derived root candidates `NOTICE`, `NOTICE.txt`, and `NOTICE.md`.

Two source storage forms are admitted. `standalone_utf8` binds the exact source
file bytes after strict UTF-8 decoding without normalization.
`json_string_member` separately binds the complete strict-UTF-8 JSON container
byte count and SHA-256, a closed `top_level_member` selection rule, and the
UTF-8 byte count and raw SHA-256 of the decoded string. Duplicate container
keys, a missing selected member, a non-string selected member, or NUL in the
selected string fail closed. Unselected upstream metadata may contain any
syntactically valid JSON number; numbers are retained as opaque parser tokens
so they cannot be confused with a selected string, while byte, nesting, and
node limits still apply to the complete container.
The record identity is SHA-256 over canonical JSON for the complete record
excluding `provenance_record_identity`, without a trailing newline. The
retained record adds one final newline.

The verifier proves local byte counts and hashes, explicit JSON types, closed
fields, bounded depth and node counts, immutable syntax, bounded canonical
relative paths, allowlist membership, access flags, consistency of the supplied
evidence, explicit decisions, admission-contract identity, deterministic
serialization, stable path-free CLI rejection, uniquely owned qualification
scratch, and failure-atomic publication. It authenticates the exact
policy, bounds, and schema bytes before admission. It cannot prove repository
authenticity from local files, interpret a license, decide whether license text
legally covers a file, or supply legal approval. Those judgments must be
explicit evidence reviewed by a human; a repository or model-card license label
is never admitted automatically. The initial allowlist is Apache-2.0 only.
Policy-excluded, gated, custom, ambiguous, missing, mutable, or inconsistent
evidence fails closed.

## Qualification

From each clean frozen environment, run:

```sh
env -i LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 \
  "$QUALIFICATION_PYTHON" qualification/t1.1/verify.py
```

The suite executes both positive admission records, the synthetic runner at
two hash seeds and by repetition, exact-fit bounds, every case declared in the
negative inventory, environment linkage, manifest identities, the frozen T0
baseline, and documentation hygiene. An empty selection is an error. The
expected normalized outputs and all retained synthetic material are covered by
the T1.1 manifests.
