# T1 Reference and Admission Tooling

## Scope

T1.1 provides development and publication tooling only. It does not add a
production renderer, registry, Python worker, fallback implementation, public
ABI, native formatter, or runtime dependency. T1.1 qualification executes
project-owned synthetic templates. T1.2 separately retains admission-gated
oracle fixtures for three exact Mistral/Mixtral legacy revisions; this is
development evidence, not runtime dispatch authority or a general family
support claim.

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

The current closed record shape is
[`templarity.template-source-admission.v2.schema.json`](../schemas/templarity.template-source-admission.v2.schema.json),
the mechanical policy is
[`admission-policy-v2.json`](../contracts/t1.1/admission-policy-v2.json), and the
development bounds are
[`development-bounds-v2.json`](../contracts/t1.1/development-bounds-v2.json).
V2 is a semantic migration. The byte-identical historical
[`contract-manifest-v1.json`](../contracts/t1.1/contract-manifest-v1.json)
retains and authenticates the v1 admission policy, development bounds,
admission schema, tree-evidence schema, and their aggregate identity. The
current [`contract-manifest-v2.json`](../contracts/t1.1/contract-manifest-v2.json)
authenticates the v2 artifact set and binds its `supersedes_contract_identity`
to the recomputed v1 identity. The current tool accepts only an explicitly
versioned v2 record. A v1 record cannot be submitted under v2 semantics, and a
v2 record fails the retained v1 version gate.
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

An admitted record binds an HTTPS repository, immutable 40-hex Git revision
and tree, repository-relative source path, a bounded human-reviewed repository
authority classification, Apache-2.0 evidence and exact-file coverage basis,
human coverage/conflict/per-file decisions, attribution decision, present
notice evidence or authenticated absence tied to the same
repository/revision/tree, public ungated access, an explicit human admission
decision, the retained Apache-2.0 text and obligation identity, the frozen
profile, the authenticated T1.1 admission-contract identity, serialization,
and record identity. Authenticated absence uses the general closed
[`repository-tree-evidence` schema](../schemas/templarity.repository-tree-evidence.v1.schema.json),
not a synthetic-repository-only format. It must declare a complete recursive
tree, include the exact source and applicable evidence paths, and prove absence
of the policy-derived root candidates `NOTICE`, `NOTICE.txt`, and `NOTICE.md`.

The closed `license.evidence_kind` discriminator selects one of two routes.
`in_tree_license_file` preserves the v1 exact-path, byte-count, SHA-256,
allowlist, coverage, attribution, and NOTICE behavior. The
`immutable_official_model_card_metadata` route requires an explicit
`official_publisher_repository` human authority decision and binds exact local
`README.md` bytes in the same immutable tree as the source. It uses the pinned
`huggingface_hub` 1.26.0 `ModelCard` parser on those local strict-UTF-8 bytes;
a duplicate-key guard uses the already pinned PyYAML `SafeLoader` before the
official parser. It performs no Hub lookup and retains the original README,
not reserialized YAML, as authority. Metadata must contain the exact string
`license: apache-2.0`; missing, non-string, `other`, custom, ambiguous,
conflicting `license_name`, or any `license_link` fails closed. Absence of
`license_link` is valid for this standard SPDX license.

The model-card route is forbidden if the complete tree contains `LICENSE`,
`LICENSE.txt`, `LICENSE.md`, `COPYING`, `COPYING.txt`, or `COPYING.md`. The
candidate must then use authenticated in-tree evidence or be rejected. A
community mirror, fork, repack, copied card, different repository/revision/tree,
or unknown authority cannot use publisher metadata.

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
policy, bounds, parser source, retained Apache-2.0 text, redistribution record,
and schema bytes before admission. It cannot prove publisher authority from an
organization name, interpret a license, decide whether repository-level
metadata legally covers a file, or supply legal approval. Those judgments must
be explicit evidence reviewed by a human. An unauthenticated, mutable,
mirrored, copied, or unreviewed label is never admitted; immutable
publisher-authored metadata establishes only the repository declaration under
the v2 evidence and review requirements. The initial allowlist is Apache-2.0
only. Policy-excluded, gated, custom, ambiguous, missing, mutable, or
inconsistent evidence fails closed.

## Qualification

From each clean frozen environment, run:

```sh
env -i LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 \
  "$QUALIFICATION_PYTHON" qualification/t1.1/verify.py
```

The suite executes all three positive admission records, including standard
Apache-2.0 model-card metadata without `license_link`, the synthetic runner at
two hash seeds and by repetition, exact-fit bounds, every case declared in the
negative inventory, environment linkage, manifest identities, the frozen T0
baseline, and documentation hygiene. An empty selection is an error. The
expected normalized outputs and all retained synthetic material are covered by
the T1.1 manifests.

## T1.2 exact-source oracle capture

T1.2 applies the project owner's explicit policy decision only to the three
immutable revisions listed in
[`capture-plan.json`](../contracts/t1.2/capture-plan.json): Mistral 7B Instruct
v0.1, Mistral 7B Instruct v0.2, and Mixtral 8x7B Instruct v0.1. Each published
v2 admission record binds the official repository URL, commit, tree, complete
tree inventory, exact `README.md` and `tokenizer_config.json` bytes, decoded
template identity, Apache-2.0 redistribution record, and the supplied human
coverage, conflict, per-file, attribution, and final-admission decisions. The
privacy-policy text in `extra_gated_description` is recorded as reviewed and
treated by that exact-revision decision as an access/data-handling notice, not
a conflicting redistribution term. This does not expand the Apache-2.0-only
allowlist.

Only after all three records passed `admit_source.py` did the repository retain
the evidence and invoke
[`capture_oracles.py`](../tools/t1_2/capture_oracles.py). Capture is offline,
locale/timezone/hash-seed/bytecode fixed, network guarded, bounded, and
failure-atomic: it stages the complete three-record directory below `~/tmp/`
and publishes it with Linux `renameat2(RENAME_NOREPLACE)` only after every case
succeeds. A destination created after preflight is never replaced. It neither loads
tokenizer assets nor downloads model weights, runs inference, or performs Hub
access.

The 27-case AST-derived plan covers initial-system selection, the user and
assistant branches, first-user behavior with and without a system message,
multi-turn alternation, empty and Unicode content, absent/false/true generation
prompt states, the empty loop after a system-only request, both alternation
guard failures, the explicit unsupported-role failure, enabled/disabled/null
`continue_final_message`, missing/null/empty BOS and EOS values, and
missing/null user, system, and assistant content. Every retained case embeds the complete frozen
`templarity.render-request.v1`; every success embeds the complete frozen
`templarity.render-result.v1`. The wrapper separately retains request/result
identities, outer profile/fallback policy, exact source/admission correlation,
or a structured reference error. The
shared raw template produced equivalent outcomes for the exercised plan; the
[`equivalence report`](../fixtures/t1.2/equivalence-report.json) expressly does
not create a canonicalization rule, registry entry, or claim beyond those
cases. The tokenizer identity authenticates the separate
[`development-tokenizer-contract.json`](../contracts/t1.2/development-tokenizer-contract.json).
That contract is configuration-correlation evidence only, not a complete
tokenizer asset, behavior, vocabulary, merge table, or token-ID identity.
Its identity is SHA-256 over the exact retained UTF-8 file bytes, including
formatting and the final newline; it is not a canonical-JSON identity.
Each planned error records the exact expected exception type and message. The
capture tool catches only the pinned reference render call and retains an error
only on a complete expectation match. Observation decoding, result
construction, and result validation occur outside that exception boundary, so
their unexpected `TypeError` or other failures stop capture as internal faults.

Run the complete T1.2 qualification from either frozen environment:

```sh
env -i LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 \
  "$QUALIFICATION_PYTHON" qualification/t1.2/verify.py
```

The suite revalidates all admissions, recaptures all 81 source/case outcomes,
checks exact and one-over bounds, executes every negative-inventory case,
tests failure atomicity, atomic no-replace publication and a raced destination,
rejects incomplete deterministic environments and network access, verifies
all manifests and correlations, proves frozen T0/T1.1 paths unchanged, and
rejects generated Python, tokenizer, and model residue.

## T1.3 identity, AST-surface, and candidate tooling

T1.3 applies only to the three admitted T1.2 sources. The offline
[`analyze_templates.py`](../tools/t1_3/analyze_templates.py) entry point starts
from each exact retained `tokenizer_config.json`, runs strict duplicate-key and
UTF-8 decoding, selects the string `chat_template` member, and recomputes the
decoded UTF-8 byte count and raw SHA-256. It verifies the complete admission,
repository URL, immutable revision/tree, source path, container, profile,
parser, tool, contract, oracle, plan, and equivalence identity chain before
publication. Contract authentication requires the complete ordered 32-path
inventory and rejects missing, substituted, non-canonical, or repository-
escaping paths, including self-consistent mutated manifests. This is a
repository-integrity and reproducibility check, not an independent security
boundary against a repository writer.
One invocation-scoped analysis context authenticates the contract,
parser/reference environment, policy, T1.2 evidence, and each source/admission/oracle
correlation once per CLI invocation. Each template is then decoded, parsed,
canonicalized, classified, and converted to a report once.

The development canonicalizer is
[`templarity-jinja-ast-canonicalizer-v1`](../contracts/t1.3/canonicalizer-v1.json).
It parses through the frozen Transformers-created immutable sandbox
environment, then encodes only explicitly allowed Jinja node classes and their
declared field order. Nodes, lists, tuples, null, Boolean, signed integers, and
UTF-8 strings have distinct typed encodings. Literal output and whitespace,
string values, ordered fields and containers, control flow, names, calls,
filters, tests, and special-token references remain represented. An unknown
node, field, scalar, parser condition, or bound fails closed. The canonical
identity hashes canonical JSON containing the canonicalizer version and exact
canonicalizer identity, parser identity, profile identity, and typed AST root. It is
a renderer/project-tool-computed publication identity, never caller authority
or runtime lookup authority.

Each closed
[`template-analysis` report](../schemas/templarity.t1.3-template-analysis.v1.schema.json)
records source facts, raw identity, authenticated parser/profile context,
canonical and AST-root identities, exact renderer-derived T1.2 capability
sets, ordered direct AST observations, and separately sorted derived name,
filter, and test classifications. It retains identities and bounded typed
surface values rather than a second template source. Empty unsupported and
unresolved arrays are affirmative results of the closed allowlist, not a claim
about a different template or parser.

The retained
[`candidate group`](../fixtures/t1.3/candidate-group.json) has status
`verified_same_raw_exercised_equivalence`: all three exact revisions share raw
identity
`sha256:796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596`
and carry the already authenticated T1.2 27-case rendered-byte and structured-
error parity. Its canonical identity is
`sha256:bfa54346f747e52c74c29c7e0b480b59fd1f0c692696de6429a2dba0cbebc4aa`.
The candidate builder consumes only reports and typed source/evidence facts
created by that analysis context. It performs no filesystem read, parser
construction, admission revalidation, or report reconstruction. The full
qualification separately reconstructs all retained reports and the candidate
group once and compares their complete bytes. Canonical-identity tampering and
a mutually consistent forged report tuple are retained as implementation-
correctness tests at that qualification boundary, not as protection from a
repository writer who can also change the verifier and expected hashes.
This is a review input, not a registry entry, support claim, native formatter,
complete proof, or dispatch authorization. A different raw identity remains
`unverified_structural_candidate` regardless of canonical, AST, family,
delimiter, literal, or node-surface similarity until separate exact output and
error evidence is authenticated; the T1.3 publication tool rejects an attempt
to promote it with the current evidence.

Generate a new failure-atomic report directory below `~/tmp/`:

```sh
env LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 \
  tools/run_with_deadline.sh 10m "$QUALIFICATION_PYTHON" \
  tools/t1_3/analyze_templates.py \
  --output ~/tmp/templarity-t1.3-analysis
```

The destination must not exist. The tool stages all three reports and the
candidate record below `~/tmp/`, enforces exact and aggregate bounds, and uses
Linux atomic no-replace directory publication. Existing or raced destinations,
partial failures, mixed tuples, duplicate or missing members, stale evidence,
and unsupported capabilities publish nothing.

Run the complete qualification once in frozen environment A with hash seed 1:

```sh
env LC_ALL=C TZ=UTC PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 \
  tools/run_with_deadline.sh 10m "$QUALIFICATION_PYTHON" \
  qualification/t1.3/verify.py --mode full
```

The retained full result covers seven contract/schema checks, 17 exact-fit
bound paths, 134 frozen artifacts, ten fixture/qualification manifest
artifacts, all 52 declared negative cases, four retained positive artifacts,
one four-artifact independent reconstruction, a ten-call single-pass proof,
two mode-selection rejections, and deterministic order/recapture checks. The
three removed cases (`mixed-profile`, `mixed-normalizer`, and
`unverified-cross-raw-promotion`) mutated values only between internal
functions after their ingress validation; equivalent real boundary properties
remain covered by profile/policy/source authentication and retained-artifact
reconstruction.

Run lightweight positive reproducibility in environment A with hash seed
987654 and in environment B with hash seeds 1 and 987654:

```sh
env LC_ALL=C TZ=UTC PYTHONHASHSEED=987654 PYTHONDONTWRITEBYTECODE=1 \
  tools/run_with_deadline.sh 10m "$QUALIFICATION_PYTHON" \
  qualification/t1.3/verify.py --mode reproducibility
```

Each reproducibility run authenticates its exact environment through the real
CLI, regenerates all four output artifacts, and compares their complete bytes
with the retained baseline. It does not execute the environment-independent
negative inventory or repeat retained-artifact reconstruction. The mandatory
closed `--mode` selection prevents an omitted or unknown mode from silently
choosing the lighter gate. Draft 2020-12 metaschema and instance validation
runs independently with the retained T0.3 qualification `jsonschema`
environment because the frozen T1 parser environments deliberately do not add
that dependency.
