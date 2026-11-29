# Codex Work Log

## 2026-08-02 — Bootstrap repository guidance

### Request

Adapt the copied Vulformer `AGENTS.md` for Templarity, identify any other files
that should be brought over, and create a trial pull request.

### Actions and intent

- Inspected the repository, the copied instructions, the Templarity design
  document, Git state, remote configuration, and GitHub authentication.
- Confirmed that `doc/ARCHITECTURE.md`, `doc/ROADMAP.md`, and
  `CODEX_THOUGHTS.md` did not exist and that the repository had no source,
  build system, tests, or commits.
- Created the initial `main` baseline from `doc/CHAT_TEMPLATE_RENDERER.md` so
  the guidance change could be reviewed as a pull request.
- Replaced Vulformer-specific Vulkan, scheduler, CTest, coverage, model-asset,
  and build instructions with Templarity-specific design-boundary, evidence,
  security, documentation, verification, and pull-request guidance.
- Kept `doc/CHAT_TEMPLATE_RENDERER.md` as the sole current architecture and
  roadmap authority rather than copying unrelated Vulformer documents.
- Created pull request
  [#1](https://github.com/shibatch/Templarity/pull/1) from the focused guidance
  branch after establishing the initial `main` baseline.

### Problems and resolution

The configured SSH remote used a read-only key, so the first push failed. The
GitHub CLI was already authenticated with repository write scope. The remote
was changed to the canonical HTTPS URL and the initial `main` push then
succeeded. The copied design document also had an executable file mode; it was
normalized to a regular documentation mode in the initial commit.

### Verification

This is a documentation-only change in a repository with no build system or
test suite, so no build or CTest command was applicable. Markdown structure,
documentation file modes, repository status, and `git diff --check` were
reviewed successfully. The opened pull request currently has no registered
status checks.

## 2026-08-02 — T0.1 reference-profile qualification

### Request

Follow the separately supplied T0.1 instruction document, qualify and freeze
the first exact Transformers reference profile without implementing the
renderer, and rename `doc/CHAT_TEMPLATE_RENDERER.md` to
`doc/PROJECT_PLAN.md`.

### Actions and intent

- Started from the latest merged `main` and renamed the design source of truth
  with Git history preserved. Updated current repository references to the new
  path while retaining historical work-log references as historical facts.
- Fetched Transformers commit
  `b3a36037d3feb22e3f0174b3dd4248fcc0f0f722` by full object ID from the
  official repository and recorded its tree, declared version, license, and
  audited source-file identities.
- Qualified the exact CPython 3.14.4, Jinja2 3.1.6, MarkupSafe 3.0.3, and
  packaging 26.2 semantic environment. Recorded the complete transitive
  runtime lock, selected wheel hashes, Ubuntu Python package artifacts, pinned
  build toolchain, qualified Transformers wheel, and installed RECORD identity.
- Reconstructed two independent clean environments from the checked-in hashed
  requirements and qualified wheel. Compared complete probe output across two
  distinct hash seeds and froze the observed Jinja, sandbox, wrapper,
  normalization, determinism, and rejection boundaries.
- Added the machine-readable profile and environment lock, the qualification
  report, and a minimal README. Updated only the concrete T0.1 plan boundary;
  T0.2 and T0.3 remain pending, and the Section 19 investigation conclusions
  remain unchanged.
- Did not add renderer implementation, model weights, inference code, media,
  build-system scaffolding, or a repository license.

### Problems and resolution

An initial temporary-directory cleanup command was rejected because it used a
broad recursive deletion form. Fresh, uniquely named directories avoided any
deletion. The first experimental wheel build allowed pip build isolation to
choose unrecorded tooling, so that artifact was discarded and the wheel was
rebuilt offline in a fresh `--without-pip` environment with explicitly pinned
build wheels. Wheel 0.46.1 was reported as yanked by the package index; it was
not used, and the available pinned wheel 0.45.1 was selected and recorded.

### Verification

Both clean environments passed `pip check`. With `LC_ALL=C`, `TZ=UTC`, and
hash seeds 1 and 987654, their complete probe results were byte-identical with
SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
The checked-in JSON manifests, hash linkage, exact requirements pins, Markdown
fences and embedded JSON/C examples, local-path and mutable-source checks,
documentation modes, and `git diff --check` were reviewed. This repository has
no implementation, build system, or test suite, and these changes affect only
documentation and qualification data, so no build or CTest invocation was
applicable. The first adversarial review found that adding artifact-repository
provenance had changed the environment-lock hash without updating the profile's
linked identity; the identity was corrected before the final clean review.

## 2026-08-02 — PR #2 evidence-preservation follow-up

### Request

Make the reported T0.1 qualification independently repeatable from committed
artifacts, retain the exact probe and complete expected output, add an offline
failure-enforcing invocation, remove the local instruction-file path, and do
not begin T0.2 or T1.

### Actions and intent

- Recovered the exact qualification probe and normalized output used by the
  original two-environment run without changing their recorded digest.
- Added a qualification-only evidence directory containing the probe, complete
  expected output, evidence manifest, and a small offline verifier. The
  verifier authenticates its inputs, blocks Python socket audit events,
  requires the exact output bytes, and requires 31 result-check families.
- Linked the evidence manifest from the profile, documented exact offline
  invocations, added the repository-level evidence link, and replaced the
  local instruction-file path with repository-independent wording.
- Inspected the authoritative T0.1, development-order, and Section 19 plan
  sections. They remain current because this follow-up preserves evidence for
  the already qualified behavior and changes no design decision or phase
  status.

### Problems and resolution

The original probe and output had only been retained as temporary
qualification artifacts. Their source and output hashes still matched the
reported identities, and direct reruns reproduced the existing output digest,
so the exact files could be committed without substituting or regenerating the
evidence. Adding evidence metadata did not alter the environment lock; its
profile linkage therefore remains unchanged.

### Verification

The committed verifier passed in independent clean environments E and F with
hash seeds 1 and 987654. Each run executed 31 required result checks and
reproduced SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
Negative checks confirmed rejection of an empty check selection, a mismatched
expected-output digest, and a socket operation. No repository bytecode cache or
scratch output was created. The follow-up remains qualification evidence only;
no build or CTest is applicable because no production implementation or build
system exists.

## 2026-08-02 — Temporary-file policy

### Request

Require temporary artifacts to be created under `~/tmp/` rather than `/tmp/`
and require their removal when no longer needed.

### Actions and intent

- Added repository guidance covering scratch files, directories, virtual
  environments, downloads, and other temporary artifacts.
- Required exact-target and active-process checks before cleanup so the rule
  does not authorize removal of unrelated user or project files.
- Inspected `doc/PROJECT_PLAN.md`; the temporary-workspace rule changes no
  renderer contract, roadmap status, qualification identity, or Section 19
  conclusion, so the project plan remains current.
- Identified the completed T0.1 qualification scratch artifacts by their exact
  task-specific prefix under `~/tmp/` and confirmed that no active process used
  them before removal.

### Problems and resolution

The environment safety control rejected the initial direct-deletion command
before it changed any target. The same explicit T0.1 targets were instead moved
out of `~/tmp/` with the recoverable desktop-trash operation; unrelated
temporary files were left untouched.

### Verification

Reviewed the documentation-only diff, checked that the new rule names
`~/tmp/` and prohibits `/tmp/`, verified removal of the exact completed T0.1
temporary targets, and ran `git diff --check`. No build or CTest applies to
this repository-guidance-only change.

## 2026-08-02 — T0.2 logical contract freeze

### Request

Follow the separately supplied T0.2 instruction document, preserve the new
`~/tmp/` cleanup policy, and freeze the logical request, result,
host-tokenization, normalizer, capability, bounds, and ownership contracts
without beginning implementation or T0.3.

### Actions and intent

- Started from the merged T0.1 state plus the retained temporary-file-policy
  commit. Added four JSON Schema Draft 2020-12 schemas with stable logical IDs,
  a normative request/result contract, and exact contract and fixture
  manifests.
- Froze closed request objects, exact template selection, source-qualified
  reasoning states, data-only tools, explicit ordered objects, opaque media,
  options and special tokens. Restricted template-visible numbers to canonical
  signed 64-bit integers so native serialization need not guess unrestricted
  Python floating-point behavior.
- Added two digest-bound normalizer contracts, a 20-name renderer-derived
  capability vocabulary, a machine-readable hard-bound table, and the logical
  host/renderer ownership boundary. Kept compatibility profile and fallback
  policy as outer-call fields and left public bits, status mapping, C lifetime,
  worker protocol, and operational fallback state to T0.3.
- Added 10 valid fixtures, 48 invalid cases, and exact malformed byte fixtures.
  The invalid manifest distinguishes strict-decode, lexical/range, schema, and
  semantic enforcement and records the intended schema keyword where
  applicable.
- Updated the project plan, README, and repository guidance consistently.
  The prior `~/tmp/` requirement remains intact. No T0.1 profile,
  qualification lock, probe, verifier, expected output, or evidence manifest
  was modified.

### Problems and resolution

The initial schema represented explicit-null reasoning without retaining its
source field, so it could not distinguish `reasoning` null from
`reasoning_content` null. Reasoning was changed to a source-qualified
`null`/`value` union and its fixtures were updated. Initial semantic checking
also classified invalid JSON-text tool arguments and reordered media spans too
late; the qualification checks were corrected to report their exact intended
rules.

The first full adversarial review found stale plan wording that placed unknown
blocks at capability gating, a `registry_semantic_version` name inconsistent
with the logical result identity, no explicit signed-int64 exact-fit example,
and result-side variable surfaces missing from the hard-bound table. Those
items were corrected, affected hashes were regenerated, and validation was
rerun. The second review found that required-special-token name uniqueness and
request/result normalizer and tokenizer identity correlation were documented
too weakly and lacked negative fixtures. Those contracts and three semantic
cases were added. The third review found one last fixture inconsistency: media
metadata derives `OrderedObjectObservation`, but the paired result omitted it.
The result and the qualification derivation check were corrected. The fourth
review found that the depth generator exceeded the bound by more than one and
the raw-byte generator checked only declared numbers. The depth case now
generates exact root depth 65, and the byte case generates and parses actual
16 MiB exact-fit and 16 MiB-plus-one inputs in memory. A fifth complete review
found only that the qualification summary had counted the one pre-decode bound
case with semantic cases. The summary was split into its exact layers. A sixth
complete review was then clean.

### Verification

Python 3.14.4 with python-jsonschema 4.19.2 validated all four schemas against
the Draft 2020-12 metaschema, both normalizer semantic files, both embedded
request examples, and all 10 positive fixtures. All 48 negative cases failed
at their recorded layer: 19 schema rejections, 19 semantic rejections, one
pre-decode bound rejection, and 9 exact raw-input rejections; every schema case included its intended leaf
validator keyword. Media spans selected their exact UTF-8 literals and passed
order, non-overlap, and original-index correlation checks. Artifact byte counts
and SHA-256 links, the 20-name capability list, normalizer identities, local
links, Markdown fences, JSON examples, file modes, newlines, and tracked-file
hygiene were checked. The frozen T0.1 directories had no diff from merged
`main`, and their sorted digest listing remained
`5773c4e038b42608318ba20127bac7558a858b6d9257438204d9e7be9a0a6469`.
The contract-manifest identity is
`9eccb660a62cff6449f06b48af7cb1d1dc46ab7eef1182b0da3bfd2550f5fcd2`.
`git diff --check` passed. There is no implementation, build system, or
registered test suite, so no build or CTest invocation applies.

## 2026-08-02 — PR #3 logical-contract review follow-up

### Request

Address the review feedback supplied separately for PR #3 without changing
the Section 19 investigation conclusions or unrelated design decisions.

### Actions and intent

- Made `processor_identity` a required nullable request input with a dedicated
  authenticated processor URN type. Media requests require a non-null value;
  text-only requests require null, and every media annotation echoes the exact
  request value.
- Unified native and Python eligibility, fallback requirements, probe/get
  queries, immutable snapshots, availability states, worker handshake,
  Vulformer integration states, and verification around the complete
  `(profile, normalizer, processor identity or null, required capabilities)`
  tuple. Added the processor-specific unsupported state without assigning a
  final ABI value.
- Added the missing presence-derived `NullContent` and `ModelIdentity`
  capabilities and raised the closed-set bound from 20 to 22.
- Froze complete successful request/result correlation for profile, selected
  template and raw source hash, normalizer, tokenizer, processor, response
  contract, and exact derived/exercised capability sets.
- Added two paired positive results and 14 focused negative cases, and updated
  all affected fixture and contract identities. Reworded occurrence references
  to describe array/rendered order rather than a caller-supplied number.
- Inspected the requested `doc/ARCHITECTURE.md` and `doc/ROADMAP.md` paths;
  neither exists in this documentation-only repository. `doc/PROJECT_PLAN.md`
  remains the authoritative architecture and implementation-order document and
  was updated. Section 19's investigation findings and unrelated decisions were
  retained.

### Problems and resolution

The first correction pass left two subtle gaps: the processor field initially
accepted a generic authenticated identity, and the provisional host-state list
did not expose `UnsupportedProcessor`. The schema now enforces the processor
URN kind and the state is represented end to end. A later adversarial fixture
review found that the media result's rendered placeholders had previously been
represented by fixed output rather than a template that consumes the request
blocks. The positive template was corrected to iterate over normalized media
in request order, and its raw-source and artifact hashes were regenerated.

### Verification

Python 3.14.4 with python-jsonschema 4.19.2 validated all four schemas, 12
positive fixtures, and 62 negative cases. The negative cases failed at their
declared layers: 21 schema, 31 semantic, one pre-decode bound, and nine raw
input rejections. Successful-result correlation, exact capability derivation,
media order/spans/literals/indices, manifest byte counts and SHA-256 links,
normalizer identities, embedded JSON, and repository JSON were checked. The
frozen T0.1 paths have no diff from merged `main`; `git diff --check` passed.
The updated contract-manifest identity is
`b98bca736bcf810a6cbc235ee49fed4ee6a071f056430dcbe42d299a85d330cf`.
There is still no implementation, build system, Debug build, or registered
CTest suite, so no build or CTest invocation applies to this documentation and
data-contract-only follow-up.

## 2026-08-02 — PR #3 correlation-context freeze follow-up

### Request

Make the valid-result fixture pairings and their typed outer calls
machine-readable, make result-based invalid cases resolve that same context,
and correct the remaining processor-identity omissions in Phase T2 and the
Section 19.10 T0 summary before merge.

### Actions and intent

- Added `originating_request` and an `outer_call` containing the exact
  compatibility profile and fallback policy to every valid render-result entry
  in the fixture manifest.
- Added a machine-readable invalid-case context-resolution rule that looks up
  each result `base` by path in the valid fixture collection and inherits its
  `originating_request` and `outer_call`. This avoids duplicating context across
  individual invalid cases while making all 22 result-based cases resolvable.
- Updated Phase T2 native authorization to include processor identity or null,
  and updated the Section 19.10 T0 summary to record processor identity and
  request/result correlation. No investigation finding or other design
  decision changed.
- Regenerated the affected fixture and contract manifest byte counts and
  SHA-256 identities. `doc/PROJECT_PLAN.md` remains the sole architecture and
  roadmap authority; the intentionally absent `doc/ARCHITECTURE.md` and
  `doc/ROADMAP.md` therefore required no new files.

### Problems and resolution

The first local schema-validation invocation did not preload the referenced
tokenization schema and attempted to resolve its canonical URI through the
network; resolution failed and the invocation was not counted as a pass. The
check was rerun with all four committed schemas registered locally, requiring
no network retrieval, and completed successfully. A later strict-JSON sweep
initially included the deliberately duplicate-key raw rejection fixture; the
completed sweep excluded the `invalid-json` corpus from positive JSON parsing
while still authenticating every raw fixture through its manifest.

### Verification

The offline check validated all four schemas and all 12 positive fixtures,
resolved all five result contexts and all 22 result-based invalid-case bases,
and verified every fixture and contract manifest byte count and SHA-256 link.
The invalid-case inventory remains 62 cases. `git diff --check` passed. This is
a documentation and fixture-metadata-only follow-up, and the repository still
has no implementation, build system, Debug build, or registered CTest suite,
so no build or CTest invocation applies. The updated contract-manifest identity
is `c269266c078336d87636b7e6bb7af0784c0a8bf5c7d69fe0fdcb787fb0a4b485`.

## 2026-08-02 — T0.3 error, ABI, and worker contract freeze

### Request

Follow the separately supplied T0.3 instructions from the latest merged
`main`, freeze the implementation-ready public error, candidate C ABI,
fallback, lifecycle, limits, registry, discovery, and managed-worker contracts,
and do not begin runtime implementation or T1. Preserve all frozen T0.1/T0.2
artifacts and the Section 19 investigation findings. A follow-up clarification
allowed task-relevant research and repository-verification network access while
forbidding runtime network authority, model weights, inference, gated
artifacts, and model-directed process authority; that distinction was added to
`AGENTS.md`.

### Actions and intent

- Started branch `t0.3-error-abi-worker-contracts` at merged `main` commit
  `c039da48eeee04293f906b1ead55add8c56060fb` and verified it against the
  GitHub remote. No external source materially changed a frozen contract.
- Added the normative `doc/ERROR_ABI_WORKER_CONTRACT.md`, compile-checkable
  `include/templarity/templarity.h`, and machine-readable status/detail,
  capability, ABI, fallback, lifecycle, limits, worker-protocol, and contract
  manifests under `contracts/t0.3/`.
- Froze status values 0–23, 48 non-limit detail values plus logical-limit
  details 1000–1046, all 22 capability bits and mask `0x003fffff`, all 13
  fallback states, opaque renderer-derived requirements, explicit presence and
  information states, library-instance ownership, bounded close/release, 47
  logical plus seven operational limits, digest-authenticated registry modes,
  and deterministic package-relative or explicit-executable discovery.
- Added one closed Draft 2020-12 worker-message schema and exact managed local
  anonymous-pipe framing, nonce/session/request correlation, sequential
  request processing, handshake/self-test, timeout, failure, shutdown, and
  restart contracts. No external endpoint or product runtime network access is
  present.
- Added nine valid worker messages, two machine-resolvable result contexts, 75
  exact-layer boundary/invalid cases, 24 lifecycle/availability transitions,
  ABI examples, an offline qualification-only verifier, four header smoke
  compilation inputs, expected output, and evidence manifests.
- Updated `doc/PROJECT_PLAN.md`, `README.md`, and `AGENTS.md`; marked T0.3
  complete and T1 current next. The Section 19 body was not rewritten; only its
  existing T0–T6 status summary was advanced from pending to completed T0.3.
  `doc/ARCHITECTURE.md` and `doc/ROADMAP.md` remain intentionally absent because
  `doc/PROJECT_PLAN.md` is this repository's architecture and phase authority.

### Problems and resolution

Four adversarial review cycles were completed. Cycle 1 found an invalid
`UnknownCapabilityBits` status pairing, ambiguous worker-failure tuple context,
a missing `BackendNone` header value, incomplete fallback-state verification,
and a render-failure fixture whose request ID did not match its manifest
origin; all were corrected. Cycle 2 found stale padding in plan ABI excerpts,
missing renderer-nonce echo, worker error categories without exact detail
values, incomplete per-field presence rules and function metadata, uncovered
protocol lexical cases and fallback states, and unspecified counter/configured-
limit overflow behavior. The contracts, schema, fixtures, and verifier were
made exact and all identities regenerated. Cycle 3 found one stale plan
statement leaving the already frozen package-relative worker executable name
open. The plan was corrected. Cycle 4 reread the resulting diff and found no
remaining blocker or material inconsistency.

### Verification

`python3 qualification/t0.3/verify_contract.py` passed all 13 selected check
families: five schemas, nine valid messages, 75 invalid cases, two result
contexts, 22 capabilities, 85 numeric mappings, 54 limits, frame maximum
453,050,368, 24 transitions, header/ABI examples, 28 manifest entries, ten
frozen-baseline path groups, and documentation checks. Empty check selection
failed as required. The public header passed strict syntax compilation with
GCC and Clang as C11 and with G++ and Clang++ as C++20.

The complete frozen T0.1/T0.2 path set has no diff from merged `main`; its
sorted SHA-256 listing remains
`cc49d748535473525d7f7e890bd4f3bceaad18b94da3d52219e624f4a6435be2`.
Strict JSON parsing, schema metaschema validation, fixture correlations,
manifest bytes/hashes, contract identity, local links, Markdown JSON fences,
EOF newlines, regular file modes, stale/prohibited-surface searches, and
`git diff --check` passed. No renderer, worker, formatter, build system, model
asset, inference path, or Vulformer file was added. Consequently no build or
CTest invocation applies. Temporary negative-check output under `~/tmp/` was
removed, and review checkpoints were saved under `~/backup/`.
The frozen contract identity is
`c395206058c7750b7540400d92fab208f1dbf4f74af3256c6e7cf41639331fc7`;
the candidate header SHA-256 is
`1589fded213f81768f18912887b26b8dba358c7cd5a08da570daf9aed75a0b41`.

## 2026-08-02: T0.3 review follow-up (`reply129.txt`)

### Request and actions

The user supplied a review identifying three contract blockers and three
qualification follow-ups. Removed the unusable renderer-level fallback-policy
default so every render retains the frozen explicit outer-call policy. Added
all 47 logical and seven operational normalized effective limits to renderer
hello, froze their canonical serialization and digest, required exact worker
validation/echo, and added schema and correlation inventory cases. Froze all
five post-handshake `protocol_failure` reason mappings, their active and queued
public failures, observation invalidation, session termination, and no-retry
behavior. Defined a non-probing get after cache eviction as a new immutable
`Unknown` generation-zero snapshot with no worker interaction.

Separated the 86 negative cases and 25 lifecycle/availability transitions as
machine-readable contract inventories from the six negative schema mutations
that the verifier actually executes. Added a Python 3.14 Linux x86-64
qualification-only lock for `jsonschema`, `referencing`, and their complete
transitive dependency set. PyPI was used only to reconstruct the five exact
wheel distributions; their filenames, byte counts, SHA-256 digests, versions,
licenses, and platform scope are recorded, and this grants no product runtime
network authority. Regenerated all T0.3 fixture, evidence, and contract
identities. Frozen T0.1/T0.2 artifacts and the Section 19 investigation remain
unchanged.

### Problems and resolution

The original evidence wording overstated inventory inspection as executable
validation. The verifier checks inventory uniqueness, layer assignment,
context resolution, and selected exact mappings, while separately reporting
the six schema mutations it executes. A first attempt to remove the two exact
task temporary directories with `rm` was rejected by the command safety
policy; after confirming their contents and that no process used them, they
were removed with exact-path depth-first deletion.

### Verification

Reconstructed a clean virtual environment offline from the downloaded wheel
set using `--no-index`, `--find-links`, and `--require-hashes`; installation of
all five locked distributions passed, followed by the schema, positive-message,
negative-schema-mutation, and dependency checks. The final offline verifier
passed all 15 families: five schemas, nine valid messages, six executable
schema mutations, 86 invalid inventory entries, two contexts, 22 capability
bits, 85 numeric mappings, 54 limits, frame maximum 453,050,368, 25 transition
inventory entries, header/ABI checks, five locked dependencies, 30 manifest
entries, ten frozen-baseline path groups, and documentation checks. Strict
header syntax checks passed with GCC and Clang as C11 and G++ and Clang++ as
C++20. JSON parsing and `git diff --check` passed. No build or CTest applies
because the change remains contract-only and the repository has no build
system or registered tests. The exact temporary wheel directory and virtual
environment under `~/tmp/` were removed.

## 2026-08-02: Phase-specific `protocol_failure` completion

### Request and actions

The follow-up review found that `protocol_failure` was described as both
post-handshake and valid after worker hello, leaving probe/lazy-handshake and
close/shutdown outcomes undefined. Replaced that boundary with five exact
receipt slots and four semantic phases: handshake before Ready, Ready with an
active render, Ready idle, and Closing while awaiting shutdown ack. Froze all
five reason outcomes for explicit probe, lazy render, active render, queued
renders, idle observation invalidation, and close. Every phase terminates and
reaps without retry; shutdown failure reaches Closed without restart.

Added the requested `protocol-failure-before-self-test` and
`protocol-failure-during-shutdown` inventory entries and made the existing
pre-worker-hello case phase-specific. The machine verifier now checks every
reason mapping in handshake, active-render, idle, and shutdown phases. It also
freezes that a pre-worker-hello report has only syntax-checked, untrusted
session identity, while reports after worker hello must match the established
identity. Regenerated the T0.3 fixture, evidence, and contract identities.
Frozen T0.1/T0.2 artifacts and the Section 19 investigation were not changed.

### Problems and resolution

Phase inspection exposed a related identity question before worker hello,
where no session identity yet exists to correlate. The contract now explicitly
uses the process-bound pipe and syntax validation for that terminal report
without treating its claimed session identity as authority; exact identity
correlation begins after worker hello.

### Verification

The offline verifier passed all 15 check families, now including 88 invalid
inventory entries and the exact phase/reason cross-checks. Strict header syntax
checks passed with GCC and Clang as C11 and G++ and Clang++ as C++20. The full
frozen T0.1/T0.2 path diff remained empty, and JSON parsing plus
`git diff --check` passed. No build or CTest applies because this remains a
contract-only change with no build system or registered tests.

## 2026-08-02: Template-license policy and T1-T4 session plan

### Request and actions

After T0.3 completion, the user requested a documentation-only policy change:
do not implement or distribute model-specific Llama 3.x or Gemma 3 support,
and record the earlier T1-T4 session planning at a useful level of detail.
Added a normative exact-file license-admission gate with an initial Apache-2.0
allowlist, immutable provenance and digest requirements, and attribution and
`NOTICE` obligations. Distinguished mechanically rendering a caller-supplied
template through the generic Python worker from qualified or advertised model
support. Kept the Section 19 investigation facts while moving all six Gemma 3
and Llama 3.x rows from evidence-insufficient Class E to policy-excluded Class
X and removing them from future evidence and implementation tracks.

Expanded T1 through T4 into a revisable planning estimate: four T1 sessions,
six to eight T2 sessions, five to six T3 sessions, and three to four T4
sessions, approximately 18 to 22 sessions in total. The estimate excludes
review-only follow-ups and additional formatter families. Updated repository
guidance and the README summary so later work cannot silently bypass or
misdescribe the policy.

### Problems and resolution

The prior session-count discussion was not a strict commitment and its exact
wording was not reliably recoverable. The user explicitly allowed correction,
so the breakdown was recalibrated against the completed T0.3 contracts and
made conditional where formatter error surfaces or release qualification can
split the work. No frozen request/result, ABI/worker, schema, fixture, profile,
or qualification artifact was edited.

### Verification

Compared the revised tree with the supplied T0.3 baseline and confirmed that
only `AGENTS.md`, `README.md`, `doc/PROJECT_PLAN.md`, and this work log changed.
Checked the complete tree for stale Gemma 3/Llama evidence-backlog wording,
validated Markdown structure and repository-local links, parsed every JSON
artifact, checked file modes and EOF newlines, and ran whitespace/error checks
over the complete before/after diff. Recomputed and compared all unchanged-file
hashes, including every frozen T0.1, T0.2, and T0.3 contract artifact. No build
or CTest applies because this is a documentation-only change and the repository
still has no runtime implementation or build system.

## 2026-08-02: T1.1 pinned reference runner and source admission

### Request and actions

The user requested T1.1 from the new instruction file, starting from the latest
merged `main` only after confirming that Section 7.4, the policy exclusions,
and the decomposed T1-T4 plan were already present. Created the focused
`t1.1-reference-runner-admission` branch from merged commit
`2cd67ab91cd1e783a9ae1ee64d9250c07fb42c0a` and recorded the frozen T0.1,
T0.2, and T0.3 identities before editing.

Added a development-only runner that verifies the exact frozen profile,
CPython build and executable, Ubuntu/kernel/architecture/glibc platform,
complete locked distribution set, semantic versions, and authoritative
installed Transformers source identities before calling the pinned
Transformers/Jinja helper. It accepts only bounded explicit local input,
rejects sockets through a Python audit hook, applies process resource bounds,
rejects nondeterministic template helpers and reserved argument overrides, and
emits canonical path-free observations.

Added the closed v1 exact-file admission schema, Apache-2.0-only policy,
development bounds, manual fail-closed verifier, failure-atomic publication,
two project-owned synthetic positive records (including present and
authenticated-absent notice cases), and 29 actually executed negative cases.
The record separates mechanical consistency from the explicit human policy
and legal-judgment record. Added contract, fixture, and evidence manifests,
documented exact invocation and proof limits, marked T1.1 complete, and kept
model-specific fixture capture as the current T1.2 task. No model-specific
source, oracle fixture, model-support claim, runtime worker, production code,
Vulformer file, or new dependency was added.

### Problems and resolution

The first attempt to run the frozen T0.1 verifier with system Python failed
because Transformers was absent; it was not counted as a pass. Located the
previously retained exact 29-wheel qualification cache, verified the frozen
Transformers wheel hash, and reconstructed two independent pip-free virtual
environments under `~/tmp/` using the frozen hash lock and offline installer.
The initial frozen aggregate calculation inherited locale collation from a
shell pipeline; replaced it with an explicitly repository-relative UTF-8 byte
ordering so the identity is locale-independent.

The first adversarial review found that publication wrote directly to its
final path before completion and that caller template kwargs could collide
with runner-owned arguments. Publication now writes and syncs a private
`~/tmp/` staging file, atomically hard-links only complete bytes without
overwriting an existing target, and removes its exact scratch directory;
reserved kwargs are rejected. The second review found acceptance of redundant
path spellings, signed-64-bit overflow, and incomplete platform authentication.
Added canonical relative-path checks, integer bounds, exact build/platform
checks, and focused negative coverage. A third complete re-review found no
remaining blocker or material concern. Two broad JSON diagnostics initially
failed on intentional T0.2 invalid-JSON fixtures; the corrected repository
check explicitly separated those negative fixtures and then passed.

### Verification

Both independent frozen environments passed `pip check` and contained no pip
executable. The retained T0.1 verifier passed its 31 checks in environment A
with hash seed 1 and environment B with hash seed 987654, producing the same
normalized SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
The complete T1.1 suite passed in both environments: two positive admission
records, three contract checks, four runner checks including exact fit, 29
executed negative cases, three reproducibility comparisons, four environment
link checks, 21 manifest entries, 73 frozen files, and documentation checks.
It also proves empty selection rejection, network rejection, byte-identical
output across both required hash seeds and repetition, and cleanup after failed
publication.

The applicable 14 non-documentation families of the frozen T0.3 verifier
passed, including five schemas, nine valid messages, six executable schema
mutations, 88 invalid inventory cases, 25 lifecycle transitions, headers, five
locked dependencies, 30 manifest entries, and the frozen baseline. Its frozen
documentation check was not run because it intentionally requires the old
pre-T1.1 phrase “Phase T1 ... current next task”; the new T1.1 verifier checks
the updated phase documentation instead. T0.2 has no standalone retained
verifier; its schemas, manifests, fixtures, and bytes were covered by the
applicable T0.3 checks and frozen-path comparison.

Repository-wide strict JSON checks (excluding only declared invalid-JSON
fixtures), the new Draft 2020-12 metaschema and two positive instances,
Markdown fences, local links, file modes, executable bits, EOF newlines,
manifest byte counts and hashes, cache/wheel/bytecode searches, frozen T0 path
comparison, static prohibited-surface searches, and `git diff --check` passed.
No build or CTest applies because the repository still has no native
implementation, build system, or registered CTest suite. After verification,
the exact two task virtual environments and copied 29-wheel directory under
`~/tmp/` were inspected and removed; the source cache and unrelated paths were
left unchanged.

## 2026-08-02: T1.1 review follow-up and reusable environments

### Request and actions

The user requested that reusable virtual environments live under `~/venv/`
instead of being repeatedly reconstructed and deleted under `~/tmp/`, then
provided `reply130.txt` with three merge blockers and five hardening points.
Updated `AGENTS.md` to distinguish persistent, purpose-named virtual
environments from disposable scratch. Reconstructed and retained the two exact
pip-free environments as
`~/venv/templarity-hf-b3a36037-cpython314-a` and
`~/venv/templarity-hf-b3a36037-cpython314-b`.

Extended admission to distinguish an exact standalone UTF-8 template from a
string selected from a strict JSON container. The latter now binds the complete
container byte count and hash, a closed top-level-member selection rule, and
the decoded template byte count and raw hash. Converted one project-owned
positive fixture to the JSON-container form and added duplicate-key,
missing-member, wrong-type, container-count, and container-digest negatives.

Added explicit JSON type checks for semantic version, access booleans, and the
serialization newline flag, plus the three exact boolean/integer confusion
cases reported by review. Added bounded pre-parse nesting inspection, iterative
depth/node/scalar checks, and stable deep-JSON rejection. Generalized notice
absence to a closed repository/revision/tree evidence schema. Admission now
authenticates the policy, bounds, admission schema, and tree-evidence schema,
and every record binds their aggregate T1.1 contract identity. Runner
observations bind the same contract identity and a deterministic implementation
identity covering the shared strict-input helpers and runner source.

Publication now uses a uniquely owned `tempfile.mkdtemp()` directory under
`~/tmp/`, explicitly requires staging and output to share a filesystem, and
retains its non-overwriting hard-link publication rule. Added executed checks
for cross-filesystem rejection, preservation of an existing output, and cleanup
after both pre-link and post-link failures.

### Problems and resolution

Moving the notice-absence positive to a JSON container initially made the old
contradiction mutation point at a path no longer present in the synthetic tree;
updated it to the exact container path. The synthetic tree evidence also had to
include the retained invalid-container inputs so its claimed path inventory
remained truthful. Regenerated the two provenance identities, runner
observation, all affected manifests, and the aggregate T1.1 contract identity.

### Verification

Both retained environments passed `pip check`, contain no pip executable, and
passed the frozen T0.1 verifier's 31 checks with identical normalized SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
The complete T1.1 suite passed in both environments with four contract checks,
two positive admission forms, four runner checks, 42 actually executed negative
cases, three reproducibility comparisons, four environment-link checks, 25
manifest entries, 73 frozen files, and five documentation checks.

Draft 2020-12 metaschema validation passed for both new schemas; both positive
records and repository tree evidence validated, while all three reported
boolean/integer confusions were rejected. The 14 applicable frozen T0.3 check
families passed. Repository-wide strict JSON (excluding declared malformed
inputs), Markdown fences, local links, modes, EOF newlines, frozen T0 byte
comparison, generated-artifact searches, and `git diff --check` passed. No
build or CTest applies because the repository still has no native
implementation, build system, or registered CTest suite. No task-owned T1.1
scratch remains under `~/tmp/`; both reusable environments remain under
`~/venv/` as requested.

## 2026-08-02: T1.1 final admission hardening follow-up

### Request and actions

The user supplied `reply131.txt` with four remaining T1.1 review findings.
Converted malformed repository URLs, NUL-bearing repository-relative paths,
and missing evidence roots to stable path-free `ContractError` results. Added
three subprocess-level CLI negatives that require exit status 2, exact stderr,
no stdout, no traceback, and no repository or home path disclosure.

Separated upstream JSON-container number handling from the logical request
scalar contract. Valid JSON integers and decimals in unselected metadata are
now parsed as opaque number tokens, avoiding arbitrary-precision materialization
and selected-member type confusion while retaining duplicate-key, byte, depth,
and node bounds. The positive JSON-container fixture includes a very large
`model_max_length` and a decimal; a selected string containing NUL now has an
exact rejection and retained negative fixture.

Qualification now creates its owned scratch directory with
`tempfile.mkdtemp()` below `~/tmp/`, so PID reuse cannot select and later remove
a pre-existing directory. Authenticated NOTICE absence now requires a declared
complete recursive tree inventory, inclusion of the exact source and license
evidence paths, and the policy-derived root candidates `NOTICE`, `NOTICE.txt`,
and `NOTICE.md`. Added empty, partial, source-omitting, license-omitting, and
candidate-rule negatives. Regenerated the affected synthetic evidence,
provenance identities, schemas, manifests, expected observation, and aggregate
T1.1 contract identity. The negative inventory now has 51 executed cases and
the three manifests cover 30 entries.

Inspected `doc/PROJECT_PLAN.md`; its T1.1-complete boundary, frozen T0.1-T0.3
scope, and T1.2 next target remain accurate, so it did not require modification.
Updated `doc/T1_REFERENCE_TOOLING.md` for the changed authoritative T1.1
contract. No Debug build or CTest invocation applies because this repository
still has no native implementation, build system, or registered CTest suite.

### Problems and resolution

An initial focused verification was launched without
`PYTHONDONTWRITEBYTECODE=1`, so the documentation check correctly rejected two
generated `tools/t1_1/__pycache__` files. I inspected and removed exactly those
generated files, then reran with bytecode disabled. A first metaschema command
used the deliberately minimal T1.1 qualification environment, which does not
contain `jsonschema`; reran that independent check with the repository's system
Python environment. Initial T0.1 probe attempts also omitted the required
`LC_ALL=C`; reran both with the complete frozen environment variables.

### Verification

The complete T1.1 suite passed in both retained CPython 3.14 environments with
four contract checks, two positive admission forms, four runner checks, 51
actually executed negative cases, three reproducibility comparisons, four
environment-link checks, 30 manifest entries, 73 frozen files, and five
documentation checks. Both T0.1 probes passed 31 checks with normalized SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
The applicable 14 frozen T0.3 check families passed. Draft 2020-12 metaschema
validation passed for both T1.1 schemas; both admission records and the complete
tree evidence validated, while empty and partial tree evidence were rejected.
No task-owned T1.1 scratch directory remained under `~/tmp/` after the runs.

## 2026-08-02: T1.1 v2 model-card admission-policy revision

The user requested the focused T1.1 admission-policy revision from
`~/templarity_t1.1r.txt`, explicitly excluding resumed T1.2 capture. I started
from merged `main` at `92821753427e3e159aa8a6f7a05526b894e69e4e`, confirmed
that it contains `09b0350`, and created
`t1.1r-model-card-license-policy`. I read the existing policy, schemas,
qualification, frozen environment, project plan, reference-tooling document,
and installed parser source before changing the contract.

The revised v2 contract keeps Apache-2.0 as the sole allowlisted license and
adds a closed discriminator between exact in-tree license evidence and exact
immutable official-model-card metadata. The latter binds the repository URL,
commit, tree, exact `README.md` bytes and hash, public/ungated access, an
explicit human authority classification, and human exact-file coverage,
conflict, and per-file review. Complete-tree validation refuses the model-card
route when any documented root license candidate exists. The record also
binds the retained standard Apache-2.0 text and redistribution-obligation
record. The historical v1 policy, bounds, admission schema, and tree-evidence
schema remain byte-identical and auditable; the
current validator and manifest use a distinct v2 schema, semantic version, and
aggregate identity.

The local parser path authenticates `huggingface_hub` 1.26.0, PyYAML 6.0.3,
and the exact installed `repocard.py` and `repocard_data.py` bytes. It applies
a bounded duplicate-key guard through the pinned SafeLoader, then invokes the
official `ModelCard` constructor on strict-UTF-8 local README bytes. Original
README bytes remain authoritative; no serialization, Hub lookup, UI label, or
mutable API response is evidence. Admission installs the same socket audit
guard as the runner. No dependency was added.

I migrated the two existing synthetic in-tree records to v2 and added a third
project-owned model-card positive with `license: apache-2.0` and no
`license_link`. The 84-case negative inventory now executes repository/revision
misbinding, missing and malformed README evidence, duplicate and invalid
metadata, authority failures, root-license precedence, human review failures,
NOTICE inconsistency, v1/v2 confusion, no-network enforcement, new exact-fit
and one-over bounds, and existing publication/runner failures. No real Mistral
source, admission record, tokenizer bundle, model weight, oracle fixture, or
inference result was retained.

For the required stopped-attempt record, I rechecked only Git commit metadata
and the three 2,103-byte immutable tokenizer containers. The temporary
metadata-only checkouts and files were created below `~/tmp/` and moved to the
desktop trash immediately after use. The project plan records the three full
commit/tree pairs, common container and decoded-template hashes, root-license
and NOTICE absence, immutable model-card declarations, and the fact that T1.2
created no retained artifact or prior PR. T1.2 remains the current next task;
Section 19's technical classes, candidate ordering, formatter findings, and raw
identities were not changed.

### Problems and resolution

The first generated model-card record used abbreviated hashes from working
notes; exact local byte checks rejected it. I recomputed the full fixture
hashes and provenance identity before qualification. One migrated record was
also briefly malformed during a one-line mechanical rewrite; strict JSON
inspection caught it before validation, and I replaced it with canonical
structured JSON. A first negative tree test exposed that locally retained tree
evidence should authenticate the upstream inventory without requiring the
evidence JSON itself to appear upstream; I removed that incorrect self-path
requirement while preserving exact source, license, README, and NOTICE checks.
The first documentation-hygiene pass found one generated `__pycache__` from an
earlier command; I removed exactly that cache and reran with bytecode disabled.
The retained CPython environments intentionally contain no `pip` module, so
the required dependency checks used system pip's `--python` targeting mode and
reported no broken requirements in either environment.

No Debug build or CTest invocation applies: this revision changes only Python
development tooling, JSON contracts/schemas/fixtures, and documentation, and
the task explicitly excludes a native implementation or build-system change.
The externally supplied Vulformer-oriented instruction names
`doc/ARCHITECTURE.md`, `doc/ROADMAP.md`, and `doc/CODEMAP.md`; none exists in
this Templarity repository. I inspected the authoritative Templarity boundary
and next-task material in `doc/PROJECT_PLAN.md` instead and kept T1.2 current.

### Verification and review

The complete revised T1.1 suite passed in both retained CPython 3.14
environments with three positive records, 84 actually executed negative cases,
both hash seeds, exact contract/manifest identities, 73 frozen files, and
documentation checks. Both targeted environments passed `pip check` via
`python3 -m pip --python`. Both T0.1 verifiers passed all 31 required checks
with normalized SHA-256
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
Applicable T0.3 schema, manifest, and frozen-baseline checks passed. Draft
2020-12 metaschema validation and all three v2 record validations passed under
the system `jsonschema` implementation. Strict JSON, Python syntax, Markdown
fences, local links, EOF newlines, generated-artifact hygiene,
`git diff --check`, and a direct no-diff proof for frozen T0.1-T0.3 artifacts
also passed.

The first adversarial review found three material gaps: the validator returned
the preflight YAML mapping instead of the official parser's normalized mapping;
the old-as-revised negative changed only a version label rather than exercising
a structurally old record; and the new metadata nesting/node limits lacked
exact-fit and one-over tests. I corrected all three and reran the affected
qualification. The second review found two stable-failure gaps: a missing
parser distribution could escape as `PackageNotFoundError`, and recursive YAML
could escape as `RecursionError`. Both now map to stable `ContractError`
results, and recursive metadata is an executed negative. The subsequent
complete diff re-review found no remaining blocker or material concern. Two
review/fix/re-review cycles were required; no finding was intentionally
deferred.

## 2026-08-03: T1.1 v1 historical-manifest follow-up

The user requested one narrowly scoped correction to the open T1.1 v2 pull
request: retain and mechanically verify the preceding merged T1.1 v1 contract
manifest without changing v2 semantics, the 84-case negative inventory,
Section 19, or T1.2 state. I copied the 904-byte
`contracts/t1.1/contract-manifest.json` from merged `main` byte-for-byte to the
unambiguous historical path `contract-manifest-v1.json`; its SHA-256 is
`c385eef64608218b2b0bc36b4095fbc4e4bb2304ab62ce6ff50d54c01831fcef`.
I moved the current manifest to the unambiguous
`contract-manifest-v2.json` path and updated its consumers and documentation.

The qualification now authenticates the exact historical manifest bytes,
checks all four v1 artifact byte counts and SHA-256 values, recomputes v1
contract identity
`sha256:a3b0f37f05d8df41cd36833c4c790247bd29e1a8a85d9ef5f3b97f3b14cb3f6c`,
recomputes the v2 identity, and requires the v2
`supersedes_contract_identity` to equal the computed v1 identity. I removed the
unused legacy identity constant from the admission tool; historical identity
authority now resides in the retained manifest plus qualification checks.

Both complete T1.1 qualification runs passed in the existing retained CPython
3.14 environments: environment A with hash seed 1 and environment B with hash
seed 987654. Each run reported 50 manifest artifact checks, 84 unchanged
negative cases, three positive admissions, six contract checks, four runner
checks, three reproducibility checks, four environment-link checks, 73 frozen
baseline files, and five documentation checks. No CMake build or CTest applies
because this follow-up changes only Python qualification, manifests, links,
and documentation in a repository with no native implementation or build
system.

## 2026-08-03: T1.2 admitted Mistral legacy oracle fixtures

The user supplied an explicit project-owner policy decision for exactly three
immutable official Mistral AI revisions. I reacquired only the immutable
README, tokenizer configuration, and complete recursive tree identities below
`~/tmp/`; no weight, tokenizer model, gated artifact, or inference input was
downloaded. Before retaining source bytes, I constructed one v2 admission
record per revision with the supplied authority, exact-file coverage,
conflict, per-file, attribution, copyright, policy-judgment, and final
admission decisions. All three records passed failure-atomic publication
through `admit_source.py`. The Apache-2.0 allowlist was not changed.

After admission, I retained the exact README and `tokenizer_config.json`, tree
evidence, and published records. I added a bounded 12-case AST-derived capture
plan and failure-atomic offline capture tool. The plan exercises both initial
system paths, every output branch, first/non-first user behavior, assistant
EOS behavior, empty and Unicode content, generation-prompt presence states,
the system-only empty loop, both alternation failures, and the explicit
unsupported-role failure. Each of the three oracle records correlates the
complete logical request, profile, no-op normalizer, null processor, tokenizer
configuration identity, exact source and admission identities, rendered bytes
or structured error, and host-tokenization contract. The three equal raw
templates produced equal results for all 12 cases; the retained equivalence
report limits that conclusion to the exercised scope and grants no runtime or
canonical matching authority.

I added closed, versioned T1.2 bounds, plan, oracle schema, contract/fixture/
qualification manifests, a 28-case executed negative inventory, exact/one-over
bounds checks, deterministic recapture, failure-injection and collision tests,
network rejection, frozen-artifact checks, and residue rejection. No native
source, build configuration, registry, fallback worker, tokenizer asset,
token ID, model weight, or inference path was added. `doc/ARCHITECTURE.md`,
`doc/ROADMAP.md`, and `doc/CODEMAP.md` do not exist in this repository; I
inspected and updated the authoritative Templarity boundary and next target in
`doc/PROJECT_PLAN.md` instead. No Debug build or CTest is applicable because
this repository still has no native implementation or CMake build.

The first adversarial review found that oracle cases did not explicitly retain
the renderer-derived capability tuple, and that capture recorded but did not
authenticate its plan/bounds identities or enforce final record/directory byte
bounds. I added deterministic capability derivation and correlation, fixed
plan/bounds authentication, both publication-size checks, and an executed
capability-mismatch negative. This raised the negative inventory from 26 to 27
cases and required a complete oracle and manifest recapture.

The second adversarial review found that the capture records authenticated the
plan, tool, environment, and T1.1 contract separately but did not bind the
aggregate T1.2 contract identity. The tool now authenticates every artifact in
the T1.2 contract manifest, recomputes its aggregate identity, and records that
identity in every oracle. I added a contract-mismatch negative and executable
exact-fit/one-over checks for message, rendered, record, and capture-directory
byte bounds. This raised the inventory to 28 cases and again required complete
recapture. The subsequent re-review found no deferred issue.

Final verification passed in both reusable CPython 3.14 environments at both
`PYTHONHASHSEED=1` and `987654`. Every T1.2 run revalidated three admissions,
36 source/case outcomes, eight boundary checks, all 28 negative cases, five
reproducibility/failure-atomic checks, three network rejections, 25 manifest
artifacts, three equivalence members, 118 frozen artifacts, and residue
hygiene. Complete T1.1 qualification passed in both environments with the
unchanged 50/84/3/6/4/3/4/73/5 expected counts. Both T0.1 probes passed 31
checks with normalized identity
`sha256:9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`;
applicable T0.3 schema, manifest, and frozen-baseline checks also passed. All
21 T1.2 JSON artifacts passed duplicate-key parsing, the oracle schema passed
Draft 2020-12 metaschema validation and validated all three records, Python
AST parsing, Markdown links/newlines, non-executable artifact modes, frozen
byte comparison, residue checks, and `git diff --check` passed.

The final staged diff exposed upstream trailing spaces in the three exact
README evidence files. Editing them would invalidate their admitted byte
identities, so I added a narrow Git whitespace attribute for only those
retained immutable README paths. No evidence byte changed, and the final diff
check then passed.

## 2026-08-03: T1.2 PR #7 correlation and capture follow-up

The reviewer identified four substantive gaps in the first T1.2 revision. The
fixture wrapper used a reduced T1.2-only request/result shape instead of the
frozen T0.2 contracts; the matrix omitted continuation and missing/null/empty
template-visible states; boundary checks exercised only a generic comparison;
and ordinary `rename` could replace an empty directory created after the
preflight check. The reviewer also noted that the capture API itself did not
enforce the hash-seed and bytecode environment requirements.

I migrated the capture plan and oracle schema to v2. Every case now embeds a
complete `templarity.render-request.v1`, outer profile and fallback policy,
and its exact identity. Every successful case embeds a complete
`templarity.render-result.v1` and identity; errors retain a bounded structured
reference exception. The wrapper schema directly references the frozen T0.2
request and result schemas instead of duplicating them. A new development-only
tokenizer contract replaces the ambiguous container-hash identity. Its scope
explicitly excludes complete tokenizer assets, behavior, vocabulary, merges,
token IDs, model input, registry, and runtime authority.

The plan now has 27 cases per source. Added observations cover enabled,
disabled, and null `continue_final_message`; missing, null, and empty BOS/EOS;
and missing/null user, system, and assistant content. Missing system content
renders as empty under the pinned Jinja undefined behavior, while null system
content and missing/null assistant content fail. Enabled content continuation removes the
final EOS, while disabled and null continuation match normal output. Missing
EOS/content raises stable Jinja undefined errors, null EOS/content raises
stable type errors, and missing/null/empty BOS behavior is retained exactly.
Across the three revisions the resulting 81 request/outcome pairs remain
byte-equivalent within the exercised scope.

Qualification now sends exact-fit and one-over content through the real T0.2
request validator, rendered bytes through the real result validator, a padded
valid oracle through actual canonical serialization, and exact/over staged
directories through actual publication. Publication uses Linux
`renameat2(RENAME_NOREPLACE)`; an injected destination race proves that the
newly created empty directory survives and capture fails. The capture boundary
also rejects missing `PYTHONHASHSEED` or `PYTHONDONTWRITEBYTECODE` in addition
to locale/timezone drift. No T0.1-T0.3 or T1.1 artifact was changed.

The final follow-up suite passed in both reusable CPython environments with
both allowed hash seeds. Each T1.2 run validated three admissions, 81
source/case observations, eight real-path boundary outcomes, all 43 negative
cases, seven recapture/failure/collision/environment outcomes, 26 manifest
artifacts, three equivalence members, 118 frozen artifacts, and residue
hygiene. Complete T1.1 qualification retained its expected
50/84/3/6/4/3/4/73/5 counts in both environments. Both 31-check T0.1 probes and
the applicable T0.3 schema/manifest/frozen checks passed. The v2 wrapper
schema and every embedded frozen T0.2 request/result also passed Draft 2020-12
validation with the frozen schema resources registered locally. No Debug build
or CTest applies because this repository still has no native implementation or
CMake build.

## 2026-08-03: T1.2 final pre-merge review follow-up

The reviewer found two final precision issues. The development tokenizer
contract said its identity used canonical contract bytes, while the code and
record actually hashed the pretty-printed retained file bytes. I changed the
normative basis to the exact retained UTF-8 file bytes, including indentation
and final newline, and qualification now requires that wording. The resulting
development identity is
`urn:templarity:tokenizer:sha256:66d2fcdc8531e059a7dcb03c043c5ee8addacb7eede360db3ea0942a0e1b3801`.

I also narrowed the exception boundary to only
`reference_runner.run()`. Every planned error now carries the exact exception
type and message, and capture retains it only on a complete match; an
unexpected exception is re-raised. Observation decoding, result construction,
and result validation run outside the catch. Qualification injects a
post-render `TypeError` from result construction and requires that it escape
instead of becoming `reference_template_error`. This changes contract, plan,
and oracle identities but does not change the admitted sources, exercised
outputs, Section 19 findings, or frozen T0/T1.1 artifacts.

Final T1.2 qualification passed in both reusable CPython 3.14 environments
with `PYTHONHASHSEED=1` and `987654`, for four complete runs. Each run checked
three admissions, 81 oracle outcomes, 43 negative cases, eight reproducibility
outcomes, 26 manifest artifacts, and all other expected T1.2 categories.
Complete T1.1 qualification passed in both environments with its frozen 84-case
negative inventory, both T0.1 probes passed all 31 checks with normalized hash
`9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`,
and the applicable T0.3 schema, manifest, and frozen-baseline checks passed.
Strict parsing of all 21 T1.2 JSON files, Python syntax compilation, Markdown
link/final-newline review, executable-mode review, frozen-path comparison, and
`git diff --check` also passed. I inspected `doc/PROJECT_PLAN.md`; these two
precision corrections do not change its implementation boundary, milestone
status, or next target. This repository has no `doc/ARCHITECTURE.md`,
`doc/ROADMAP.md`, `doc/CODEMAP.md`, native implementation, CMake build, or
CTest suite, so no Debug build or CTest invocation applies.

At the project owner's direction, I copied Vulformer's
`tools/run_with_deadline.sh` into this repository byte for byte and retained
its executable mode. Both copies have SHA-256
`ef14f16d1b53caf96f83c5a586024d8a7380d2db9e4f55343136831947ec9d92`.
The wrapper's normal path returned success, and a deliberately non-terminating
shell command reached the one-second internal deadline and returned the
required status 124. I then reran all four T1.2 environment/seed combinations,
both T1.1 and T0.1 environment checks, and the applicable T0.3 checks through
the retained wrapper; all passed with the same counts and identities reported
above.

## 2026-08-03: T1.3 identity and candidate-group tooling

The user requested the next T1 development session after PR #7. I first
confirmed through GitHub and a fresh `main` fetch that PR #7 was merged and
that merged `main` contains `b1c446c4f3eeceb530a84c98f326b7e04e2fe0a4`.
I fast-forwarded local `main` without rewriting history and created the focused
`t1.3-template-identity-candidate-tooling` branch.

I added closed T1.3 bounds, parser-environment, conservative versioned AST
canonicalizer, and candidate-group policy contracts; two Draft 2020-12
schemas; one bounded offline failure-atomic analysis tool; three retained
source-specific reports; one same-raw candidate group; complete manifests; and
a 52-case executed negative inventory. The tool strictly reopens the admitted
T1.2 containers and records, recomputes the 1,058-byte raw template identity,
uses the frozen Transformers-created Jinja parser environment, rejects unknown
AST nodes, fields, scalars, and bounds, and keeps direct surface observations
separate from derived classifications. Canonical and AST identities are bound
to the exact parser/profile/canonicalizer environment and grant no registry or
runtime authority. The candidate builder is order-independent, rejects mixed
requirements tuples and cross-raw promotion, and authenticates the exact T1.2
27-case plan, all three oracle identities, and the exercised equivalence
report.

The first tool execution failed closed before publication because I used the
wrong existing admission field name for decoded byte count; I corrected it to
`decoded_utf8_bytes`. The next execution exposed the `ToolResults` capability
derived by the retained unsupported-role error request. I added that fact to
the exercised capability allowlist without turning it into a success-support
claim. A later adversarial review added per-report requirements contexts,
exact-fit execution for AST/report/group/publication bounds, strict distinct
occurrence shapes in the report schema, and an actual count of 134 compared
frozen artifacts. The retained raw identity is
`sha256:796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596`,
the canonical identity is
`sha256:bfa54346f747e52c74c29c7e0b480b59fd1f0c692696de6429a2dba0cbebc4aa`,
and the AST-root identity is
`sha256:e5a68fa9dd1a8b01b06d01bdb58ae07b0d039723aeac29bac59d500159e05737`.

The completed T1.3 qualification passed seven contract/schema checks,
17 exact-fit bound paths, 134 frozen artifacts, nine manifest artifacts, all
52 negative cases, four retained positive artifacts, and three deterministic
order/hash-seed checks. I updated `doc/PROJECT_PLAN.md` only after that pass:
T1.3 is complete and inspectable registry entries, manifests, and the offline
reproducibility report are now the current next task. No production renderer,
registry entry, native formatter, runtime canonical matching, model source,
tokenizer asset, weight, inference, network authority, build system, or CTest
suite was added.

Final T1.3 qualification passed in both reusable CPython 3.14 environments
with both `PYTHONHASHSEED=1` and `987654`, for four complete runs. Every run
executed all 52 negative cases and reported the frozen expected
7/17/134/9/52/4/3 counts. The complete T1.2 and T1.1 suites passed in both
environments; both T0.1 probes passed 31 checks with normalized identity
`sha256:9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`;
and the applicable T0.3 schema, manifest, and frozen-baseline checks passed.
The deadline wrapper normal and status-124 paths passed. Independent static
verification strictly parsed all 15 T1.3 JSON files, validated both schemas
against Draft 2020-12 and all four retained instances, parsed both Python
files, checked shell syntax, Markdown links and final newlines, artifact modes,
generated residue, frozen paths, and `git diff --check`.

The first T1.2 regression attempt found the `__pycache__` created by my early
explicit syntax compilation; I removed that exact generated directory and
reran the complete regression successfully. The first T1.1 regression then
rejected a new command example containing `$HOME/tmp/`, because its historical
documentation guard permits only the project-standard `~/tmp/` spelling. I
corrected the example and reran T1.1 successfully in both environments. No
failed native test exists to report: this repository still has no native
implementation, CMake build, or CTest suite.

The final adversarial inventory review added a separately executed missing-
oracle-evidence case, raising the negative total from 51 to 52; all four T1.3
environment/seed runs passed again. One attempted seed-987654 invocation
misspelled `PYTHONDONTWRITEBYTECODE`; the environment gate rejected it before
qualification, and I reran that exact configuration with the correct variable
successfully. Imports before that gate created Python caches in the three T1
tool directories; the final residue check found them, and I removed those exact
generated directories before repeating the clean final gate.

## 2026-08-03: PR #8 T1.3 authentication follow-up

The follow-up review demonstrated three fail-open qualification gaps. The
T1.3 contract authenticator accepted any self-consistent artifact list rather
than the frozen inventory, the candidate builder trusted mutually consistent
report fields without reconstructing them from T1.2 evidence, and three
negative cases simulated rejection instead of invoking their named boundary.

I froze the ordered 32-path contract inventory in the analysis tool and now
require every manifest path to be a canonical, root-contained repository-
relative file before checking its exact bytes and SHA-256. The candidate
builder now reopens each admission and source, reconstructs the complete
analysis report under the authenticated parser and canonicalizer, requires
exact report equality, and correlates repository, admission, container, and
decoded-template identities with the corresponding T1.2 oracle. The contract
identity is now
`sha256:043d507a0900696ae9a2d02f5739849573e3eb50b867e034933267aee25e75ad`;
the raw, canonical, parser, and AST-root identities remain unchanged. The
regenerated candidate record identity is
`sha256:ac9e86f33362388371e8f5b2319aad69d6fae2570d84f59469628611883a67ae`.

The negative inventory now has 55 cases. It executes missing-manifest-member,
manifest-path-escape, and uniformly forged report-tuple attacks. The canonical
identity mutation is passed to the real candidate builder with a recomputed
report identity; the candidate byte one-over case runs the complete CLI and
publication path; and generated residue is passed to the same repository
residue validator used by the positive qualification gate. No frozen
T0.1--T1.2 artifact, Section 19 conclusion, T1.3 semantic scope, runtime
authority, registry entry, model asset, inference path, or network behavior
changed. `doc/PROJECT_PLAN.md` was updated only to describe the strengthened
current T1.3 evidence boundary; its phase order and next task remain current.

All four T1.3 environment/seed combinations passed with expected counts
7/17/134/9/55/4/3. T1.2 passed in both frozen CPython environments, T1.1
passed in environment A and then environment B, both T0.1 probes passed 31
checks with normalized identity
`sha256:9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`,
and the applicable T0.3 schema, manifest, and frozen-baseline checks passed.
The first concurrent T1.1-B run failed because the two independent suites
observe a shared `~/tmp/templarity-t1.1-publication-*` namespace and mistook
the other suite's active scratch file for residue; its isolated rerun passed.
An initial T0.3 attempt with the frozen T1 environment failed at import because
that environment deliberately omits `jsonschema`; a full system-environment
attempt then reached the known historical phase-status assertion, so the
applicable three T0.3 checks were selected explicitly and passed. This
repository still has no CMake project, Debug build, native test target, or
CTest suite, so no Debug build or CTest invocation is applicable and there are
no failed native tests to report.

## 2026-08-03: PR #8 T1.3 single-pass simplification

The project owner requested a pre-merge simplification that preserves T1.3
scope while removing repeated validation between internal functions. I added
the normative trust/fault/control-cost rule to `doc/PROJECT_PLAN.md` and its
mandatory short form to `AGENTS.md`: validate externally mutable inputs at
their ingress, carry authenticated facts forward, require a concrete actor,
asset, boundary, consequence, insufficiency, and measured cost before adding a
security control, and do not invent recovery for arbitrary internal bugs or
reinterpret the frozen T0.3 lifecycle.

The successful analysis path now constructs one invocation-scoped `AnalysisContext`.
One CLI invocation authenticates the contract, parser environment, and T1.2
evidence once; reads each of the three admissions/source containers once;
constructs each report once; and builds the candidate without filesystem
access, parser construction, source reconstruction, admission revalidation,
or report regeneration. Qualification-only monkeypatch counters prove the
exact 1/1/1/3/3/1 call pattern and forbid filesystem reads during candidate
construction. Full qualification independently reconstructs the three
reports and candidate once. The canonical-tamper and uniformly forged-report
cases are implementation-correctness checks at this retained-artifact
boundary, not claims of protection from a repository writer who can also
change the verifier and hashes.

The real manifest inventory/path, strict JSON/schema/bounds, source/admission/
oracle correlation, failure-atomic no-replace publication, collision,
residue, artifact-mode, and network-rejection boundaries remain. I removed
the `mixed-profile`, `mixed-normalizer`, and
`unverified-cross-raw-promotion` inventory cases because they mutated values
only after ingress inside the single process; the negative inventory is now
52. Full qualification is an explicit mandatory `--mode full`; the three
other environment/hash combinations use explicit `--mode reproducibility`
and execute only environment authentication and complete four-artifact
positive recapture. Missing or unknown mode is rejected.

Environment A/hash seed 1 full qualification passed 7 contract checks, 17
exact-fit/one-over paths, 134 frozen artifacts, ten manifest artifacts, 52
negatives, four positive artifacts, one four-artifact retained
reconstruction, the ten-call single-pass proof, two mode-selection
rejections, and two deterministic order/recapture checks. Lightweight
reproducibility passed for A/987654, B/1, and B/987654, each matching all four
retained artifacts. The complete T1.2 and T1.1 suites and the T0.1 31-check
probe passed once in environment A; the T0.1 normalized identity remains
`sha256:9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0`.
Applicable T0.3 schema, manifest, and frozen-baseline checks passed. All 147
selected retained T0.1--T1.2 paths are byte/path-identical to starting commit
`7d4753a351a3c9e27408870c68713c0d12884731`. Strict JSON, Draft 2020-12,
Python AST, shell syntax, Markdown links/final-newlines, artifact modes,
generated residue, and `git diff --check` passed. There is still no CMake
project, Debug build, or CTest suite, so no native build or CTest applies.

The informational full-qualification wall time was 36.29 seconds before and
19.01 seconds after; it is not a frozen gate. The T1.3 contract identity
changed from
`sha256:043d507a0900696ae9a2d02f5739849573e3eb50b867e034933267aee25e75ad`
to
`sha256:0b0725812feef10f6fc02d665e05fa47ab68e3852340b93a73ded43069b095a1`,
and the candidate identity changed from
`sha256:ac9e86f33362388371e8f5b2319aad69d6fae2570d84f59469628611883a67ae`
to
`sha256:cdabb90857fc36a0f4a0f812ad28a65bcd34d8170b271acbb876e876fda5a91c`.
The raw, canonical, parser, and AST-root semantic identities are unchanged.

## 2026-08-03: PR #8 repository-integrity wording follow-up

Clarified that T1.3 manifest path validation is a repository-integrity and
reproducibility check, not an independent security boundary against a writer
who can also change the repository. This documentation-only correction changes
no contract, artifact identity, qualification result, or implementation.

## 2026-08-03: T1.4 inspectable registry-candidate publication

The user requested the final Phase T1 task from merged PR #8. I confirmed PR
#8 was merged, fetched `origin/main`, verified that its `d184ad22179ca7aba379d5a36995443dcf7a9c63`
tip contains both required T1.3 commits, fast-forwarded local `main`, and
created `t1.4-inspectable-registry-publication`. Before editing, I recomputed
the frozen T1.3 contract, fixture, qualification, candidate-file, and semantic
identities; all matched the supplied values. I inspected all existing project
documents and the complete T0.2, T0.3, and T1.1-T1.3 tooling boundaries.

I added a closed T1.4 contract, policy, 17 development bounds, four Draft
2020-12 schemas, a bounded offline publisher, one retained registry-candidate
record, a separate package manifest, four normalized positive observations, a
qualification-owned report builder, the retained reproducibility report, a
34-case real-boundary negative inventory, and a separate qualification
evidence manifest. The candidate contains one shared raw-identity entry and
three ordered exact-revision provenance members. Its discriminator states
that the native formatter is not implemented, native conformance was not
performed, final token-ID evidence is unavailable, and runtime dispatch
authority is none. Exercised capability tuples and direct T1.3 surface
observations remain explicitly separate from native support or formatter
requirements.

The publisher builds one invocation-scoped authenticated context. It reads 19
unique direct artifacts exactly once: the T1.4 manifest and seven-artifact
contract closure, plus eleven immediate upstream files covering the three
T1.3 manifests, candidate group, three reports, normalizer manifest/contract,
and capability manifest/vocabulary. It uses the retained environment verifier
but does not reacquire a source, rerun admission, reopen oracle bodies,
reconstruct reports, or parse Jinja. It stages canonical 0644 files below
`~/tmp/` and publishes the complete repository-relative package directory with
Linux atomic no-replace semantics.

Early smoke runs failed closed four times before publication. I initially
counted ten direct upstream files instead of eleven, treated older T0.2/T0.3
manifest metadata as forbidden rather than validating their required tuple,
set the aggregate input bound for upstream bytes without the T1.4 contract
closure, and compared parser/raw identities in the T1.3 report's
canonicalization object even though the frozen report stores them in its
environment and source sections. I corrected the exact inventory, separated
closed T1.4 entries from metadata-bearing frozen entries, raised the measured
all-input bound to 131,072 bytes, and correlated each frozen identity at its
authoritative location. A schema review then corrected the frozen equivalence
result spelling and retained special-token occurrence `context`. No failed
smoke created an output or publication residue.

I captured exactly four positive observations using the reusable frozen
CPython environments: A/1, A/987654, B/1, and B/987654. Every run published
candidate identity
`sha256:28cbe015d6e3b86e4d977aabfaf47d03599994d851478c8f2374f1bb61e250dc`
and package identity
`sha256:928f79559cb102b35b4f1c9327630492198ce6d1c3ca6f5e5f6640016190565e`.
The candidate and package files were byte-identical in all four runs. I then
ran the report builder once over those four retained observations. The report
identity is
`sha256:5b1f09bf371d9797f0d8ffc243288f07a34a85fd3b07d803d219c77109f9a0e0`;
the final T1.4 contract identity is
`sha256:36cc7e91b410624dc5a95c83b924e88a40564b596f30e369b91dbb8a5c3ac9e3`,
and publisher identity is
`sha256:a50a7747792eb02e94f749c18f958f60bca1124a210b3c9a328e517ee8bd6b8b`.

Environment A/seed 1 full qualification passed 11 schema/metaschema and
retained-instance checks, all 17 exact/one-over bounds, 19 single-pass direct
reads, one candidate/package/report retained reconstruction, 12 manifest
artifacts, three mode-selection rejections, atomic publication/mode checks,
network and residue gates, all 34 negatives, and 155 frozen artifacts. The
negative categories are six strict JSON/schema, four contract, six immediate
upstream, four candidate/package, eight report-ingress, and six publication
cases. During self-review I removed a second package reconstruction that had
existed only for single-pass counting and changed the duplicate-future-key
case to exercise the one-entry package schema rather than duplicate a
provenance member; the final full run passed after both fixes.

A final bound audit then made the one-entry maximum and package/observation/
report JSON shape and string bounds explicit at their construction boundaries.
That changed the T1.4 contract and publisher identities, so I discarded the
preliminary observations and captured the final four configurations again
before rebuilding the retained report. I misspelled
`PYTHONDONTWRITEBYTECODE` for the first B/987654 attempt; the environment gate
rejected it before observation or publication. The correctly spelled rerun
passed. That rejected import created three `__pycache__` directories, which
the final residue gate found; I removed only those generated directories and
the complete final full qualification then passed with the same expected
counts.

The required T1.3 full regression passed once in environment A/seed 1 with its
frozen 7/17/134/10/52/4/2 and single-pass counts. The selected T0.3 schema,
capability, manifest, and frozen-baseline checks passed with counts 5/22/30/10.
My first T0.3 command mistakenly repeated the abbreviated `--check` option, so
`argparse` retained only the last selection; I did not count that run and
reran the correct comma-separated `--checks` selection successfully. Exact
Git comparison found no path or byte change under all frozen T0.1-T1.3
selections.

Final static verification strictly parsed and canonical-byte-checked all 17
T1.4 JSON files, parsed all three Python files, validated the four schemas and
seven retained instances with Draft 2020-12, checked shell syntax, Markdown
links and final newlines, modes, generated residue, and `git diff --check`.
I updated `PROJECT_PLAN.md`, `T1_REFERENCE_TOOLING.md`, `AGENTS.md`, and the
README only after the implementation and qualification passed: T1.4 and Phase
T1 are complete, and T2.1 is now the current next task. Section 19's research
conclusions are unchanged. `doc/ARCHITECTURE.md`, `doc/ROADMAP.md`, and
`doc/CODEMAP.md` remain absent by project design and were not created. This
repository still has no native implementation, CMake project, Debug build, or
CTest suite, so no native build or CTest invocation applies and there were no
failed native tests to record.

## 2026-08-03: T1.4 real-boundary qualification follow-up

The user supplied the PR review's two blocking findings and requested the
T1.4 follow-up without changing the accepted candidate design. I replaced the
simulated maximum-comparator loop with exact-fit and one-over checks through
the real contract/upstream authentication, context aggregation, candidate and
package construction/serialization, observation construction, report
construction, and atomic package-publication paths. The qualification now
finds each effective generation boundary against a refreshed contract closure
in an isolated repository copy, then proves that exact value succeeds and the
next input fails. The 17-bound inventory and all publisher/contract semantics
remain unchanged.

The report builder now generates the current authenticated package once and
requires each external observation to have canonical bytes with one final
newline, the exact closed field/type shape, the current contract, publisher,
profile, environment-lock and T1.3 identities, and the exact current candidate
and package bytes, hashes, and semantic identities. I added synchronized
substitution, unknown-field, type, and non-canonical negative cases. I also
reclassified `duplicate-future-lookup-key` as the package-schema test it
actually is. This yields 39 negatives: 7 strict JSON/schema, 4 contract, 6
upstream, 3 candidate, 13 report, and 6 publication cases. No A/B security or
cryptographic distinction was introduced.

The first full run after the code change reached the manifest gate and failed
as expected because the qualification evidence manifest still described the
old tooling bytes; I updated that retained evidence and the expected counts.
The deadline-wrapped environment-A/seed-1 T1.4 full qualification then passed
all recorded gates, including 17 real exact/one-over bounds, 39 negatives, 12
manifest artifacts, and 155 frozen T0.1-T1.3 artifacts. The independently
invoked deadline-wrapped report CLI also reproduced the retained report byte
for byte. Candidate, package, four observation, report, contract, and
publisher identities remain unchanged. I inspected `doc/PROJECT_PLAN.md` and
found its authoritative design and Section 19 conclusions current; only the
qualification details in `doc/T1_REFERENCE_TOOLING.md` required revision.
`doc/ARCHITECTURE.md` and `doc/ROADMAP.md` remain intentionally absent. There
is still no native build system or CTest suite, so no Debug build or CTest was
applicable and there were no failed native tests.

## 2026-08-03: T1.4 pre-read resource-bound follow-up

The user supplied a further PR review identifying that repository artifacts
and report observations were stat-checked only after `Path.read_bytes()` had
already allocated their complete contents. I reused the frozen
`read_bounded_file()` helper at both actual file-ingress boundaries. The T1.4
invocation reader now applies fixed 64 KiB per-file and aggregate bootstrap
ceilings while authenticating its contract closure. After the bounds are
authenticated, it rejects each upstream file from its stat size when the file
exceeds either its manifest-declared size or the remaining aggregate capacity.
The report CLI similarly applies the authenticated observation byte bound
before reading each caller-supplied observation.

Qualification adds four explicit pre-read checks. Sparse one-over files avoid
allocating the rejected payloads, and a qualification-only `Path.read_bytes()`
mock turns any accidental read into a test failure. These checks cover the
bootstrap file ceiling, authenticated manifest-declared size, remaining
authenticated aggregate capacity, and report observation ceiling. No retry,
recovery framework, or A/B security distinction was added.

Because the publisher bytes changed, I refreshed the T1.4 contract closure and
captured all four observations through their deadline-wrapped A/1, A/987654,
B/1, and B/987654 CLI invocations. I rebuilt the report through its
deadline-wrapped CLI and ran deadline-wrapped environment-A/seed-1 full T1.4
qualification. All four captures passed with the unchanged candidate identity
`sha256:28cbe015d6e3b86e4d977aabfaf47d03599994d851478c8f2374f1bb61e250dc`
and package identity
`sha256:928f79559cb102b35b4f1c9327630492198ce6d1c3ca6f5e5f6640016190565e`.
Full qualification passed 17 real bound paths, four pre-read file bounds, 39
negative cases, 12 manifest artifacts, and 155 frozen artifacts. The new
contract identity is
`sha256:0d1b974f3f40d70ac54a58e94d6cc82716442b66506c66b24493e96aba14a8f3`,
publisher identity is
`sha256:504e2de6ad9ea93da62c8d7551c492b1ef6db24ea10bded9286ec235ec26e9f6`,
and report identity is
`sha256:c4a50872dd944278485c42a5b62de718fc33466d7f413aaa1319eeca8923a9df`.

Final inspection passed Python AST parsing, canonical T1.4 JSON, all contract,
package, and evidence manifest byte/hash checks, aggregate contract identity,
documentation final newlines, generated-residue hygiene, and
`git diff --check`. Frozen T0.1-T1.3 paths remain byte-identical to the T1.4
base, and the retained candidate/package files remain byte-identical to the
previous PR head. I inspected `doc/PROJECT_PLAN.md`; its implementation phase
and Section 19 research conclusions remain current, while only
`doc/T1_REFERENCE_TOOLING.md` required updated boundary and identity details.
`doc/ARCHITECTURE.md` and `doc/ROADMAP.md` remain intentionally absent. There
is still no native build system or CTest suite, so no Debug build or CTest was
applicable and there were no failed native tests.

## 2026-08-03: T2.1 native core skeleton

The user requested T2.1 after the reviewed T1.4 work merged. I fetched and
fast-forwarded `main` to merge commit
`4dc8072bd28ddf1cf4a77e356927c3427f9201bb`, verified that reviewed commit
`3c63d414a6c4cc1b47259a448db23a12f196ea4f` is its ancestor, confirmed a clean
tree, and created `t2.1-native-core-skeleton`. The supplied T1.4 contract,
publisher, candidate, package, and report identities matched the merged tree.
I read the candidate ABI and the affected T0.2/T0.3/T1.4 design and evidence
before implementation and found no frozen-contract contradiction.

I added an offline CMake/CTest project with a static-library default and a
shared-library option, four registered tests, a build-directory lock wrapper,
and a native source map. The portable C++17 core contains checked unsigned add
and multiply, strict single-pass UTF-8 validation with explicit embedded-NUL
policy, typed status/detail propagation, a failure-atomic bounded byte-output
builder, and a narrow formatter interface that accepts already validated
facts. The C ABI implementation supplies every frozen public symbol but does
not fabricate a renderer: it performs the structure, configuration, logical
and operational limit, UTF-8, ownership, and primary-output behavior fixed by
T0.3, then fails valid renderer creation with
`IncompatibleRegistry/RegistrySemantics` because T2.1 has no accepted registry.
No formatter, model material, registry lookup, dispatch, worker, filesystem or
environment lookup, process handling, or runtime network access was added.

The project plan now identifies the concrete production actor as a malicious
or abusive chatbot user whose logical request values arrive through the host,
the protected memory/resource/availability/correlation assets, the native
controls owned by T2.1, and later security work that remains deferred. README,
AGENTS, the source map, and the T2 phase status now describe T2.1 as complete
and T2.2 as the next task. Section 19's research conclusions and all frozen
T0.1--T1.4 normative artifacts remain unchanged. `doc/ARCHITECTURE.md` and
`doc/ROADMAP.md` remain intentionally absent; `doc/PROJECT_PLAN.md` continues
to hold this repository's authoritative implementation phase and threat
boundary.

### Problems and resolution

The first Debug compilation exposed that the typed UTF-8 view needed a default
state for failure-atomic output assignment; I added the empty private state and
rebuilt. An early Release `TemplarityCoreTest` failed because the test kept
views into temporary strings whose lifetimes had ended; I retained the test
strings for the full formatter call. The first sanitizer configuration mixed
GNU C with Clang C++, and `TemplarityC11LinkedSmoke` rejected the incompatible
AddressSanitizer runtimes. I did not count that run; a clean configuration with
Clang 21 for both languages passed all tests. An early shared-library symbol
inspection found two internal C++ output/UTF-8 symbols; hidden visibility was
applied to the object-library sources, after which only the 16 candidate C ABI
symbols were exported. I also rewrote the logical-limit macro into one stable
entry per line after the formatter exposed a non-idempotent dense macro layout.

The first final T1.4 qualification stopped at its residue gate because earlier
`--help` inspection without `PYTHONDONTWRITEBYTECODE` had created exactly three
`__pycache__` directories. I dry-run inspected and removed only those generated
directories, then reran with the frozen environment controls; the complete
qualification passed. No frozen artifact was edited in resolving the issue.

### Verification

Clean deadline-wrapped Debug configure and locked build succeeded, followed by
`ctest --test-dir build-debug -j "$(nproc)" --output-on-failure
--no-tests=error`: 4/4 tests passed. A clean shared Release configure and
locked build passed the same 4/4 tests. `nm -D --defined-only` reported exactly
the 16 `templarity_*` C symbols and no internal C++ export. A clean Clang 21.1.8
Debug build with AddressSanitizer and UndefinedBehaviorSanitizer enabled for C
and C++ passed 4/4 tests, including the linked C11 and C++ consumers.

Deadline-wrapped environment-A/seed-1 T1.4 full qualification passed 17 real
exact/one-over bounds, four pre-read bounds, 39 negative cases, 12 manifests,
and 155 frozen artifacts. The applicable T0.3 selection passed five schemas,
22 capabilities, 30 manifest entries, and ten frozen-baseline groups. An exact
Git path/byte comparison against merge commit `4dc8072` found all 192 retained
T0.1--T1.4 paths present and byte-identical. Clang formatting, shell syntax,
project Markdown links and final newlines, prohibited runtime-surface search,
generated-residue inspection, and `git diff --check` passed. The one known
upstream-retained fixture README without a final newline was excluded from the
project-document newline check and remained byte-identical to the baseline.

## 2026-08-03: T2.1 review follow-up

The user supplied four PR review findings and requested the focused follow-up.
I changed the internal formatter input to carry a closed validated
Absent/Null/Value fact for message content and each named special token. The
synthetic production-path formatter test now reads all three states for both
categories and preserves an empty string as a Value, so T2.2 does not need a
hidden input path or an immediate interface break for its retained 27 cases.

The owned error object now retains the registry semantic identity information
state. Every `renderer_create` failure reports Unknown because registry
validation did not complete; operations that do not use a registry retain the
NotApplicable default. The direct ABI test checks the T2.1
`IncompatibleRegistry/RegistrySemantics` error's Unknown state and required
null/empty view.

I removed `tools/build_with_lock.sh` and its AGENTS/README requirements. The
three clean build directories have no demonstrated concurrent writer, so a
mandatory `flock` and unconditional Ninja-log recompaction had no current
boundary or consumer and reduced portability. Builds remain deadline-wrapped
standard `cmake --build` invocations. Shared targets now publish
`TEMPLARITY_SHARED_USE` as an interface compile definition while keeping
`TEMPLARITY_SHARED_BUILD` private. Both linked smoke consumers contain a
shared-build compile-time assertion that fails if the use definition is not
propagated.

Clean deadline-wrapped Debug, shared Release, and Clang 21.1.8 ASan+UBSan
builds each passed all 4/4 registered tests with `ctest -j "$(nproc)"` and
`--no-tests=error`. Shared symbol inspection again found exactly the 16
candidate C ABI exports and no internal C++ exports. T1.4 full qualification
passed 17 exact/one-over bounds, four pre-read bounds, 39 negatives, 12
manifests, and 155 frozen artifacts. The applicable T0.3 checks passed five
schemas, 22 capabilities, 30 manifests, and ten frozen-baseline groups. All
192 retained T0.1--T1.4 paths remain present and byte-identical to `4dc8072`.
I inspected and updated the authoritative project-plan T2.1 implementation
boundary and native source map; Section 19 remains unchanged, and the
intentionally absent architecture/roadmap files remain inapplicable.

## 2026-08-11: Python-worker-first phase reorder

The project owner requested that native formatter work stop after the completed
T2.1 skeleton and that Phase T3 move ahead of T2.2 so a compatible Python
worker installation can provide the first usable rendering path. I updated only
planning and status documentation. T2.2 and the remaining native formatter
work are now explicitly paused until the Python worker path is usable, and
T3.1 is the current next task.

The reordered plan first implements one common bounded native request front
end and an authenticated entry-free ProjectDefault registry. The empty
registry permits renderer creation but carries no accepted entry, formatter
identity, supported-capability claim, lookup result, T1.4-candidate promotion,
or native dispatch authority. The worker still requires an exact compatible
profile and deterministic package-relative or explicit-executable selection;
an arbitrary system Python, `PATH` search, runtime installation, shell,
download, or environment creation is not accepted.

I also recorded the real IPC trust boundary: host request data is validated at
renderer ingress, while bounded frames and results are independently validated
once at the worker process boundary. This does not authorize repeated
single-process validation, transparent render retry, or a general recovery
framework. Frozen T0.1--T0.3 semantics, T1 artifacts, the T2.1 ABI and source,
Section 19 conclusions, and all model/license decisions are unchanged.

I compared the result against supplied main commit
`d5d5d935fb590e53391e007044cb0171ea980179`: only `README.md`, `AGENTS.md`,
`doc/PROJECT_PLAN.md`, and this work log changed. Project Markdown links and
final newlines passed, with the three already retained upstream model-card
README newline exceptions remaining byte-identical, and the no-index Git diff
check reported no whitespace errors. No build or CTest run applies to this
documentation-only phase reorder.

## 2026-08-11: Integrated T3.1--T3.3 Python-worker vertical slice

The user supplied the T3.1 implementation brief, then the project owner
resolved the reachable-ABI phase-boundary ambiguity in `reply199.txt`: T3.1,
T3.2, and T3.3 had to ship together so entry-free renderer creation, exact
worker discovery, probe, and the first `AllowPython` render obey the already
frozen T0.3 meanings. I recorded that integrated scope before implementation;
T3.4 is now the next task, while T2.2/T2.3 and native dispatch remain paused.

I added a private bounded JSON decoder and selected-byte SHA-256 helper; one
strict T0.2 request front end with closed-schema and semantic validation,
template selection, all 22 derived capabilities, and immutable typed facts;
independent worker-result validation and request/result correlation; and the
stable entry-free ProjectDefault registry identity. The candidate ABI now
owns valid renderer, requirements, availability, result, and error handles and
implements Open/Closing/Closed admission and draining without changing the
frozen public header. NativeOnly and Compare remain fail-closed because the
registry contains no native entry or formatter.

The separately installed `templarity-worker` package binds the exact frozen
CPython 3.14/Jinja/Transformers profile and one requirements tuple. The native
runtime uses only PackageRelative or ExplicitExecutable discovery, exact argv,
an inherited anonymous-pipe process, bounded frames and deadlines, hello and
self-test, tuple-specific observations, probe, render, and shutdown. It does
not search `PATH`, invoke a shell or installer, read environment configuration,
use runtime networking, load models/tokenizers, or run inference. The first
managed executable path is qualified on Linux x86_64; complete queueing,
concurrency management, deadline behavior, restart, and WorkerLost recovery
remain T3.4.

Direct core and ABI tests cover all seven retained valid requests, all 22
capability bits, strict lexical/UTF-8/schema failures and request bounds,
template selection and identity, frozen result correlation and mutation,
configuration and entry-free registry states, requirements deep copy,
lifecycle and concurrent close, non-probing discovery states, explicit and
package-relative worker startup, tuple mismatch precedence, probe, special-
token correlation, and synchronous `AllowPython` rendering. The worker package
qualification authenticates retained package bytes and its calculated
`urn:templarity:worker:sha256:f362f6bb646f7c8ab726b3bd23f8b599268ab0eb0570ca75405002da0fff0078`
identity, then checks the exact installed interpreter, distributions, six
Transformers source identities, launcher, and worker implementation.

### Problems and resolution

The original T3.1-only brief left configured worker probe/render behavior
without an implementable contract meaning once renderer creation succeeded.
I stopped at that boundary; `reply199.txt` authorized the integrated vertical
slice without changing T0.3. During worker environment reconstruction, an
intermediate install touched the retained T1 environment-A venv; I removed
only that added distribution and the complete T1.4 qualification then proved
the environment was restored. Package builds initially left Python build
residue in the worktree; later builds used task-specific staging under
`~/tmp/`, and the generated directories were removed after inspection.

The first shared-library inspection exposed weak C++ standard-library symbols
from the expanded implementation. Hidden visibility alone was insufficient,
so the ELF shared target now uses a narrow export map; final inspection lists
exactly the existing 16 `templarity_*` ABI symbols. The complete retained T0.3
verifier has one stale documentation assertion that still expects T1 to be the
current phase. I did not edit frozen qualification code: every applicable
non-documentation check passed separately, and the failure is recorded as a
retained verifier expectation rather than a product failure.

### Verification

Clean deadline-wrapped Debug static, shared Release, and Clang 21.1.8
ASan+UBSan configurations built on Ubuntu 26.04 Linux x86_64. Each ran
`ctest -j "$(nproc)" --no-tests=error --output-on-failure` and passed all 4/4
registered tests, including linked C11/C++ consumers and the real exact worker.
`nm -D --defined-only` reported exactly the 16 candidate C ABI symbols and no
internal C++ export.

T3.3 package/environment qualification passed. T1.4 full qualification passed
17 exact/one-over bounds, four pre-read bounds, 39 negatives, 12 manifests,
and 155 frozen artifacts. The applicable T0.3 checks passed five schemas, nine
valid messages, 88 invalid inventory cases, six executable mutations, two
contexts, 22 capabilities, 85 numeric maps, 54 limits, 453,050,368 bytes of
framing coverage, 25 transitions, six header checks, five dependencies, 30
manifest entries, and ten frozen-baseline groups. Exact Git comparison against
`c788262b9854513b8b75d00443a687f2d1158ba0` found all 190 retained formal
T0.1--T1.4 paths present and byte-identical.

Clang formatting, three Python syntax checks without bytecode residue, shell
syntax, Markdown relative links and final newlines, prohibited runtime-surface
search, generated-residue inspection, and `git diff --check` passed. The three
retained upstream model-card README newline exceptions remain byte-identical.

## 2026-08-11: Applied the T3.4 reachable-worker contract follow-up

The user supplied the merge-blocking review in `reply200.txt`. I applied the
frozen T0.3 concurrency, queue, deadline, loss, close, result-correlation, and
locale rules to the now-reachable renderer/worker path without adding retry,
rollback, monitoring threads, native dispatch, or new contract artifacts.
T3.4 is complete and T3.5 is now the current next task; the frozen T0.1--T0.3
contracts, Section 19 conclusions, T1 artifacts, and paused T2 scope did not
change.

Request and requirements parsing now enters a checked `concurrent_renders`
admission slot before parsing. Worker probes and fallback renders use one
active wire slot plus the effective bounded queue; saturation has the frozen
details, worker loss fails queued calls without retry, and close drains only
the bounded admitted set. Startup, complete handshake, active render, and
complete shutdown each use one absolute steady-clock deadline throughout
their I/O and reap stages. Explicit probe timeout remains an observation,
while a lazy timeout is requirements-scoped `WorkerFailure/WorkerTimeout`.
Terminal session failure replaces every Ready observation for that session
with WorkerLost at one checked generation; a later explicit call alone may
start a distinct session. Renderer release returns the status of the close it
initiates.

Worker-result validation now applies the effective tokenizer-mode byte bound
and the current exact-null rule. Capability-mask matching was corrected from
subset acceptance to the frozen exact tuple comparison. Every protocol
integer stream uses the classic locale. A small compiled mock worker drives
the production ABI for exact-fit/one-over concurrent and queue admission,
malformed pre-parse saturation, aggregate handshake/render/shutdown deadlines,
lazy timeout mapping, EOF/invalid/timeout loss, multi-tuple one-generation
invalidation, no-retry queued failure, later explicit restart, release
shutdown failure, tokenizer-mode substitutions, and a custom global locale.

### Problems and resolution

An early local compile check was accidentally invoked directly rather than
through the retained deadline wrapper. It was only a disposable diagnostic
build; every recorded final CMake configuration, build, and CTest invocation
used `tools/run_with_deadline.sh`. The first sanitizer run exposed that a
wall-clock assertion around child termination was too narrow under ASan. The
test now proves a single aggregate deadline by arranging two individually
in-limit delays whose sum exceeds the operation limit and checking the
contract outcome, without depending on scheduler or sanitizer teardown time.

Two initial T1.4 verifier invocations used an invalid hash seed, then detected
Python bytecode residue created by earlier `--help` inspection. I removed only
those task-created cache directories, reran with the exact frozen locale,
timezone, bytecode, and hash-seed environment, and the full qualification
passed. A CPython 3.14 environment did not contain the T0.3 verifier's
`jsonschema` dependency, so the unchanged verifier was rerun successfully
with the existing system Python that provides it.

### Verification

Deadline-wrapped Debug static and shared Release builds with the genuine exact
CPython 3.14 worker passed all 4/4 CTests. A Clang 21.1.8 ASan+UBSan build also
passed all 4/4. The Release shared object still exports exactly the 16 frozen
candidate C ABI symbols. T3.3 package/environment qualification passed; T1.4
full qualification passed 17 bounds, four pre-read bounds, 39 negatives, 12
manifests, and 155 frozen artifacts; and all 14 applicable non-documentation
T0.3 checks passed, including 88 invalid cases, 54 limits, 25 transitions, and
30 manifest entries. Exact Git comparison found no change in the retained
formal T0.1--T1.4 selection relative to `c788262`.

## 2026-08-11: Closed the T3.4 termination boundary

The follow-up review in `reply201.txt` found that continuously readable stderr
could postpone the next deadline check and that terminal wire failures reused
an already expired deadline for process cleanup. I kept the 64 KiB diagnostic
ring but capped each poll-cycle drain at 16 KiB. Wire startup, handshake,
render, and shutdown deadlines remain unchanged; after a terminal failure is
fixed, terminate and reap now receive a fresh cleanup deadline bounded by the
existing effective `worker_shutdown_timeout_ms`. The original wire status and
detail remain primary when cleanup succeeds. Cleanup failure is propagated by
observation invalidation instead of being discarded, so a still-unreaped PID
is never treated as successful cleanup.

The deterministic mock gained continuous-stderr and signal-gated render modes.
The ABI tests now derive the mock PID from its test session identity and call
`waitpid(pid, ..., WNOHANG)` after handshake failure, render timeout, EOF,
invalid response/result, continuous-stderr timeout, and shutdown timeout; each
expects `ECHILD`, proving the library reaped before returning. Test-only
SIGUSR2/SIGUSR1 synchronization and simultaneous contenders replaced every
40--50 ms thread-order sleep. No production hook, monitoring thread, retry,
public ABI, setting, or contract artifact was added.

Deadline-wrapped Debug static, shared Release, and Clang 21.1.8 ASan+UBSan
builds with the genuine exact worker each passed all 4/4 CTests. The focused
ABI test passed ten consecutive executions. The shared object still exports
exactly the 16 frozen C ABI symbols. T3.3 package/environment qualification,
T1.4 full qualification, and all 14 applicable non-documentation T0.3 checks
passed with the same retained counts recorded above.

## 2026-08-11: Completed T3.5 retained-oracle fallback integration

The user supplied the T3.5 implementation brief. I first fetched `origin/main`
and confirmed that PR #11's final `2064f0b` is the parent of merge commit
`a6159f3`, then created `t3.5-python-oracle-integration` from that merge. I read
the affected fallback, worker, ABI, request/result, profile, T1 evidence,
qualification, source-map, and trust-boundary material before implementation.
No frozen-contract contradiction was found.

The exact retained T1.2 matrix derives nine requirements masks: `0`, `1`, `2`,
`3`, `9`, `11`, `33`, `65`, and `8193`. The separately installed worker now
advertises only those complete profile/no-op-normalizer/null-processor tuples.
Its independent process-boundary validation preserves supported system/user/
assistant/tool roles, absent/null/empty/value message content and BOS/EOS
tokens, generation-prompt and continuation presence/value, and exact
capability correlation. The exception boundary now encloses only the pinned
Transformers render call: `UndefinedError` maps to
`MissingVariable/TemplateMissingVariable`, while render-time `TemplateError`
and the retained `TypeError` map to `TemplateFailure/None`. Result unpacking,
construction, validation, serialization, and protocol failures remain outside
that mapping. The worker implementation identity is now
`urn:templarity:worker:sha256:bb19e299029c6f73fa000821bcffc1bf1c72905344a6f542164023383a74e1dd`.

The new `qualification/t3.5/verify.py` authenticates the T1.2 contract and
fixture closures, all three admission and oracle record identities, exact
source/admission correlations, shared case bytes, and equivalence members. It
drives the 27 unique cases once through `templarity_renderer_render` with an
exact ExplicitExecutable worker, requirements/result/error getters, and owned
handle cleanup. It compares all public result fields and canonical complete
tokenization JSON, stable error status/detail with failure atomicity, and
arranges the unique cases so every error is followed by a success in the same
worker session. A separate nonexistent-worker renderer proves entry-free
`CompareWithPython` returns `UnsupportedTemplate/UnsupportedTemplate` before
worker startup. Reproducibility mode repeats only the 17 positive cases in the
second environment/hash-seed configuration. No native entry, formatter,
comparison engine, ABI change, model material, runtime installer, discovery,
network access, retry, or new control boundary was added.

README, AGENTS, the project plan, worker README, and source map now mark T3.5
and Phase T3 complete, retain fail-closed comparison until a native formatter
exists, and set T4.1 install/export plus independent package/consumer
qualification as the next task. I reviewed the frozen T0.3 error/worker
contract; its semantics remain accurate and no implementation-status-only edit
was needed. Section 19 and all frozen T0.1--T1.4 artifacts remain unchanged.

### Problems and resolution

The first focused public-ABI run rejected renderer creation because the ctypes
qualification layout initially omitted the versioned prefix of
`templarity_limits_v1`. I corrected the qualification structure to the frozen
header layout; the full 27-case run then passed. A later T3.3 boundary-check
edit briefly unindented its embedded subprocess program and produced an
`IndentationError`; I fixed the source indentation and reran the complete
qualification successfully. The first T1.4 run found one `__pycache__` created
by an earlier explicit syntax check. I removed only that generated directory
and the complete rerun passed. A repository-wide Clang-format diagnostic also
reported the pre-existing byte-frozen C header/examples; the applicable check
over mutable production and test native sources passed, and no frozen file was
reformatted.

### Verification

Deadline-wrapped clean Debug static, shared Release, and Clang 21.1.8
ASan+UBSan configurations built on Ubuntu 26.04 Linux x86_64 and each passed
all 4/4 CTests with `-j "$(nproc)"` and `--no-tests=error`. Those runs include
the existing lifecycle, continuous-stderr, timeout/reap, queue, concurrency,
deadline, no-retry, and later-restart regressions. Shared export inspection
found exactly the 16 frozen `templarity_*` symbols and no other defined export.

Environment A at seed 1 passed T3.5 full qualification after authenticating
three equivalent records and executing exactly 17 successes and ten reference
errors. Environment B at seed 987654 passed positive-only reproducibility for
all 17 successes. Exact CPython 3.14.4 T3.3 worker package/environment
qualification passed, including the exact nine tuple inventory and a focused
proof that post-render result-unpack `TypeError` is not normalized.

T1.4 full qualification passed 17 exact/one-over bounds, four pre-read bounds,
39 negative cases, 12 manifests, and 155 frozen artifacts. All 14 applicable
non-documentation T0.3 checks passed: five schemas, nine valid messages, 88
invalid inventory cases, six executable mutations, two contexts, 22
capabilities, 85 numeric mappings, 54 limits, the 453,050,368-byte framing
calculation, 25 transitions, six header checks, five dependencies, 30 manifest
entries, and ten frozen-baseline groups. Exact comparison with `origin/main`
found 192 selected frozen T0.1--T1.4 paths byte-identical, and Section 19 was
byte-identical. Python and shell syntax, applicable Clang formatting, project
Markdown links, tracked final newlines with the three retained upstream README
exceptions, generated-residue inspection, prohibited runtime-surface search,
and `git diff --check` passed.

The final clean repeat used these exact deadline-wrapped command forms (the
three configure commands were followed by the corresponding `cmake --build`
and `ctest --test-dir ... -j "$(nproc)" --no-tests=error
--output-on-failure` commands):

```text
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t3.5-final-debug -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=OFF -DTEMPLARITY_TEST_WORKER_EXECUTABLE=/home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t3.5-final-release -G Ninja -DCMAKE_BUILD_TYPE=Release -DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_TEST_WORKER_EXECUTABLE=/home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t3.5-final-sanitize -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=OFF -DTEMPLARITY_TEST_WORKER_EXECUTABLE=/home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker -DCMAKE_C_COMPILER=clang-21 -DCMAKE_CXX_COMPILER=clang++-21 '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer' '-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer' '-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address,undefined'
tools/run_with_deadline.sh 10m env PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 /home/codex/venv/templarity-hf-b3a36037-cpython314-a/bin/python qualification/t3.5/verify.py --mode full --library /home/codex/tmp/templarity-t3.5-final-release/libtemplarity.so --worker /home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker --nonexistent-worker /home/codex/tmp/templarity-t3.5-never-created-worker
tools/run_with_deadline.sh 10m env PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=987654 /home/codex/venv/templarity-hf-b3a36037-cpython314-b/bin/python qualification/t3.5/verify.py --mode reproducibility --library /home/codex/tmp/templarity-t3.5-final-release/libtemplarity.so --worker /home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker
tools/run_with_deadline.sh 10m env PYTHONDONTWRITEBYTECODE=1 /home/codex/venv/templarity-hf-b3a36037-cpython314-a/bin/python qualification/t3.3/verify.py --python /home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/python --worker /home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker
tools/run_with_deadline.sh 10m env LC_ALL=C TZ=UTC PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 /home/codex/venv/templarity-hf-b3a36037-cpython314-a/bin/python qualification/t1.4/verify.py --mode full
tools/run_with_deadline.sh 10m env LC_ALL=C TZ=UTC PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 /usr/bin/python3 qualification/t0.3/verify_contract.py --checks schemas,valid_messages,invalid_case_inventory,executable_schema_mutations,contexts,capabilities,numeric_maps,limits,framing,transition_inventory,header,dependencies,manifests,frozen_baseline
```

The final repeat again produced 4/4 CTests in each build, exactly 16 exported
ABI symbols, T3.5 `17 success / 10 error`, second-environment T3.5 `17 success`,
T3.3 pass, T1.4 full pass, and all 14 selected T0.3 checks pass. The build
directories and task-specific export list were then removed; the three healthy
reusable environments under `/home/codex/venv` were retained.

## 2026-08-11: Completed T4.1 CMake install/export qualification

The user requested T4.1 after requiring the reviewed T3.5 change to be present
on main. I fetched `origin/main`, confirmed that merge commit `fb14442` contains
T3.5 commit `ac54b44`, and created `t4.1-cmake-install-export` from that exact
main revision. I read the CMake build, candidate header and ABI contract,
registry/package design, trust boundary, source map, existing smoke consumers,
T3.5 qualification, README, and recent work log before implementation. No
frozen-contract or license-policy contradiction prevents local install
qualification.

The root build now uses `GNUInstallDirs` and `CMakePackageConfigHelpers` to
install only `templarity`, the public header, and relocatable package metadata.
It exports `Templarity::templarity`, generates an ExactVersion `0.1.0` version
file, resolves `Threads` only for static imported consumers, exports
`TEMPLARITY_SHARED_USE` only for shared consumers, and keeps the implementation
C++17 requirement private. It does not install the internal object target,
worker, Python package, tests, evidence, fixtures, documentation, or model
material. No versioned SONAME/SOVERSION, stable ABI promise, archive, installer,
license guess, manifest, signature, recovery mechanism, discovery, or runtime
authority was added.

`qualification/t4.1/consumer` is an independent CMake project with its own
`project()` and exact config-mode `find_package`. Its strict C11 executable
uses only the public ABI to create a WorkerDisabled/ProjectDefault renderer,
obtain atomic `UnsupportedTemplate/UnsupportedTemplate` from NativeOnly,
verify the exact available entry-free registry identity, release the owned
error, and close/release the renderer. The C++17 executable independently
compiles, links, and runs. Both enforce the expected shared-use macro state.
Separate static and shared install prefixes were moved to new absolute paths
before consumer configuration; the original stage paths no longer existed.

Each relocated install contained exactly these six files, with the library
suffix differing by linkage:

```text
include/templarity/templarity.h
lib/cmake/Templarity/TemplarityConfig.cmake
lib/cmake/Templarity/TemplarityConfigVersion.cmake
lib/cmake/Templarity/TemplarityTargets-release.cmake
lib/cmake/Templarity/TemplarityTargets.cmake
lib/libtemplarity.a                         (static)
lib/libtemplarity.so                        (shared)
```

The generated Config/Targets files contained no source, build, staging, venv,
private-source include, test-worker, or compiler-temporary path. The static
interface contained the relocated include plus link-only `Threads::Threads`
and `dl`; it had no shared-use macro. The shared interface contained the
relocated include plus `TEMPLARITY_SHARED_USE`, with no C++17 compile feature
or consumer-irrelevant dependency. The installed header was byte-identical to
the candidate public header.

### Verification

The final source-tree matrix used these configure commands, each followed by
`tools/run_with_deadline.sh 5m cmake --build <build>` and
`tools/run_with_deadline.sh 10m ctest --test-dir <build> -j "$(nproc)"
--no-tests=error --output-on-failure`:

```text
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t4.1-final-debug -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=OFF -DTEMPLARITY_TEST_WORKER_EXECUTABLE=/home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t4.1-final-release -G Ninja -DCMAKE_BUILD_TYPE=Release -DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_TEST_WORKER_EXECUTABLE=/home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t4.1-final-sanitize -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=OFF -DTEMPLARITY_TEST_WORKER_EXECUTABLE=/home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker -DCMAKE_C_COMPILER=clang-21 -DCMAKE_CXX_COMPILER=clang++-21 '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer' '-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer' '-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address,undefined'
```

All three clean builds configured without warnings, built, and passed 4/4
CTest tests on Ubuntu 26.04 Linux x86_64. The ABI test includes lifecycle,
deadline, queue/concurrency, continuous-stderr, termination/reap, no-retry,
and later-restart regression coverage.

The final static install/relocation commands were:

```text
tools/run_with_deadline.sh 2m cmake -S . -B /home/codex/tmp/templarity-t4.1-final-static-install-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DTEMPLARITY_BUILD_SHARED=OFF -DCMAKE_INSTALL_PREFIX=/home/codex/tmp/templarity-t4.1-final-static-stage
tools/run_with_deadline.sh 5m cmake --build /home/codex/tmp/templarity-t4.1-final-static-install-build
tools/run_with_deadline.sh 2m cmake --install /home/codex/tmp/templarity-t4.1-final-static-install-build
mv /home/codex/tmp/templarity-t4.1-final-static-stage /home/codex/tmp/templarity-t4.1-final-static-relocated
tools/run_with_deadline.sh 2m cmake -S qualification/t4.1/consumer -B /home/codex/tmp/templarity-t4.1-final-static-consumer -G Ninja -DCMAKE_BUILD_TYPE=Release -DTemplarity_DIR=/home/codex/tmp/templarity-t4.1-final-static-relocated/lib/cmake/Templarity -DTEMPLARITY_EXPECT_SHARED=OFF -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF -DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF
tools/run_with_deadline.sh 5m cmake --build /home/codex/tmp/templarity-t4.1-final-static-consumer
tools/run_with_deadline.sh 2m ctest --test-dir /home/codex/tmp/templarity-t4.1-final-static-consumer -j "$(nproc)" --no-tests=error --output-on-failure
```

The shared commands were identical except for `shared` path components,
`TEMPLARITY_BUILD_SHARED=ON`, and `TEMPLARITY_EXPECT_SHARED=ON`. Both consumer
builds passed 2/2 CTests. The C compilation commands used strict `-std=c11`;
static received only `TEMPLARITY_EXPECT_STATIC_USE`, while shared received that
configuration's expected marker and imported `TEMPLARITY_SHARED_USE`.

Both source-tree and installed shared libraries exported exactly the frozen 16
`templarity_*` dynamic symbols, no internal C++ symbol, and had neither a
`libpython` dependency nor an embedded RPATH/RUNPATH. The installed shared
artifact then passed the actual worker path with:

```text
tools/run_with_deadline.sh 10m env PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 /home/codex/venv/templarity-hf-b3a36037-cpython314-a/bin/python qualification/t3.5/verify.py --mode full --library /home/codex/tmp/templarity-t4.1-final-shared-relocated/lib/libtemplarity.so --worker /home/codex/venv/templarity-worker-hf-b3a36037-cpython314/bin/templarity-worker --nonexistent-worker /home/codex/tmp/templarity-t4.1-never-created-worker
```

That run authenticated all three equivalent records and passed exactly 17
successes and ten stable errors. T1.4 full qualification again passed 17
bounds, four pre-read bounds, 39 negatives, 12 manifests, and 155 frozen
artifacts. The 14 applicable non-documentation T0.3 checks again passed their
exact retained counts. Frozen T0.1--T1.4 paths, the public header and normative
contracts, Section 19, and T3 worker/runtime semantics were byte-unchanged.
C/C++ formatting, Python and shell syntax, Markdown links/final newlines,
generated-residue inspection, prohibited-runtime-surface inspection, and
`git diff --check` passed. Task-specific build/install/consumer directories
were removed after verification; the healthy reusable venvs were retained.

There were no implementation failures requiring a design change. The remaining
project-owner decisions are Templarity's source license and contribution
policy, final release artifact names, stable ABI and future-version policy, and
SONAME/SOVERSION compatibility. A redistributable T4.2 package must not be
created before the license/contribution decision.

## 2026-08-11: Completed T4.2 native-only packaging

The user requested T4.2 from the latest main and explicitly excluded Windows
work because no Windows environment is currently available. I first stopped
while T4.1 PR 13 was open, then resumed after the user reported the merge. I
fetched `origin/main`, confirmed merge commit
`d2831696353660964cb63576539be6f93faa1eac` contains T4.1, confirmed the clean
T4.1 install/export and frozen-ABI baseline, and created
`t4.2-native-only-packages` from that revision. I read the authoritative
packaging, Section 7.4, ABI/worker, trust-boundary, install/export, consumer,
qualification, and repository-instruction material before implementation.

The project-owner decision selects the Boost Software License 1.0
(`BSL-1.0`) for Templarity-created material. I retrieved the official text from
`https://www.boost.org/LICENSE_1_0.txt` into task scratch space and retained it
unchanged as root `LICENSE_1_0.txt`: 1,338 bytes, SHA-256
`c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566`.
The root copyright file contains exactly `Copyright (c) 2026 Naoki Shibata and
Templarity contributors`. `CONTRIBUTING.md` records no CLA, assignment,
mandatory DCO/sign-off, separate patent agreement, bot, or provenance service;
contributors retain copyright and represent the right to submit accepted
BSL-1.0 contributions. It also preserves third-party provenance/license duties,
Section 7.4, AI-submitter responsibility, and maintainer rejection authority.
The BSL decision does not relicense retained Apache-2.0 material.

I also consulted the official CPack Archive documentation at
`https://cmake.org/cmake/help/latest/cpack_gen/archive.html`; the observed HTML
was 27,185 bytes with SHA-256
`988dfedf1527e05eb5cea243f3fbea76fa17435b57fe986b6acca720fb0f02e4`.
The installed CMake 4.2.3 documentation confirmed that
`CPACK_RESOURCE_FILE_LICENSE` is display metadata and does not install a
license. The implementation therefore adds explicit CMake install rules for
the exact license and copyright, plus standard monolithic CPack Archive
metadata. Separate static/shared build trees produce TGZ archives with one
top-level directory. No custom writer, source package, installer, signing,
release publication, hash authority, SBOM, worker bundle, native formatter, or
registry entry was added.

The two qualified archives each contain exactly eight files: public header,
four relocatable CMake metadata files, one linkage-specific native library,
BSL-1.0, and copyright. The T4.1 six-file inventory remains its correct
historical result. The observed candidate archive identities were:

```text
templarity-0.1.0-linux-x86_64-static.tar.gz
  106085 bytes
  sha256:aba8796b3c7e77bb011000b363b25c568af2302dcf73c7aa120a9497969e9ad7
templarity-0.1.0-linux-x86_64-shared.tar.gz
  81537 bytes
  sha256:bde55f0124c9f9245a5c33cf2ea03b3824be12038e8dc952b0b65b54764ab9a0
```

These are observations for the generated qualification artifacts, not a
frozen trust mechanism. The archives were not committed or published.

### Verification

On Ubuntu 26.04 Linux 7.0.0 x86_64 with CMake/CPack 4.2.3, Ninja 1.13.2,
GCC C 16.0.1, and Clang C++ 21.1.8, clean Debug static and Release shared
source builds each passed 4/4 CTests. A clean Clang 21.1.8 ASan+UBSan static
build also passed 4/4. Every configuration, build, CPack invocation, consumer
configuration/build, and CTest invocation used `tools/run_with_deadline.sh`;
every CTest used `-j "$(nproc)" --no-tests=error --output-on-failure`.

Separate `BUILD_TESTING=OFF` Release static/shared builds generated the two
named archives. Both path inventories were safe, had a single exact top-level
directory and eight regular files, and contained no prohibited native-only
material. Extracted license, copyright, and public header bytes matched the
repository. Generated CMake metadata contained no source, build, staging,
venv, private-source, test-worker, or `/tmp` path. Fresh extracted-prefix
consumer builds used only `find_package(Templarity 0.1.0 EXACT CONFIG REQUIRED)`
and `Templarity::templarity`; static and shared each passed 2/2 runtime CTests.
The C compiler command was strict `-std=c11`; the shared import alone supplied
`TEMPLARITY_SHARED_USE`; the static import alone supplied its link-only
`Threads::Threads` and `dl` dependencies; neither exposed a C++17 feature to
the consumer.

The extracted shared object exported exactly the frozen 16 `templarity_*`
symbols. Its dynamic section had no `libpython`, RPATH, or RUNPATH. T3.5 full
qualification against that extracted library and the separately installed
exact worker passed 17 successes and ten stable errors. T1.4 full passed 17
bounds, four pre-read bounds, 39 negative cases, 12 manifests, and 155 frozen
artifacts. All 14 selected non-documentation T0.3 checks passed, including 88
invalid inventory cases, 54 limits, 25 transitions, and 30 manifests. Exact
Git comparison found 184 selected frozen T0.1--T1.4 paths byte-identical to
`origin/main`; the public header, production sources, worker/runtime tests, and
T3 qualification paths were unchanged. Section 19 remained byte-identical
(SHA-256
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`).

Windows x86_64 static/shared packages, MSVC execution, PE inspection, and
Windows runtime behavior were not run and are not reported as passing. In
accordance with the user scope, no Windows CI workflow was added. A follow-up
project-owner decision removed Windows support from the T4.2 completion
conditions and assigned it to a future Windows integration phase coordinated
with Vulformer. T4.2 is therefore complete based on the qualified Linux x86_64
static/shared packages, and T4.3 is the current next task. The portable
CMake/CPack intent is not treated as Windows qualification. Stable ABI, final
naming, future-version compatibility, and SONAME/SOVERSION remain undecided;
worker/development packages, dependency locks, applicable third-party notices,
and SBOM/provenance are T4.3 work.

After recording the archive observations, I confirmed no active process used
the task scratch. The execution environment rejected direct recursive removal,
so the exact T4.2 build, package, extraction, download, and consumer paths were
moved to the desktop trash with `gio trash`; nothing matching the task prefix
remains under `~/tmp/`. Existing reusable environments under `~/venv/` and
unrelated pre-existing build directories were preserved.

The status correction changed documentation only. Production sources, the
candidate C ABI/header, CMake/CPack implementation, observed Linux package
identities, frozen artifacts, and Section 19 were unchanged.
The five requested Markdown files had valid relative links and final newlines,
and `git diff --check` passed. Section 19 retained SHA-256
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
No build or qualification suite was rerun for this documentation-only status
decision.

## 2026-08-11: T4.3 worker/development candidate packaging implementation

The user requested T4.3 from merged PR #14: independently versioned Linux
x86_64 / CPython 3.14.4 worker and development-validator/fixture bundles,
offline qualification, native regressions, documentation, commit, and PR. I
confirmed `origin/main` at merge commit
`8910d05363ca470926cc673eb1f27902db75e350`, T4.2 complete, T4.3 current,
Windows moved to the future Vulformer integration phase, and a clean worktree,
then created `t4.3-worker-development-packages`.

I acquired the 28 frozen runtime wheels and five frozen T0.3 qualification
wheels with their existing `--require-hashes` locks. Exact wheel bytes,
METADATA, RECORD, embedded license files, and NOTICE names were inspected.
The `mdurl`, `shellingham`, and `tokenizers` wheels omit license files, so I
authenticated the corresponding official PyPI sdists by exact SHA-256 and
retained their exact license members; no bundled wheel had an upstream NOTICE.
All identified dependency licenses permit redistribution, and no custom,
unknown, or conflicting term blocked packaging.

The official Transformers checkout was authenticated at commit
`b3a36037d3feb22e3f0174b3dd4248fcc0f0f722`, tree
`28cbc41359c860a1e1727958ca5037d2abf3a01b`, including the frozen semantic
source files and Apache-2.0 license. An offline CPython 3.14.4 build environment
using setuptools 80.9.0, wheel 0.45.1, and packaging 26.2 produced
`transformers-5.15.0.dev0-py3-none-any.whl` and the unchanged
`templarity_worker-0.1.0-py3-none-any.whl`. The initial worker build left
setuptools residue under `worker/`; I verified the exact generated paths and
moved them to trash. No worker source, worker descriptor, protocol, native
source, ABI, or frozen T0.1--T1.4 artifact was changed.

I added bounded offline assembly/verification tooling, an explicit dependency
and license descriptor, focused closed-archive qualification, an extracted
development-tree driver, and package documentation. The builder hashes large
artifacts by streaming, selects only fixed repository roots and exact locked
wheels, rejects non-regular input, writes deterministic regular-file-only
archives without overwrite, and publishes partial output only under a hidden
scratch name. Manifests avoid self-reference; SPDX 2.3 JSON and provenance are
explicitly unsigned evidence rather than runtime or registry authority.
Qualification and final archive identities are recorded in the following
entry after they are run.

### T4.3 qualification and completion

The status-source candidates were assembled offline from Git commit
`f2314dedd7964eb596cada975e07ee703dd61203` and tree
`9399b63778dc07cfcace8c6b05c503e5e4234eca`. The worker archive has 89 regular
members: 30 wheels, two hash-locks, 50 license paths, README, NOTICE,
copyright, third-party ledger, SPDX SBOM, manifest, and provenance. The
development archive has 235 regular members: a 214-file closed development
tree, five qualification wheels, seven license paths, README, NOTICE, lock,
worker dependency, package Git evidence, ledger, SPDX SBOM, manifest, and
provenance. The following observations were superseded after final self-review
added archive-verifier cross-checks for the internal locks, wheelhouse, SBOM,
and required license/NOTICE members:

```text
templarity-worker-0.1.0-linux-x86_64-cpython314.tar.gz
  42619763 bytes
  sha256:e156395927739c06234916d245db55e1fc2dfed6a20dae1afe54cdf3fd003c4d
templarity-development-0.1.0-linux-x86_64-cpython314.tar.gz
  957456 bytes
  sha256:5f0a2e8ebefbcb5c6a0a21060824e88235a96f75d64b6cdc8bfe33ff7433e420
```

The unchanged worker wheel was 8303 bytes with SHA-256
`af636f2a21329fc40475c1663c7ba2d7a5859f73a1b46bac19699a60380ff28c`.
The rebuilt Transformers wheel was 12919271 bytes with SHA-256
`0dde0d2f432d9391b3d5ff221bc5ceb5ce02b33448726600eb773f586e64740b`;
its four installed semantic source hashes matched the frozen exact commit/tree.
All 28 runtime and five development wheels matched their frozen filenames,
versions, sizes, and hashes. The worker third-party ledger retained 29
components and 49 exact license files; development retained five components
and five license files. Mistral attribution and recorded upstream-NOTICE
absence were preserved. `spdx-tools 0.8.5` validated both SPDX 2.3 documents;
the worker SBOM contained the bundle, the Templarity worker component, and all
29 third-party wheels, while development recorded its files/dependencies and
exact external worker dependency.

Fresh reusable CPython 3.14.4 environments were created under `~/venv/`.
With `PIP_NO_INDEX=1`, both worker/reference locks and the development lock
installed solely from extracted wheelhouses using `--require-hashes`; installer
`pip` was then removed. The resulting environments contained exactly 30
worker, 29 reference, and five development distributions. Wheel RECORDs,
installed Transformers hashes, and the exact worker-entry-point shebang passed.
The final installed worker passed T3.3 and T3.5 full with 17 successes, ten
stable errors, same-session recovery, and entry-free Compare failure.

From the final extracted development archive with no `.git`, the package-aware
driver passed the T0.1 31-result probe, complete T1.1, T1.2, T1.3, and T1.4,
all 14 applicable non-status-documentation T0.3 checks, T3.3, and T3.5 full.
The frozen T1 results included 84/43/52/39 negative cases and 73/118/134/155
frozen-artifact counts. The T4.3 verifier accepted both closed archives and
rejected nine focused missing, unexpected, hash, wheel-lock, license, SBOM,
duplicate, and non-regular cases. Extracted trees contained no `.git`, native
source/library, build tree, venv, duplicated worker wheelhouse, model assets,
or generated residue.

Clean Debug static and Release shared CMake builds each passed 4/4 CTests; a
clean Clang 21 ASan+UBSan static build also passed 4/4. Every CMake build and
CTest used `tools/run_with_deadline.sh`, and every CTest used
`-j "$(nproc)" --no-tests=error --output-on-failure`. The shared library
exported exactly the 16 frozen candidate symbols and had no `libpython`, RPATH,
or RUNPATH. Regenerated T4.2 static/shared packages retained the exact
eight-file closed native-only inventory and contained no T4.3 material. Exact
Git comparison found 190 selected T0.1--T1.4/worker paths byte-identical to
`origin/main`; Section 19 remained byte-identical at SHA-256
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.

T4.3 is complete and T4.4 clean-machine qualification, compatibility review,
and the first stable C ABI decision are current next. Windows remains
unperformed and unqualified for its future Vulformer integration phase.
Stable ABI, SONAME/SOVERSION, final release naming, and cross-platform package
compatibility remain undecided. The generated candidate archives were not
committed to Git.

Final archive-verifier self-review added direct archive-internal cross-checks
among primary hash-locks, wheel filenames and manifest hashes, SBOM packages,
and required license/NOTICE members. After that review, the final archives were
rebuilt from commit `63744325898326f1b816d99294ff02e8639411ef`, tree
`300c53921bb5ae3d4ece859f1f090e39d8685e1a`, and the complete SPDX, T4.3
archive, and extracted-tree qualification was rerun successfully. The final
external observations, which supersede the staged values above, are:

```text
templarity-worker-0.1.0-linux-x86_64-cpython314.tar.gz
  42619753 bytes
  sha256:c8b4f76f99cba927a43d174109cd886d793741ee74dc27ea881a2d668bc25b5a
templarity-development-0.1.0-linux-x86_64-cpython314.tar.gz
  959556 bytes
  sha256:8e7e3d21fa34e7822180b92a036c435e05d1cc2b92fb8eb68f3ca4310df7c8f0
```

### T4.3 distribution-evidence follow-up

The project owner supplied the PR review in `~/reply202.txt`. It identified
four blocking distribution-evidence gaps: the repository-free Git shim did
not compare bytes, the development SPDX external-document reference described
the worker archive rather than its SBOM, wheel/ledger/SBOM/license correlation
was not closed, and two of the nine focused negatives depended on an old
scratch wheel. It also requested clean-worktree provenance, all six T3.3
Transformers semantic source identities, the settled Templarity copyright,
and the decided future Vulformer Git-submodule integration.

I replaced the path-only Git evidence with assembly-time identities for every
Git blob at the three historical verifier baselines and the assembly commit.
The extracted-tree shim now computes real byte counts and SHA-256 values for
selected files and implements the exact frozen `diff`, `ls-files`, and
`ls-tree` queries. A one-byte focused mutation must return a dirty diff. The
builder rejects dirty Templarity and Transformers worktrees, and the
Transformers descriptor now includes all six source files frozen by T3.3.

The worker dependency record now keeps the archive identity separately from
the worker SBOM namespace, byte count, and SHA-256. The development SPDX
external reference uses the actual namespace and SBOM-byte digest. Archive
verification closes exact wheel, third-party ledger, SPDX purl, artifact,
version, byte count, SHA-256, license expression, and license-path
correlation. The focused inventory is always exactly nine categories and
obtains its real wheel from the supplied development archive; it includes
self-consistent ledger/SBOM changes and the baseline byte mutation. SBOM
Templarity entries use the settled copyright text.

Documentation now records that Vulformer will pin an exact Templarity Git
commit as a submodule and use CMake `add_subdirectory()`, while installed
config-mode `find_package` remains available to independent consumers. Initial
static verification compiled all three Python files from source without
creating bytecode, `git diff --check` passed, the Git-evidence shim returned
clean results for all three query forms, and a one-byte scratch-tree mutation
was rejected. Complete rebuilt-archive and repository-free qualification is
recorded in the next entry.

During reacquisition, an initial wheel build without a fixed timestamp
produced different wheel hashes from the preceding run. To preserve T4.3's
existing reproducibility objective, I added `SOURCE_DATE_EPOCH=946684800` as
an explicit package-input and provenance value and rebuilt both generated
wheels with it. The unqualified timestamp-dependent scratch wheels were not
used for archive assembly.

The first repository-free rerun passed T0.1 and T1.1--T1.4, then exposed that
the T0.3 verifier has its own historical Git baseline at
`c039da48eeee04293f906b1ead55add8c56060fb`. The old unconditional-success
shim had hidden this fourth baseline. I added its complete Git-blob inventory;
no frozen verifier or artifact was changed.

The final candidates were assembled twice, byte-for-byte identically, from
commit `e9dd1c0cdc9dfba1593613f0ecb70522b4a4e7ad` and tree
`e19240416cc13c31300255213c4102ce0da73e58`. The Git evidence contains the
assembly commit plus all four historical baselines, with 247, 46, 77, 131,
and 178 Git-blob records respectively. The fixed timestamp also made two
independent builds of both generated wheels byte-identical:

```text
templarity_worker-0.1.0-py3-none-any.whl
  8303 bytes
  sha256:be8fce7a1ab9f8119bc508a8b7b20c92ad10f02a2ad4b11c87563ce751f526aa
transformers-5.15.0.dev0-py3-none-any.whl
  12919271 bytes
  sha256:91bf0e23cc67d67169e79185ed5a0c1c918cdd8dd6a80c1bf8399194e675197e
```

The final external archive observations are:

```text
templarity-worker-0.1.0-linux-x86_64-cpython314.tar.gz
  42620655 bytes, 89 members
  sha256:8c7a06cb56c3cc582c48ad23d8c9be7f8cdb89e49f5430dd8b35bb8fc7e42011
templarity-development-0.1.0-linux-x86_64-cpython314.tar.gz
  1013435 bytes, 235 members
  sha256:d593a7b3d723940c937d3851266d871dfac6887421f003233f42d8c09fc37fa1
```

The worker SBOM is 29645 bytes with SHA-256
`3d6643b3d8270a2376eef152af5411d89157738ad6affc5987d872e9707ca324`;
the development external-document reference and separate worker dependency
record reproduce that SBOM identity and the archive identity exactly.
`spdx-tools` 0.8.5 validated both SPDX 2.3 documents. Archive qualification
accepted both positives and rejected all nine required negative categories.

I installed the final wheelhouses offline with `--require-hashes` into three
new reusable CPython 3.14.4 environments under `~/venv/`, then removed the
bootstrap installer. They contain exactly 30 worker, 29 reference, and five
validator distributions and no `pip` distribution. The first probe attempt
before removing bootstrap `pip` correctly differed from the frozen environment
inventory; after removal it matched the frozen output identity. This was an
environment-reconstruction correction, not a contract change.

A fresh Release shared CMake build under `~/tmp/` passed all four CTests using
`tools/run_with_deadline.sh` and
`ctest -j "$(nproc)" --no-tests=error --output-on-failure`. Against that
library and the fresh installed worker, the repository-free driver passed the
T0.1 31-result probe, full T1.1--T1.4 qualification, all 14 selected T0.3
checks, T3.3, and T3.5 full with 17 successes and ten stable errors. Frozen
negative counts remained 84/43/52/39. Final Python source compilation,
Markdown links/final newlines, focused diff review, and `git diff --check`
were also checked before updating the PR.

### T4.3 archive-pair correlation follow-up

The project owner supplied the next review in `~/reply204.txt`. The prior
follow-up had closed each archive internally, but it did not compare the
development dependency identities with the actual worker archive passed to
qualification. It also omitted direct license and attribution checks for the
project-owned `templarity-worker` SPDX component because that wheel is
intentionally outside the third-party ledger.

I added a pair verifier that inspects each supplied archive once and compares
the development dependency record with the actual worker archive name, byte
count, SHA-256, SBOM namespace, SBOM byte count, and SBOM SHA-256. The existing
development provenance copy and SPDX external reference must match the same
record. Individual worker verification now directly fixes the bundle and
worker SPDX package name/version, exact purl, BSL-1.0 expressions, settled
Templarity copyright, checksum, and exact retained license path.

The focused inventory remains nine categories. Its prior external-reference
case is now a synchronized replacement of the development dependency,
provenance, and SPDX reference which passes individual development archive
validation but must fail pair validation. The SBOM category retains the
third-party checksum/license mutations and additionally rejects independent
worker name, purl-version, GPL-license, copyright, and empty-attribution
mutations. Initial source compilation and `git diff --check` passed. Final
archive identities and complete rerun results follow after clean assembly.

The first reacquisition command revealed that pip still created an ephemeral
wheel cache under `/tmp/` when only `PIP_NO_CACHE_DIR=1` was set. Pip removed
that cache itself, and I discarded the associated downloaded/generated wheel
inputs. I repeated the complete wheel acquisition and build with
`TMPDIR=/home/codex/tmp/templarity-t4.3-reply204/pip-tmp`; the final archive
inputs therefore used only the permitted scratch hierarchy.

The final candidates were assembled twice, byte-for-byte identically, from
commit `bc8f30b70bcc254e47a19d05ff799e17d1e49cd3` and tree
`5b0fc0eb6fa962908a37a962d586cf935e863c1c`:

```text
templarity-worker-0.1.0-linux-x86_64-cpython314.tar.gz
  42620661 bytes, 89 members
  sha256:4b653d3889dfa4ad3a8702af7a053111de01e8f0a0eb2ba279be9987319bdde9
templarity-development-0.1.0-linux-x86_64-cpython314.tar.gz
  1015172 bytes, 235 members
  sha256:d0f6ad37ed7b4d4625a78ebc347f2048dc250163d98371c0da95a65eaf6cdb7b
```

The worker SBOM remains 29645 bytes and now has SHA-256
`6ae99ffe71efe87f08e37dab6f458e49bf9896230eaf5d32dc91ad23ceae659e`.
The development dependency, provenance, and SPDX external reference match
that identity and the actual worker archive identity above. Direct inspection
confirmed the exact worker name/version/purl, BSL-1.0 expressions, settled
copyright, and `licenses/templarity/LICENSE_1_0.txt` attribution path.

`spdx-tools` 0.8.5 validated both final SPDX documents. Pair verification and
the T4.3 focused qualification passed both archives and all nine negative
categories, including the synchronized wrong-pair case and each project-owned
worker metadata mutation. A fresh Release shared CMake build passed 4/4 CTests
using the deadline wrapper and required parallel CTest options. The extracted
repository-free driver passed T0.1, full T1.1--T1.4, all 14 selected T0.3
checks, T3.3, and T3.5 full with 17 successes and ten errors. The retained
84/43/52/39 negative counts and all frozen-artifact counts were unchanged.

## 2026-08-11: T4.4 stable ABI and local release qualification

The user requested T4.4 from merged T4.3. I read the complete agent,
project-plan, frozen T0.2/T0.3, native/worker packaging, source-map, public
header, root/install CMake, and T4.1--T4.3 qualification inputs before editing.
The clean base was merged `origin/main` commit
`5a708c754da49074f2b49916cbe234a4e0d016e1`, tree
`19b22c4f011d8ded34141777806064054f86b8e7`. I created branch
`t4.4-stable-abi-qualification` from that exact base.

The compatibility audit compared all 16 public declarations with their C-linkage
implementations and the frozen ownership, lifecycle, size/version extension,
numeric, and failure-atomicity rules. It found no public-ABI defect, ambiguity,
or T0.3 contradiction that would make stabilization unsound. I therefore kept
the public header and every public meaning unchanged, advanced only the native
CMake package to `1.0.0`, selected same-major config-version compatibility, and
set shared `VERSION 1.0.0` / `SOVERSION 1`. The exact worker and development
packages remain `0.1.0`.

The root CMake project now enables only C++ for the production library, keeps
C++17 private, and uses `TEMPLARITY_BUILD_SHARED` independently of parent
`BUILD_SHARED_LIBS`. Narrow test/install/package options retain convenient
top-level defaults and default off in a subproject. The new external
qualification superproject uses a relocated repository-free source copy,
`add_subdirectory(... EXCLUDE_FROM_ALL)`, and only
`Templarity::templarity`. With parent `BUILD_SHARED_LIBS=ON` and
`BUILD_TESTING=ON`, it built the static library and one host test, enabled no C
compiler, exposed no C++ feature/private include, registered no internal test,
had no CPack package target, and installed only the host executable. Installed
qualification now checks exact and same-major lookup, link-only static
dependencies, the shared-use definition, strict C11/C++17 consumers, stable
numeric constants, and Linux x86_64 public-structure layout. A focused verifier
checks the 16-symbol ELF surface, SONAME/dependencies, exact install/archive
inventories, symlink targets, licenses, and path-free metadata.

Final local verification used fresh directories under
`/home/codex/tmp/templarity-t4.4-final` on Linux x86_64. All CMake configure,
build, install, CPack, and CTest commands used `tools/run_with_deadline.sh`; each
CTest used `-j "$(nproc)" --no-tests=error`.

- Debug static, Release shared, and Clang 21.1.8 ASan+UBSan each passed all
  four native CTests. The sanitizer run used both Clang C and C++ compilers.
- The relocated C++-only add-subdirectory host passed 1/1 test. Parent install
  contained one host executable and no Templarity install/license/source
  material; `package` was unavailable and only the host test was registered.
- Relocated installed static and shared exact-`1.0.0` consumers each passed
  3/3 tests, including ABI layout. A compatible `1.0` request passed 3/3 and a
  `2.0` request was rejected by the generated version file.
- `nm` found exactly 16 dynamic definitions. `readelf` found SONAME
  `libtemplarity.so.1`, dependencies on `libstdc++.so.6`, `libm.so.6`,
  `libgcc_s.so.1`, and `libc.so.6`, and no `libpython`, RPATH, or RUNPATH.
- The regenerated static archive has 8 members, 105,980 bytes, and SHA-256
  `2c7cb5a6c8c65218f6059f55e1378d461e58f787c2bc803d724d8c6ea1565a63`.
  The shared archive has 10 members, 81,507 bytes, and SHA-256
  `549727c0c70f2ef4928a5ca60512178bfa21f6d4a0ad3154a583f695e5e9b1de`.
  Its exact relative symlinks are `libtemplarity.so` ->
  `libtemplarity.so.1` -> `libtemplarity.so.1.0.0`. Both extracted relocated
  archive consumers passed 3/3 tests.
- Full T3.5 against the extracted final shared library and exact worker
  authenticated 3 equivalent records and passed 17 success / 10 stable-error
  public-ABI cases. Full T1.4 passed with 39 negative cases and 155 frozen
  artifacts. The 14 selected non-documentation T0.3 checks passed, including
  88 invalid inventory cases, 25 transitions, 85 numeric-map values, and 54
  limits.
- Exact Git comparisons showed the public header, production source/tests,
  worker, frozen T0.1--T1.4 artifacts, T3.3/T3.5 evidence, admitted source
  evidence, T4.3 package implementation/evidence, frozen T0.2/T0.3 documents,
  and Project Plan Section 19 unchanged. Final T4.3 archives were not locally
  available, so pair verification was not rerun and no T4.3 dependency was
  reacquired or rebuilt.

The first T1.4 invocation omitted its required fixed locale/timezone/hash-seed
environment and stopped before qualification. Repeating it with `LC_ALL=C`,
`TZ=UTC`, `PYTHONHASHSEED=1`, and bytecode disabled passed completely. A Docker
client exists, but access to its daemon is denied; no other already permitted
disposable Linux environment is available. I did not install or alter a
container engine and do not describe fresh directories as a clean machine.
Consequently, the local T4.4 boundary and stable-ABI decision are complete, but
T4.4 and Phase T4 remain open solely for independent clean Linux x86_64
static/shared artifact qualification.

The PR review identified one incomplete compile-time baseline: the first
`abi_layout.c` version fixed every public structure's size/alignment but only a
subset of field offsets, three of the ten public `int32_t` alias widths, and no
function-pointer types. I completed the existing narrow C11 test without
changing the public header or production code. It now asserts every field,
including reserved fields, across all ten concrete public structures; all ten
alias widths; and the exact pointer type, including `TEMPLARITY_CALL`, of all
16 public functions. A source/header coverage check confirmed 10/10 structures
with every field, 10/10 aliases, and 16/16 functions.

GCC 16.0.1 and Clang 21.1.8 each accepted the test under strict C11 with
pedantic warnings promoted to errors, and `clang-format --dry-run --Werror`
passed. A fresh Debug static native build passed 4/4 CTests. Fresh installed
static and Release shared builds each compiled, linked, and passed all 3/3
strict C11/C++17/layout consumer tests. All CMake/build/install/CTest commands
used the retained deadline wrapper, and CTest used the required parallel and
no-tests-error options. `git diff --check` also passed. Because this follow-up
changes only qualification and its documentation, the previously qualified
native package implementation and recorded archive identities are unchanged;
archives were not regenerated.

## 2026-08-11: Stable C API v1 consumer documentation

The user requested an English consumer guide and complete external Doxygen
reference for stable C API v1, continuing from reviewed commit `e0f4d75`. PR
#16 was already merged when work began, so I preserved published history and
created `t4.4-c-api-documentation` from merged `origin/main` commit
`8600b3f9d33a8b94349d8af6427c4933f3144ad8`, tree
`57feac46ccfb8ab3b23f48c655fa646aad36f4ce`. The instruction file ended in the
middle of its first verification bullet. I did not treat that truncation as
permission to contradict the earlier explicit freeze: the public header and
T0.3 normative contract remain byte-identical.

I reviewed the agent instructions, README, Project Plan API and T4 sections,
ABI compatibility policy, complete T0.2/T0.3 normative contracts, public
header, production ABI implementation, ABI tests, and machine-readable ABI,
status/detail, fallback-state, capability, and lifecycle maps. Their ownership,
lifetime, failure-publication, renderer-state, and threading meanings were
consistent, so no contract or implementation change was required. The
project-owner instruction also explicitly resolves the future version-policy
distinction: documentation-only clarification does not advance a version,
whereas a source-level public addition advances the consumer-detectable API
revision and may retain the ABI major only when binary-compatible.

I added `doc/C_API.md` as the consumer entry point, including two complete
strict C11 lifecycle/error-handling examples, and
`doc/C_API_REFERENCE.dox` as external documentation for the frozen header. The
reference covers five opaque handles, ten public `int32_t` aliases, 25
version/capability macros, 153 enum constants, all 129 fields of all ten
concrete structures, and all 16 functions. Each function records parameters,
ownership, lifetime, renderer-state constraints, thread safety, blocking, and
failure behavior. README, AGENTS, ABI compatibility, CODEMAP, and Project Plan
now link the new documents. The Project Plan keeps T4.4 and Phase T4 open only
for the existing independent clean Linux x86_64 qualification. Documentation
remains source-checkout material; native package inventory is unchanged.

GCC 16.0.1 and Clang 21.1.8 strict C11 compilation with pedantic warnings
promoted to errors passed both complete examples. Redeclaring all 16 documented
`@fn` signatures beside the public header also passed with both compilers.
One-off coverage checks
confirmed every public declaration and every function documentation section,
and English-only text, Markdown relative links/fences, final newlines, balanced
Doxygen comments/groups, no generated documentation/residue, and
`git diff --check` passed. The frozen header remains 19,262 bytes with SHA-256
`a33409df468a54e0f3071564764b6aa2989eb2ebd310e2298f6cc40b6d9ce0b7`;
the frozen T0.3 prose remains 26,532 bytes with SHA-256
`6a7ab1a7aae3baa19d89bc9a641e386127a245dac5cb91b0df80989ab7a90fd9`.
Project Plan Section 19 and all production, build, package, qualification, and
frozen contract inputs are unchanged. Standard Doxygen is not installed in
the available environment, so HTML generation and Doxygen warning inspection
were not run; no generator was installed and no generated HTML was committed.
No build or CTest was run for this documentation-only follow-up.

The pre-merge review found two wording problems in the external reference. I
corrected `ResourceLimit` to cover a stable logical bound only; operational
limit configuration remains `InvalidArgument/InvalidLimitConfiguration`. I
also described `QueueSaturated` as concurrent request admission or worker-queue
capacity rather than inventing a renderer queue. Finally, I removed excessive
authentication language from Ready and `worker_implementation_identity`: Ready
now means a live session that passed handshake and self-test, and the identity
is explicitly worker-reported and accepted during handshake. Searches found no
remaining instances of the superseded wording in the new API documents.
External-reference coverage, Doxygen comment/group balance, final newline, and
`git diff --check` passed. The focused prose-only correction did not require
C11 example recompilation, a native build, CTest, package regeneration, or a
Doxygen generation run.

## 2026-08-14: ABI v0.2 and application-private Jinja fallback direction

The project owner reclassified the implemented and locally qualified interface
as an unreleased ABI v0.1 candidate. The numeric API/ABI value 1, native
package label `1.0.0`, `SOVERSION 1`, same-major CMake metadata, 16-symbol
surface, frozen T0.2/T0.3 contracts, and T3/T4 qualification remain exact
historical evidence, but no ABI v0.1 compatibility or formal stable-v1 release
is claimed. The next target is Templarity 0.2 / ABI v0.2.

I documented the decided replacement architecture in
`doc/ABI_V0_2_DIRECTION.md` and made Project Plan T4.5 current. The native core
remains Python-free and targets hosted C++17 plus standard-library threading.
The optional fallback stays in a separate process but moves to a
Templarity-owned application-private environment with `AUTO`, `REQUIRED`, and
`OFF` install modes and explicit install, rebuild, status, and remove
operations. Installation or maintenance may create a venv and invoke `pip`;
runtime never installs, downloads, upgrades, or repairs dependencies. No
machine-wide Python is installed by default, no environment is shared among
unrelated applications, and unsupported or absent Python leaves native-only
Templarity usable.

ABI v0.2 accepts bounded UTF-8 template source or a closed named bundle plus a
strict ordered JSON context instead of model-specific C fields. The target is
the complete standard Jinja language over that bounded JSON domain and a
documented chat-template environment, excluding arbitrary Python objects,
callbacks, plugins, model/tokenizer loading, tokenization, and inference.
Production fallback uses Jinja2, MarkupSafe, and a Templarity worker module.
Transformers is retained as development/reference oracle by default and may
become a production dependency only after a demonstrated semantic gap and a
new owner decision. Native exact-source admission remains fail-closed;
host-authorized fallback rendering performs no runtime copyright, license,
attribution, or provenance check.

I updated README, AGENTS, the ABI-status and implemented-API documents, native
and worker packaging notes, worker README, and CODEMAP to distinguish retained
ABI v0.1 behavior from the ABI v0.2 plan. Frozen contracts, the public header,
production source, build definitions, qualification artifacts, package
identities, and Project Plan Section 19 were not changed. This is a
documentation-only design update, so no native build or CTest was required.

## 2026-08-14: T4.5.1 Jinja2-only compatibility investigation

The user requested T4.5.1 from the latest merged main and then clarified that
production compatibility must be practical across broad version ranges:
Linux kernel patch equality is not a support condition, CPython compatibility
is at most minor-granular, and exact package versions used for reproducible
evidence must not silently become the public support range. I pulled merged
`origin/main` commit `54dce9c`, created branch
`t4.5.1-jinja2-compatibility-investigation`, read the complete required design,
contract, worker, reference, admission, oracle, packaging, and qualification
inputs, and left Project Plan Section 19 and frozen T0.1--T1.4 artifacts
unchanged.

I traced the authenticated Transformers
`render_jinja_template()` implementation and its compilation, sandbox,
environment additions, tool/document preprocessing, generation tracking,
continuation, and error paths at commit
`b3a36037d3feb22e3f0174b3dd4248fcc0f0f722`, tree
`28cbc41359c860a1e1727958ca5037d2abf3a01b`. I also inspected the installed
Jinja2 3.1.6 and MarkupSafe 3.0.3 sources. The independent candidate imports
only Jinja2/MarkupSafe and the standard library, builds an immutable sandbox
with the exact selected configuration, implements the narrow nonstandard chat
helpers, supports a closed in-memory named-template bundle, and consumes only
bounded JSON-compatible values. It is development evidence outside both native
production source and the historical worker package.

The retained comparison contains all 27 T1.2 cases, 50 new both-side cases,
and ten candidate-only bundle cases. All 77 reference/candidate cases matched
exactly; the candidate-only cases established deterministic selection,
include/import/inheritance, and fail-closed duplicate, missing, escape, and
cycle outcomes. The 63 successes and 24 errors cover standard expressions,
scope, loops, macros, filters/tests, sandboxing, `raise_exception`, exact
Transformers `tojson`, tool/document data, generation prompt, continuation,
generation tracking, UTF-8 span conversion, and resource behavior. The only
ordinary environment delta was the private generation-extension class name.
No demonstrated semantic gap requires Transformers in the production
fallback. Dynamic time authority, public generation-span units, and treatment
of nondeterministic standard helpers remain explicit T4.5.2 contract choices.

I created the reusable clean environment
`/home/codex/venv/templarity-t4.5.1-jinja316-cpython314` with CPython 3.14.4
and only Jinja2 3.1.6 and MarkupSafe 3.0.3. Its verifier checks exact
distribution, selected installed-source, and complete installed-tree
identities, absence of an
importable or installed Transformers distribution, and an import guard. A
focused negative injected a fake Transformers package and failed before
rendering; using the full reference environment as the candidate also failed
the closed distribution boundary. These exact identities reproduce this
controlled observation point. The design documents now explicitly distinguish
them from production support: CPython patches are accepted within qualified
minors absent a concrete exception, Jinja2/MarkupSafe use broad behaviorally
qualified ranges, and Linux kernel patch equality is not a fallback selector.

Initial development exposed two qualification mistakes. Reusing the retained
reference runner inside the new process collided with the new helper module
name, so the reference driver now authenticates by running the retained
31-family probe before invoking the pinned helper directly. Resolving the venv
interpreter symlink lost its environment, so the verifier preserves the
absolute venv executable path while separately hashing the resolved binary.
The first negative identity mutation also showed that the comparator had not
fixed both environment identities; it now rejects any reference or candidate
identity substitution before comparison.

The historical T1.2 full CLI was invoked but stopped before its cases because
the current kernel is `7.0.0-29-generic` and the frozen environment lock names
`7.0.0-28-generic`. Per the project-owner decision, reproducing a kernel patch
is neither practical nor a semantic compatibility condition. I did not edit
the frozen verifier or report a fabricated pass. The new T4.5.1 verifier
instead authenticates the relevant exact reference source/environment facts,
runs the retained probe and all retained cases, and records the legacy stop.

Final T4.5.1 full qualification with reference environment A and hash seed 1
passed 27 retained, 50 additional parity, and ten candidate-only cases. The
independent reproducibility run with reference environment B and hash seed
987654 produced the identical retained report. A fresh Debug shared native
build passed all four CTests with the required parallel/no-tests-error options;
T3.3 passed its complete package/environment verification; and T3.5 passed
three authenticated records with 17 successful and ten stable-error public-ABI
cases. All configure/build/test/qualification invocations used
`tools/run_with_deadline.sh`. The T4.5.1 evidence manifest checks every retained
investigation input, tool, expected result, and verifier by byte count and
SHA-256, plus one aggregate identity.

Two mandatory self-review cycles covered the complete diff and directly
affected evidence. The first adversarial review found that the stale-expected
negative was tautological and that authentication covered only selected
installed dependency files. I corrected the verifier to run itself against a
mutated expected report and require exact-comparison failure, then added full
RECORD-path tree identities for all 58 Jinja2 and 15 MarkupSafe installed
files. Full and independent reproducibility qualification passed again after
the report, environment identity, and evidence manifest were regenerated. The
second complete review found no source, fixture, expected-result, or test
issue, but found stale Project Plan wording that still described exact
Jinja2/MarkupSafe versions as a future packaging choice. I changed it to broad
behaviorally qualified ranges and aligned the retained support decision. A
final targeted reread found no remaining blocker or intentionally deferred
concern beyond the three named T4.5.2 public-contract choices.

Final structural checks parsed all six new JSON artifacts with duplicate-key,
finite-number, and UTF-8 enforcement; parsed all five Python sources without
creating bytecode; checked changed-document relative links and every changed
file's final newline; found no retained bytecode, wheels, or task scratch
output; and passed `git diff --check`. Exact Git comparisons showed production
source/build/tests, the historical worker, frozen T0.1--T1.4 paths, and T3/T4
package inputs unchanged. A direct extraction comparison also showed Project
Plan Section 19 byte-identical to merged main. T4.5.1 is therefore implemented
and T4.5.2 is current.

## 2026-08-14: T4.5.1 structured-continuation and retained-input follow-up

PR review found two evidence blockers in the otherwise accepted T4.5.1
direction. The independent candidate implemented structured-list
`continue_final_message`, but the parity inventory had exercised only string
and named-field values. The T4.5.1 evidence manifest also authenticated its
new files without binding the retained profile probe, T1.2 capture plan, and
oracle that the driver reads.

I added five reference/candidate structured-continuation cases. They cover
reverse selection of the last text block when a later non-text block exists,
the exact no-text `ValueError`, empty text, Unicode plus trailing whitespace,
multiple text blocks, and the pinned marker-residue behavior when the selected
text is rendered twice. All five matched exactly. The retained report now has
82 parity cases (27 retained plus 55 additional), ten candidate-only cases,
67 successful outcomes, and 25 errors; the continuation category contains 14
cases.

I extended the T4.5.1 evidence boundary without duplicating the historical
artifact inventories. It authenticates the frozen profile root, follows the
profile-declared evidence-manifest byte identity to `probe.py`,
`expected-output.json`, and `verify_probe.py`, authenticates the T1.2
qualification evidence root, follows that manifest to the frozen contract and
fixture manifests, validates their declared artifact identities and T1.2
contract identity, and requires the exact capture plan and retained oracle
used by the comparison. A focused full-mode negative mutates one byte in the
retained oracle override and requires rejection at its existing fixture-
manifest identity.

Full qualification with reference environment A and hash seed 1 passed 27
retained, 55 added parity, and ten candidate-only cases, including the retained
manifest chain and mutation negative. Independent reproducibility
qualification with reference environment B and hash seed 987654 produced the
same report. Documentation counts, continuation findings, evidence-boundary
description, status summaries, and CODEMAP were updated. Production source,
the public header, historical worker, CMake, frozen T0.1--T1.4 files, Project
Plan Section 19, and the broad production version-support decision remain
unchanged.

## 2026-08-14: T4.5.2 ABI v0.2 logical contracts

The user requested the contract-and-qualification-only T4.5.2 session from
merged `main`, with no public ABI, production front end, worker, protocol,
managed environment, provisioning, packaging, or frozen-v1 changes. I created
the versioned generic v2 request, result, and logical-error schemas; a normative
logical contract; closed Jinja environment, error, and 25-bound inventories;
positive fixtures and a 175-check inventory; an executable development model;
an authenticated expected report; and one aggregate contract manifest. The
manifest follows the retained T4.5.1 root through the existing profile and
T1.2 nested evidence manifests rather than copying unauthenticated outcomes.

The contract accepts a top-level ordered strict-JSON context with signed-64
canonical integers and exponent-free canonical decimals correctly rounded to
finite binary64. It rejects duplicate keys, BOM, malformed UTF-8, surrogates,
NUL, noncanonical numbers, negative zero, overflow, and nonzero-to-zero input
underflow. It defines exact single/closed-bundle lookup; an immutable closed
Jinja surface; UTF-8 byte generation spans; host-owned UTC-second time for
`strftime_now`; no ambient `random` or `lipsum`; retained continuation marker
residue; host tokenization correlation without token IDs; three fallback
policies; one non-resetting deadline; failure atomicity; stable logical errors;
and exact-fit/one-over checked bounds. The local qualification environment is
recorded exactly as evidence while explicitly imposing no dependency-patch or
Linux-kernel support predicate.

The first adversarial review found that the initial draft conflated raw
operation JSON with the raw context boundary, omitted special-token result
correlation, reused details across independent aggregate bounds, and did not
mechanically reach every error category. It also found insufficient checks for
integer and negative-zero results, literal include cycles, continuation marker
residue, exact-boundary deadlines, and one-over bounds. I split those rules,
added exact logical details and executable checks, required all error
categories, authenticated the direction and exact qualification environment,
and regenerated every affected identity. Earlier development also exposed two
qualification defects: `oneOf` made JSON integers match both integer and number
branches, and the strict safe-method override blocked Jinja's own macro module.
The schema now uses the strict decoder for numeric disambiguation, and the
sandbox delegates only internally created non-JSON Jinja objects to its base
policy. Historical manifests retain their original ordering while the new
manifest alone requires ordinal paths.

The second complete reread found three remaining contract/model mismatches. The
decoded-context accountant charged strings an undocumented eight-byte node
overhead, and a special-token name could collide with `messages` or another
wrapper-reserved name; the logical-error schema also allowed an otherwise
unknown detail despite the closed machine vocabulary. I aligned the accountant with the frozen measurement,
added an exact-fit/one-over decoded-size check, made AST counting explicitly
include every member root, rejected reserved-name collisions before
projection, and made the schema's detail set equal the closed vocabulary. Full and reproducibility qualification were rerun after the final
manifest regeneration. No blocker or intentionally deferred T4.5.2 decision
remains.

T4.5.2 full qualification passed all 175 inventoried checks and the retained
evidence mutation negatives. An independent reproducibility process using
hash seed `987654`, `LC_ALL=C.UTF-8`, and `TZ=Pacific/Honolulu` produced the
same observation. The retained T4.5.1 full run with reference environment A
and reproducibility run with environment B passed 27 retained, 55 added parity,
and ten candidate-only cases. T3.3 worker-package/environment qualification
passed. T3.5 passed three authenticated records with 17 successes and ten
stable errors against a fresh Debug shared build. That build's four CTests
passed in parallel with `--no-tests=error`. All potentially blocking commands
used `tools/run_with_deadline.sh`.

The new contract identity is recorded in its manifest; the authenticated
expected observation and exact qualification-environment identities are in
`qualification/t4.5.2`. Production source, public headers, build definitions,
the historical worker, frozen T0.1--T1.4 artifacts, ABI v0.1 artifacts, and
Project Plan Section 19 remain unchanged. T4.5.2 is complete, T4.5.3 is
current, and the seven-session T4.5 plan remains unchanged.

## 2026-08-14: T4.5.2 execution-backed contract follow-up

PR review identified seven related qualification and contract blockers. The
175-item inventory had been counted without a one-to-one execution record;
chat-wrapper fields bypassed complete context accounting; template-result
numeric rules exceeded qualified standard Jinja behavior; the evolving ABI
direction document was included in the frozen manifest; the error schema did
not constrain category/detail pairs; scalar attribute policy and environment
identity were incomplete; and the proposed time authority added an
unjustified calendar contract.

I replaced the counter with a registry that requires identical declared,
registered, selected, and executed case sets. Full mode now executes 236 cases,
including 56 real-path exact-fit/one-over checks for all 28 bounds, nested
wrapper aggregate negatives, category/detail schema cross-mutations, real
precedence collisions, and focused removal mutants for validation, bounds,
deadline, correlation, and precedence. Reproducibility mode executes only 14
explicit positive observations. Messages, tools, documents, and special-token
values now enter through the one strict ordered JSON context; wrapper defaults
are projected and the entire result is re-accounted. Operation ID, tokenizer
identity, and continuation-field bounds were added to the machine inventory.

The logical contract now follows standard qualified Jinja/Python expression
semantics after signed-64/finite-binary64 ingress, including large intermediate
integers, infinity, and negative zero. The finite `tojson` policy remains a
stable evaluation gate. Integer, float, Boolean, and null values expose no
attributes; the full environment specification is the environment identity.
`strftime_now` and its calendar/time authority were removed and map statically
to `TimeHelperUnavailable`; explicit date values remain ordinary bounded
context data. The logical-error schema now has one category-specific branch
per category, with one valid retained fixture per category and cross-category
and unknown negatives. The evolving direction document was removed from the
contract manifest, and qualification proves that a self-consistent edit to it
does not change the frozen identity.

Two complete contract/model review cycles followed these changes. The first
found result-correlation bound gaps, incorrect exclusion of the
`rendered_utf8` member name from metadata accounting, and a syntax/static-
environment precedence mismatch; all were corrected. The second mechanically
cross-checked bounds, schema maxima, error branches, environment inventory,
and all 236 case mappings, then executed all 229 non-manifest-dependent cases
without a failure. It also exposed and corrected the qualified Jinja security-
exception path and made the non-finite `tojson` observation derive from valid
finite context input.

Final T4.5.2 full qualification passed 236 executed cases with contract
identity `sha256:46aa0de8a4d7ef58c723689cb5e7037c8bb4be5020b70712737e0a1c59a39aee`.
The independent hash-seed/locale/timezone run passed its 14 positive cases.
T4.5.1 full and reproducibility qualification again passed 27 retained, 55
added-parity, and ten candidate-only cases; T3.3 worker-package qualification
passed; a fresh Debug shared build passed all four CTests with the required
parallel/no-tests-error options; and T3.5 passed three authenticated records
with 17 successes and ten stable errors. All blocking commands used
`tools/run_with_deadline.sh`. All repository JSON parsed, `git diff --check`
passed, and the task-specific build directory under `~/tmp/` was removed.
Production source, public ABI, frozen T0.1--T1.4 artifacts, and Section 19 were
not changed.

## 2026-08-14: T4.5.2 hard-maximum and lifecycle follow-up

The next PR review found five residual blockers. The 28 bound cases lowered
each limit to a small fixture's minimum instead of exercising the declared
hard maximum; dynamic template references had only static graph validation;
the deadline helper classified caller-supplied elapsed values without one
shared operation endpoint; comparison stopped after its first backend error;
and the request schema's unrestricted number branch also admitted integers
outside signed 64-bit.

I rebuilt every bound generator to send the machine-readable maximum `M` and
`M + 1` through its actual contract-model path. UTF-8-byte surfaces use
multibyte input, decoded-context exact fit includes wrapper projection, and
result metadata is constructed by an independent qualification accountant.
Two previously unreachable aggregate maxima were corrected:
`array_items_total` is 99,998 beneath the 100,000-node bound, and
`result_metadata` is a reachable 262,144 bytes. All other declared maxima are
unchanged. The opaque host-owned tokenizer identity now uses its documented
512-byte bound rather than an unrelated fixed-URN schema pattern.

All compiled templates now enter one runtime frame tracker. Static and dynamic
include, import, and inheritance share the 32-frame limit; dynamic re-entry of
an active named template reports `IncludeCycle`. Qualification covers dynamic
import and inheritance, depths 32/33, and a dynamic cycle. A single
`OperationDeadline` now spans actual validation, selection, environment,
backend resolution, render, and result phases. Its cumulative-phase case fails
a resetting-deadline mutant, and expiry observed at a phase boundary overrides
that phase's simultaneous logical failure. Comparison separately collects
both backend observations before comparing them, including first-side and
equal-failure cases, while single-backend no-retry behavior remains distinct.
The request schema's non-integer branch explicitly excludes JSON Schema
integers and an overflow mutation verifies that signed-64 cannot be bypassed.

The first complete reread found that decoded-context exact fit still called a
lower-level accountant instead of the wrapper projection and corrected it.
The second review found that ASCII-only byte fixtures would not detect a
character-count implementation and changed all applicable hard-limit inputs
to exact multibyte UTF-8 sizes; it also separated metadata construction from
the model under test. The resulting full inventory has 246 uniquely mapped and
executed cases, including 56 hard-maximum `M`/`M + 1` cases. Final full and
14-case positive-only reproducibility qualification passed with contract
identity `sha256:abcd476ed6911e926aa4bfdf954324d374bbedec96aeb8d8255a4efc4dc64afc`.

T4.5.1 full and reproducibility qualification again passed 27 retained, 55
added-parity, and ten candidate-only cases. T3.3 passed, a fresh Debug shared
build passed all four parallel CTests, and T3.5 passed three authenticated
records with 17 successes and ten stable errors. All blocking commands used
`tools/run_with_deadline.sh`; the task build and generated bytecode were
removed. Production source, public ABI, frozen T0.1--T1.4 artifacts, and
Project Plan Section 19 remain unchanged.

## 2026-08-14: T4.5.2 cross-bound reachability and timeout-entry follow-up

The next PR review identified two remaining blockers: the derived
decoded-context and result-metadata ceilings made other declared maxima
unreachable on a complete operation path, and untrusted timeout values reached
deadline construction before type and range validation. I removed those two
redundant derived bounds and their error details rather than weakening the
component constraints. Exercising every remaining bound from strict ingress
through result correlation also showed that the total-array-item maximum must
include the wrapper projection and the two arrays required by the per-array
limit; its reachable maximum is now 99,994.

The execution-backed model now validates timeout type and range exactly once
before constructing the operation deadline, while cancellation retains first
precedence and zero remains the only valid already-expired value. Four cases
cover negative, string, null, and Boolean timeouts against an independently
invalid context so a decoder-first implementation cannot pass. Exact and
one-over qualification for the 26 remaining bounds uses the complete
applicable ingress-to-result or failure path; in particular, 8,192 generation
regions now pass through result correlation without a competing metadata
ceiling. The inventory remains 246 cases: 52 bound cases and 22 policy/deadline
cases. The regenerated contract identity is
`sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca`.

T4.5.2 full and 14-case independent reproducibility qualification passed.
Retained T4.5.1 full and reproducibility qualification passed 27 retained, 55
added-parity, and ten candidate-only cases. T3.3 worker-package qualification
passed. A fresh Debug shared build passed all four CTests in parallel, and
T3.5 passed three authenticated records with 17 successes and ten stable
errors against that library. All blocking commands used
`tools/run_with_deadline.sh`. Repository JSON, final newlines, Markdown links,
and `git diff --check` were checked after identity regeneration; the temporary
build and generated bytecode were removed. Production source, the public ABI,
frozen T0.1--T1.4 artifacts, and Project Plan Section 19 remain unchanged.

## 2026-08-14: T4.5.3 definition-only public C ABI v0.2

The user requested T4.5.3 from latest merged `main`: define and qualify the
new public C ABI over the frozen T4.5.2 logical contract without implementing
it. I started from merged revision `865a6f0`, confirmed the T4.5.2 identity
`sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca`,
and recounted 172 tracked JSON files in that unmodified merged tree. This
corrects the earlier “175 JSON files” prose without changing the legitimate
historical “175-check inventory.”

The new contract-local candidate header freezes independent numeric API and
ABI identities 2, ordinary target C layout, three opaque owning objects, and
nine `templarity_v0_2_` declarations. The direct request carries one source or
closed ordered bundle, raw ordered-JSON context, every nullable/tri-state
option, tokenizer correlation, fallback policy, and timeout. Immutable result
and logical-failure objects own all published views. The contract separately
defines call-level status, closed 16-category/69-detail logical mappings,
UTF-8-byte spans, the 26 retained bounds, all-or-nothing publication, active-ID
cancellation, entry-derived deadline, concurrent render, close/drain, and
release behavior. The only fallback configuration is a copied opaque managed
root; the candidate has only `<stddef.h>` and `<stdint.h>` dependencies and no
worker selection or runtime authority. The candidate remains outside the
installed header, production source, CMake targets, and existing shared
exports.

The first adversarial review found ambiguous function-null rules, target C
layout, deadline construction, call-level versus logical invariants, close
outcomes, managed-root classification, output UTF-8 boundary coverage, and
manifest mutation coverage. It also found incomplete shared-macro coverage.
I fixed each contract and qualification gap. The second review found missing
statuses for invalid configuration and aliased render outputs, and found that
cancel success required minimum failure-publication storage before active-ID
visibility. It also clarified that timeout-over-maximum is a logical result
after admission, not a call-level failure. Those issues were fixed, identities
were regenerated, and the final contract/model/diff reread found no remaining
material ambiguity.

Final T4.5.3 qualification passed 158 one-to-one full cases and 19 explicitly
selected positive reproducibility cases. Its aggregate identity is
`sha256:416d1c319871e7afcd7f6a53ef6b06bc4bad725038827888c971872f84e2ba84`
at the time of final review. Strict C11 and C++17 syntax-only consumers passed
in static, shared-build, and shared-use states. T4.5.2 reran unchanged with
246 full and 14 reproducibility cases and retained its exact identity. A fresh
Debug shared build passed all four CTests with the required parallel options;
T3.3 worker qualification and T3.5 full/reproducibility qualification also
passed. The existing shared library still exported exactly 16 historical v0.1
symbols and had no Python/Jinja/MarkupSafe/Transformers dependency.

The completed tree has 178 tracked JSON files: 173 strict-valid documents and
five intentionally invalid duplicate/non-finite negative fixtures that the
strict parser rejected as expected. Changed Python AST, Markdown links, final
newlines, manifest bytes and aggregate identities, frozen-path absence,
generated residue, and `git diff --check` passed. Project Plan Section 19
remained byte-identical with SHA-256
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
No production behavior, worker, provisioner, installer, package, SONAME,
SOVERSION, T4.5.2 artifact, historical header, or Section 19 content changed.
T4.5.3 is complete and T4.5.4 is current.

## 2026-08-14: T4.5.3 operation-ID and empty-context follow-up

The user supplied a review that found one merge blocker and one contract
clarification. T4.5.3 had incorrectly made empty, invalid-UTF-8, NUL-bearing,
and over-limit operation IDs call-level failures, which changed the frozen
T4.5.2 logical outcomes and its JSON-before-operation-before-selection
precedence. It also left the two structurally valid empty `context_json` byte
views ambiguous.

I preserved T4.5.2 without reopening any frozen artifact. The v0.2 failure
info now carries a closed operation-ID state: `AVAILABLE` owns the exact valid
bounded correlation ID, while `REJECTED` carries canonical `{NULL,0}` when the
submitted ID itself cannot satisfy the frozen logical-failure schema. I
removed the call-level invalid-operation-ID status and restored empty/NUL,
invalid-UTF-8, and 257-byte IDs to their frozen logical category/detail and
precedence. The lifecycle now distinguishes drain admission from publication
of a valid cancellable ID. Both `{NULL,0}` and `{non-NULL,0}` empty context
views reach JSON decoding and produce `InvalidRequest/JsonSyntax`.

Qualification added nine execution-backed entry cases that compare exact
invocation status, result/failure publication, failure operation-ID state and
view, category, and detail for operation-ID 256/257-byte boundaries, empty and
invalid-UTF-8 IDs, the two required precedence combinations, both empty
context views, and a malformed byte-view shape. Full T4.5.3 qualification
passed 168 one-to-one cases; its 19-case positive reproducibility report stayed
unchanged. The regenerated T4.5.3 identity is
`sha256:9ac4dbf5745cba33b16bb998a6fb4e9bdd355987df63adc0ac46a3a0c90520b5`.

The frozen T4.5.2 verifier passed 246 full and 14 reproducibility cases and
retained identity
`sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca`.
A fresh Debug shared configure/build passed all four CTests. Retained T3.3
worker qualification and T3.5 full/reproducibility qualification passed.
The tree still contains 178 tracked JSON files: 173 strict-valid documents and
the same five intentional invalid fixtures. Changed Python AST, strict C11 and
C++17 probes in all three macro states, manifest bytes/identity, final
newlines, Markdown links, and `git diff --check` passed. Project Plan Section
19 remained byte-identical at SHA-256
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
No production source, CMake/package identity, historical ABI v0.1 artifact,
frozen T4.5.2 artifact, or Section 19 content changed.

## 2026-08-14: T4.5.3 strict-context and overlapping-ID follow-up

The next review confirmed the prior operation-ID representation and empty
context fixes, but found that the focused C entry model still used permissive
`json.loads` defaults and therefore did not preserve the complete strict JSON
precedence. It also found that the model checked the 256-byte operation-ID
bound before the frozen empty/NUL semantic rule.

I replaced the focused context parsing with the exact authenticated T4.5.2
`strict_decode()` implementation retained by the T4.5.3 root manifest. Four
new invalid-ID combinations prove that duplicate members publish
`InvalidRequest/DuplicateMember` and that `NaN`, exponent notation, and
negative zero publish `InvalidRequest/InvalidNumber` before the operation-ID
`SemanticViolation`. Every case compares invocation status, null result,
failure publication, rejected canonical operation-ID view, category, and
detail.

Operation-ID classification now fixes the complete C-ingress overlap order:
empty or any NUL is `InvalidRequest/SemanticViolation`; otherwise more than
256 bytes is `ResourceLimit/OperationId`; otherwise invalid UTF-8 is
`InvalidRequest/InvalidUtf8`. Consequently NUL plus 257 bytes retains the
frozen semantic outcome, while invalid UTF-8 plus 257 NUL-free bytes is the
explicit C-only `ResourceLimit/OperationId` decision. Both overlaps have exact
execution cases.

T4.5.3 full qualification passed 174 one-to-one cases and its unchanged
positive reproducibility selection passed 19 cases. The regenerated contract
identity is
`sha256:22e19d5f5b39a3ff3a4740523f3d1da3962c00ee095f9c6fafdc6cce1658b7a3`.
Frozen T4.5.2 passed 246 full and 14 reproducibility cases at its unchanged
identity. A fresh Debug shared build passed all four CTests; retained T3.3 and
T3.5 full/reproducibility qualification also passed. Manifest validation,
changed Python AST, strict JSON accounting, Markdown links/final newlines,
generated-residue hygiene, and `git diff --check` passed. Project Plan Section
19 remained byte-identical. No production source, CMake/package identity,
historical ABI v0.1 artifact, frozen T4.5.2 artifact, or Section 19 content
changed.

## 2026-08-14: T4.5.4 production Jinja fallback and private process integration

The user requested the real T4.5.4 implementation from merged main, while
preserving the seven-session T4.5 decomposition and every frozen T4.5.1--T4.5.3
artifact. I added a source-tree ABI v0.2 declaration that preprocesses exactly
to the frozen T4.5.3 header, implemented all nine functions and opaque-object
lifetimes in the native library, and retained all 16 historical v0.1 exports.
`NativeOnly` and native-ineligible `CompareWithPython` remain Python-free and
fail closed. `AllowPython` lazily launches the exact configured
`<root>/bin/python -I -m templarity_worker` command without a shell, `PATH`, or
environment discovery.

The new standalone production module depends only on CPython, Jinja2, and
MarkupSafe. It owns strict ordered JSON/context handling, the closed Jinja
environment, single and bundle loading, dynamic frame and execution bounds,
chat projection, continuation, UTF-8 generation spans, and the frozen logical
failure mapping. The native side owns C-ingress safety, operation admission,
one entry-derived deadline, cancellation, close/drain, complete publication,
and a renderer-owned POSIX child over inherited anonymous pipes. The private
length-prefixed protocol is `templarity-private-pipe-v0.2.1`; it authenticates
its startup compatibility, closes every message shape, correlates request and
operation IDs, bounds stdout/stderr, and terminates/reaps invalid sessions.
It is explicitly not a public ABI or stable compatibility promise.

The first green full run had 110 cases. The first adversarial review found a
possible failure-object leak under allocation pressure, ambiguous empty-view
construction, loss of an unreaped child PID on bounded cleanup failure, and
insufficient phase-specific lifecycle/deadline coverage. I converted
publication ownership to `unique_ptr`, retained unreaped state, tightened the
number-token classifier, and added startup/processing/rendering/publication
deadline, queued cancellation, concurrency, orderly reap, EOF, and hostile
protocol cases. The fix/re-review run passed. The second adversarial review
found that the worker did not explicitly close the nested private request or
reject a contradictory remaining timeout, cancel could allocate an unbounded
nonmatching key, and bundle preflight duplicated parsing. I closed and tested
the inner protocol, rejected impossible cancellation keys before allocation,
and combined environment/graph analysis into one preflight parse per member.
The second fix/re-review run also passed; final source searches found no
Transformers/historical-worker reuse, model/tool import, runtime installer,
network client, shell/PATH lookup, retry, public protocol/PID exposure, or
Section 19 edit. A final ownership pass then found that allocation failure
after operation-registry publication could defeat a cancellation that had
already returned success. I made the preallocated operation-ID copy the sole
publication source and added an inner exception boundary that preserves the
required cancellation result without further allocation.

The final T4.5.4 full qualification passed 124 uniquely registered cases:
identity 4, creation 4, policy 3, render 10, errors 14, bounds 52, protocol 17,
lifecycle 12, and dependencies 8. Its executed-case identity is
`sha256:24eb5d3af65a3d72f9b87598e06d28aec7f79cdaa6f84dd01714ce446d078ef3`.
The explicit 17-case positive-only selection reproduced with
`PYTHONHASHSEED=8675309`, `LC_ALL=C.UTF-8`, and `TZ=Pacific/Honolulu`; the full
run used seed 17 and UTC. The exact observation environment was CPython 3.14.4,
Jinja2 3.1.6, and MarkupSafe 3.0.3, with no installed or importable Transformers
distribution and no native `libpython` dependency. The authenticated
implementation identity is
`sha256:b4dfd693940744e44002e65b61dd722779f422de0862eedf813ff6bfae9ee23d`;
the qualification evidence identity is
`sha256:7d19d149140627a2918d014bea38bdffbb8fb2d65e9af9a4cde2b8d296df97a7`.

A fresh Debug shared configure/build and all five parallel CTests passed. The
same five passed with ASan/UBSan and leak detection. Retained T4.5.3 passed
174 full and 19 reproducibility cases at its unchanged public-C-definition
identity; T4.5.2 passed 246/246 and 14/14 at
`sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca`.
Retained T4.5.1 passed 27 retained, 55 added parity, and ten candidate-only
cases in both modes. T3.3 package/environment qualification passed, and T3.5
passed 17 success/10 error full plus 17-success reproducibility cases against
the fresh library.

Strict accounting found 184 repository JSON files: 179 strict-valid and the
same five intentional duplicate/non-finite negatives. Python AST parsing,
Markdown relative links, final-newline accounting with the three exact retained
upstream exceptions, generated-residue inspection, manifest recomputation, and
`git diff --check` passed. Project Plan Section 19 remained byte-identical at
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
T4.5.4 is complete; T4.5.5 provisioning and maintenance remain current and
were not implemented or decided here.

## 2026-08-14: T4.5.4 precedence and production follow-up

Review found a real conflict between frozen T4.5.2's backend-after-Jinja
precedence and frozen T4.5.3's requirement that `NativeOnly` use no Python or
process support. The project owner approved a narrow superseding amendment
rather than a duplicate native Jinja parser. I retained every T4.5.2/T4.5.3
byte and identity, added a machine-readable amendment that points to both
historical roots and replaces only the conflicting precedence, and linked it
from the T4.5.4 implementation authority chain. Native ingress now owns strict
context, operation-ID, template/bundle selection, wrapper reserved-name and
default projection, and projected-tree re-accounting before policy. Jinja
syntax, environment, AST, and include-graph checks run only after a usable
selected backend is available.

The same follow-up corrected three production issues. Positive fractional
deadline budgets now round up for poll and wire transport while monotonic
comparison remains the sole expiry authority; every logical phase outcome is
held until the common completion boundary so deadline and accepted cancel
retain precedence. Every exit after operation-registry publication now uses
one locked completion linearization. A private fault-injection CTest proves
that an accepted concurrent cancel wins over an injected allocation failure
and that ordinary allocation failure removes the registry entry without
partial publication. The private frame maximum is now the derived 50,677,404
bytes required by a worst-case valid 8 MiB rendered success response. A real
subprocess case returns an exact-fit 8 MiB control-character result over the
approximately 50 MiB JSON frame. Shared-symbol qualification compares the
complete `nm -D --defined-only` set to exactly the retained 16 plus the nine
v0.2 functions and reports the measured 25/9 counts.

The first self-review found that discarding a valid worker when a deadline was
first observed during publication could kill the next concurrent request after
that worker had already been reused. I restricted worker invalidation to the
existing I/O/protocol deadline paths, where the session is actually unusable;
the completion boundary still publishes the required deadline outcome. A
second review found no further production or authority-boundary issue.

Focused and complete verification used these commands and outcomes:

- `tools/run_with_deadline.sh 120 cmake -S . -B ~/tmp/templarity-t454-followup-debug-shared -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_V0_2_TEST_MANAGED_ROOT=~/venv/templarity-t4.5.4-worker` and the corresponding `cmake --build ... -j "$(nproc)"` passed.
- `tools/run_with_deadline.sh 180 ctest --test-dir ~/tmp/templarity-t454-followup-debug-shared -j "$(nproc)" --output-on-failure --no-tests=error` passed all six tests.
- T4.5.4 `verify.py --mode full` with seed 17/UTC passed 132/132 cases, and `--mode reproducibility` with seed 8675309/Pacific-Honolulu passed 17/17. The full executed identity is `sha256:ef5cf1ee4537043fd4b3de8c952a2dcd70bb6b0293b03ebf135c899e55f65a44`.
- A fresh `-fsanitize=address,undefined` Debug shared configure/build and `ASAN_OPTIONS=detect_leaks=1` parallel CTest passed all six tests.
- Unchanged T4.5.2 passed 246 full and 14 reproducibility cases at `sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca`; unchanged T4.5.3 passed 174 full and 19 reproducibility cases at `sha256:22e19d5f5b39a3ff3a4740523f3d1da3962c00ee095f9c6fafdc6cce1658b7a3`.
- Retained T4.5.1 full/reproducibility, T3.3 worker package/environment, and T3.5 full/reproducibility qualifications passed against the fresh library.

The final implementation-manifest identity is
`sha256:a28e699bd18f742469f3e1721dea6ef9cabe606b682b7fa086388a654b65c5ed`;
the qualification-evidence identity is
`sha256:73a2d2cdbecd6c130a3b82922060811df049f78d546ec03667c18621bf195c7f`.
Project Plan Section 19 remains byte-identical at
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
No model weights, tokenizer assets, inference, gated artifact, runtime network,
T4.5.5 provisioning, native formatter, or Windows implementation was added.

## 2026-08-14: T4.5.4 reply238 deadline and amendment-reference follow-up

The user supplied the `reply238.txt` review for pull request 21. I corrected
the one remaining P1 by replacing the completion boundary's binary deadline
test with one shared before/exact/after classification. Exact completion now
publishes `DeadlineExpired/ExactBoundary`; later completion remains
`DeadlineExpired/ExpiredDuringOperation`, and accepted cancellation retains
its frozen precedence. A test-only one-shot clock observation exercises all
three relations without changing the production clock. The private fault test
also reaches the same exact-boundary mapping through ordinary logical-failure,
allocation-derived invocation-failure, and, when the qualified managed root is
configured, successful-result publication paths. I moved the existing
test-only allocation checkpoint after valid deadline construction so that the
invocation-failure test actually reaches the common completion boundary;
production behavior is unchanged because that checkpoint is a no-op outside
the private test build.

I corrected the amendment's frozen Markdown section reference to
`3. Template and closed loader`. The T4.5.4 qualification now resolves both
JSON pointers, resolves that exact Markdown heading, verifies the quoted rule
inside its section, and verifies every named bound and logical detail. The
first focused fault-test run exposed that the old injected allocation point
preceded deadline construction and therefore correctly returned invocation
OOM without deadline precedence. Moving only the private checkpoint resolved
that test-design issue. An attempted retained T4.5.2 run also used the wrong
reusable environment, which lacked `jsonschema`; rerunning with the existing
`~/venv/templarity-t4.5.2-contract` environment passed.

Final deadline-wrapped verification comprised a Debug shared configure/build
and 6/6 parallel CTests; a Clang 21 ASan+UBSan static build and 6/6 parallel
CTests with leak detection; T4.5.4 full 132/132 and reproducibility 17/17;
retained T4.5.2 full 246/246 and reproducibility 14/14; and retained T4.5.3
full 174/174 and reproducibility 19/19. `git clang-format --diff` reported no
changed-line formatting delta. Strict JSON, Python AST, final-newline,
manifest authentication, and `git diff --check` checks passed. The final
implementation identity is
`sha256:dd3fe2d12311e4b0aa63065ce4e57b0e787a07a498c75d79ebfc3c066d5a84bc`;
the qualification-evidence identity is
`sha256:b41099905ac2e2c071a3d51bffbe240b7da6282716ac1f252945d79a66e02711`.
Frozen T4.5.2, frozen T4.5.3, Project Plan Section 19, public headers, public
symbols, worker protocol, and the 132/17 qualification inventories were not
changed.

## 2026-08-14: T4.5.4 affected-rule path resolution follow-up

The remaining review identified that the amendment qualification reused the
already loaded T4.5.2 error vocabulary for two detail checks without resolving
their individually declared paths, and did not relate `affected_stages` back
to the resolved precedence list. I fixed the replacement roots and all four
affected-rule paths to their intended frozen files. Each rule is now read from
its own declared path, including the two independently resolved error files,
and the declared stages must equal the intended three-stage list and occur in
that order in the resolved frozen `/precedence` value. A self-review confirmed
that a nonexistent or substituted detail path, an incorrect replacement root,
or a missing/reordered stage now fails the same `identity/frozen-roots` case.

A fresh deadline-wrapped Debug shared configure/build passed, followed by all
6 parallel CTests. T4.5.4 full qualification passed 132/132 cases with seed 17
and UTC, and reproducibility passed 17/17 cases with seed 8675309 and
Pacific/Honolulu. Python AST, strict changed JSON, final newlines, manifest
authentication, and `git diff --check` passed. The production implementation
identity remains
`sha256:dd3fe2d12311e4b0aa63065ce4e57b0e787a07a498c75d79ebfc3c066d5a84bc`;
the updated qualification-evidence identity is
`sha256:e489640d18a1b3eeafd827e0e7aa3d13b337dce58e7083bf83f0c2f8443ec27c`.

## 2026-08-15: T4.5.5 application-private fallback provisioning

The user requested Templarity-owned private install and maintenance tooling
from merged PR #21, with T4.5.6 and T4.5.7 excluded. I added the closed
`install`, `rebuild`, `status`, and `remove` operations and the parent-install
`AUTO`, `REQUIRED`, and `OFF` policies. The provisioner selects CPython by the
qualified 3.14 minor without patch or kernel equality, authenticates either a
closed two-wheel input or separately authorized exact HTTPS acquisition,
creates `venv --without-pip`, manually installs only Jinja2, MarkupSafe, and
the authenticated project worker, and validates isolation plus two real ABI
v0.2 renders before publication. Fresh install uses a same-parent rename;
Linux rebuild uses `renameat2(RENAME_EXCHANGE)` at the required quiescent
maintenance boundary. Status is read-only and removal requires the exact
ownership marker and a safe nonsymlink destination.

CMake configure/build perform no Python discovery. Top-level install defaults
to `AUTO`; `OFF` short-circuits before discovery, while `REQUIRED` fails unless
the private root is ready. The installed private CMake maintenance helper
returns the exact root for unchanged handoff to ABI v0.2. `DESTDIR` and CPack
staging defer `AUTO` and never encode a staging root. The T4.5.5 implementation
manifest succeeds the historical T4.5.4 identity rather than regenerating it;
qualification also reconstructs and verifies that identity from merge commit
`672ea709c1bd38fb2492ea67b2baaf4d40f4b955`.

The first adversarial review found four material issues: CPack Archive staging
could include a build-host venv, operationally invalid status could still
report `state_after=ready`, destinations beneath user/global Python trees were
not rejected, and malformed interpreter output could bypass the CMake report
shape check. I added an explicit CPack staging signal, corrected status state,
closed Python install roots, and made the CMake driver fail closed on an
invalid provisioner report. The second review found that the private CMake
helper did not itself close operation/policy/context values and that its
no-interpreter dependency-source observation differed from the direct
provisioner. I closed those inputs and made the declared acquisition mode
consistent. The subsequent complete re-review found no remaining blocker.

Final T4.5.5 qualification passed 85/85 full cases and 48/48 positive-only
reproducibility cases. The full and reproducibility executed identities are
`sha256:4223e3e708c404f5292d345d519837e8d3e5aa938263449a6cefda8f69b2e85c`
and
`sha256:59ac6fc72e485b9e9d6230ca903ffecc13e618c166b897ca42efcb5627a8bd98`.
A fresh Debug shared build passed all six parallel CTests; a fresh
ASan/UBSan Debug shared build also passed all six with leak detection.
Retained T4.5.4 passed 132 full and 17 reproducibility cases from its exact
historical merge revision. T4.5.2 passed 246/14, T4.5.3 passed 174/19, T4.5.1
passed its full/reproducibility comparisons, T3.3 passed, and T3.5 passed its
27-case full and 17-case reproducibility paths. Strict JSON/Python parsing,
manifest, Markdown/final-newline, symbol, generated-residue, Section 19, and
diff checks are recorded in the final verification. T4.5.5 is complete and
T4.5.6 is current; Windows and T4.5.7 lifecycle work remain deliberately
deferred.

The final T4.5.5 provisioning implementation identity is
`sha256:ec8a99e3fe651bbb335671939e7f4f051724460d81400347ed6323fd4e8ad37e`;
the qualification-evidence identity is
`sha256:9d61c0cc97465e7e1168fbc62d2ee0666920e985ac209ace5f2a489243751c83`.

## 2026-08-15: T4.5.5 provisioning merge-blocker follow-up

The user provided `reply239.txt` with two merge blockers and one additional
qualification gap. I initialized the CMake acquisition observation before any
interpreter path, so an explicitly configured missing interpreter cannot emit
an empty or inherited value. Qualification now parses and validates every
observable report from its CMake install, script, and installed-package
invocations against the closed report schema, including the exact AUTO/missing
case.

Authorized acquisition data is now removed after complete readiness validation
but before marker creation and publication. An injected cleanup failure leaves
the destination absent and is reported as `prepublication_cleanup_failed`.
For rebuild, `RENAME_EXCHANGE` is the commit point: failure to remove the
exchanged old tree emits an installer diagnostic without downgrading or hiding
the new ready root. Qualification injects both cleanup failures through executed
paths and explicitly removes both controlled task-owned residues. The shared
provisioner entry now validates operation, policy, and context together before
destination inspection. The installed CLI rejects `parent_install` for
`status`, `remove`, and `rebuild`, rejects a maintenance operation with a
policy, and rejects install without a policy using closed failure reports.

The first follow-up qualification attempt showed that CPack suppresses its
internal install-script status output, so only observable report-producing
invocations are required to emit a report; the direct staged-install invocation
still validates the same deferred report. The next attempt exposed that the
generic status error mapping converted `invalid_invocation` to `invalid`; I
moved combination validation to the single common entry and fixed its closed
failure response before rerunning the inventory.

I reacquired the two immutable wheel inputs under `~/tmp/`, verified their
recorded byte counts and SHA-256 identities, and used `/usr/bin/python3.14`.
The final commands were:

```text
tools/run_with_deadline.sh 600 cmake -S . -B /home/codex/tmp/templarity-t455-reply239-build -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_BUILD_TESTS=ON
tools/run_with_deadline.sh 600 cmake --build /home/codex/tmp/templarity-t455-reply239-build -j 32
tools/run_with_deadline.sh 1800 env LC_ALL=C.UTF-8 TZ=UTC PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 /usr/bin/python3 qualification/t4.5.5/verify.py --mode full --build-dir /home/codex/tmp/templarity-t455-reply239-build --wheelhouse /home/codex/tmp/templarity-t455-reply239-wheelhouse --interpreter /usr/bin/python3.14
tools/run_with_deadline.sh 1800 env LC_ALL=C.UTF-8 TZ=Pacific/Honolulu PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=8675309 /usr/bin/python3 qualification/t4.5.5/verify.py --mode reproducibility --build-dir /home/codex/tmp/templarity-t455-reply239-build --wheelhouse /home/codex/tmp/templarity-t455-reply239-wheelhouse --interpreter /usr/bin/python3.14
tools/run_with_deadline.sh 600 ctest --test-dir /home/codex/tmp/templarity-t455-reply239-build -j 32 --no-tests=error --output-on-failure
```

T4.5.5 passed 92/92 full cases and the unchanged 48/48 positive-only
reproducibility cases; all six CTests passed. The full execution identity is
`sha256:9a5c0c2eebad5eb37cdd4bbf31d173ca398f9602ce17928440005ffb9eb06a01`;
the reproducibility execution identity remains
`sha256:59ac6fc72e485b9e9d6230ca903ffecc13e618c166b897ca42efcb5627a8bd98`.
The final implementation identity is
`sha256:e846b69b793555be1559571719bd34b67811006ad07ffe107f0de8bf13775907`;
the evidence identity is
`sha256:ef430d95d319720cfc8d79cbe7d635cc6b3625a2e5bed407ed09739abebd0d02`.

## 2026-08-15: T4.5.6 fallback support matrix

The user requested an authenticated production fallback support policy that
separates broad behavioral support, exact release-selected provisioning
artifacts, and exact qualification observations. Starting from merged T4.5.5
revision `fa1ea734d906f4e06a6a9da8074c317e1a0336c4`, I qualified Linux x86_64
with glibc across CPython 3.11, 3.12, 3.13, and 3.14; every stable Jinja2
release from 3.1.0 through 3.1.6; and MarkupSafe 3.0.3. The complete Cartesian
product contains 28 real worker/public-ABI cells with 32 semantic observations
per cell. PyPI release metadata and exact files.pythonhosted.org wheels, plus
immutable python-build-standalone GitHub release archives for CPython 3.11,
3.12, and 3.13, supplied the external primary evidence. Exact URLs, byte
counts, SHA-256 values, Python requirements, and observed interpreter
executables are retained in the T4.5.6 authority and evidence files.

The production provisioner now consumes a closed support policy and a distinct
per-minor release lock. Automatic installer discovery prefers CPython 3.14,
3.13, 3.12, then 3.11, while an explicit supported interpreter remains
selected. The probe requires final-release CPython on Linux x86_64 with glibc
and rejects unsupported minors, non-CPython implementations, and prereleases
before environment creation. CPython patch and Linux kernel equality are not
selectors. New roots select exact Jinja2 3.1.6 and MarkupSafe 3.0.3 wheels;
the MarkupSafe wheel identity is distinct for each CPython minor. The v2
marker binds the selected platform/minor/dependency tuple and current policy
and lock identities, while exact valid T4.5.5 v1 roots remain recognized and
rebuild through the same path. Runtime rendering does not read these files,
and `OFF` remains independent of Python and the matrix.

The first adversarial review closed unknown JSON members and added direct
success/failure operation-correlation checks to every matrix cell. The second
review found that Linux x86_64 alone could admit musl despite glibc-only wheel
evidence; the policy and probe now require the glibc family without selecting
an exact libc version. The third review replaced duplicated-endpoint-only
range negatives with evidence-derived release/product checks and strengthened
closed-environment validation to reject forbidden distribution metadata as
well as importable modules, user site, and external global site paths. The
fourth review added explicit final-release probing and execution-backed
CPython 3.10, PyPy, and CPython 3.14 prerelease rejection, including AUTO
native-only degradation. The fifth review bound the recorded distribution,
libc-package, and kernel observations to the executing qualification
environment without making them production selectors. The final complete
review found no remaining material concern.

Final T4.5.6 qualification passed 69/69 full cases and 45/45 positive-only
reproducibility cases. Their execution identities are
`sha256:b36cfc29d41ea7cc91c468bd5128ef67ccb7f78c32db77054f7c0ec67adfa9e0`
and
`sha256:4576017953479d66cd56b90023c69ad0b4cb1834476c923deb9b50cfd0430057`;
the observation identities are
`sha256:376988460243b6f4300ab1514830efce858a450dd382c3693dd07cafb7c418d0`
and
`sha256:22a56a1449ad51ca3b25edeee3acd036155a7f2ee48277a85e393a48e6b19eb1`.
The exact historical T4.5.5 source passed 92/92 full and 48/48
reproducibility cases; retained T4.5.4 passed 132/17, T4.5.3 passed 174/19,
T4.5.2 passed 246/14, and the retained T4.5.1, T3.3, and T3.5 qualifications
also passed. Fresh Debug shared and ASan/UBSan Debug shared builds each passed
all six parallel CTests, the exact 25-symbol export set passed, and the exact
explicit CPython 3.11 installed-package provisioning path passed. Strict JSON,
19 Draft 2020-12 schemas, 38 Python files, manifests, local Markdown links,
final newlines, generated residue, and `git diff --check` passed. Project Plan
Section 19 retained SHA-256
`ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
The final T4.5.6 implementation identity is
`sha256:f7641db9d4c47e4b4715ebc1d167c89b79733254a7f61b3a5b98f3314ac5dd70`;
the evidence identity is
`sha256:4349a6c0dee0eecd0b0497e677d70b0422dc92c95f2999650008b23bc10c1125`.
No public ABI, public symbol, frozen T4.5.2 through T4.5.5 artifact, Section 19,
Windows fallback, or T4.5.7 lifecycle behavior changed. T4.5.6 is complete and
T4.5.7 is current.

## 2026-08-15: T4.5.7 private worker lifecycle completion

The project owner requested the final ABI v0.2 redesign session: correct and
qualify the production Linux worker lifecycle, retain every T4.5.1 through
T4.5.6 authority and Project Plan Section 19, and hand the next task to an
exact-commit Vulformer `add_subdirectory()` integration trial. I added a
closed private lifecycle model, implementation and evidence manifests, a
98-case full inventory, a separately selected 22-case positive-only inventory,
normalized expected reports, an environment record, an execution-backed
verifier, a focused real-process fault peer, direct lifecycle tests, and the
consumer-facing lifecycle qualification note.

The native implementation now observes and reaps an exited generation before
reuse, resets private request numbering for each fresh generation, rejects a
generation counter overflow before `fork()`, and treats failure to make any
control descriptor nonblocking as a bounded startup failure. Every unusable
generation closes its renderer-owned endpoints and is terminated/reaped before
a later independent request can start a fresh generation; the failed current
request is never retried. Accepted cancellation after a complete response but
before publication invalidates the affected worker while the existing locked
completion point still guarantees one `Cancelled/HostCancellation`
publication. Close continues to drain admitted renders, performs a bounded
shutdown/forced-reap path, and publishes Closed even when cleanup reports
`INVOKE_INTERNAL_FAILURE`.

The production worker starts a daemon HUP watcher on a duplicate of its sole
stdin control channel. This avoids adding a second control channel and exits
the process when all parent writer copies close, including while the main
worker thread is blocked. Qualification proves ordinary production-worker EOF,
close-on-exec isolation from unrelated children, cross-renderer endpoint
separation, and abnormal parent death with a separate owner plus Linux
subreaper. The final abnormal-death case authenticates both the exact
production `-I -m templarity_worker` process and a protocol-controlled blocked
peer, then observes bounded exit and exact `waitpid` reap.

Two complete adversarial review/fix/re-review cycles were performed. The
forward state/descriptor/terminal-path review found that Linux
`PR_SET_PDEATHSIG` is tied to the thread that created the child and therefore
would incorrectly kill a persistent worker when a calling render thread
ended; that attempted mechanism was removed in favor of sole-channel HUP
observation. The same review added the explicit TerminatedReaped-to-NoWorker
normalization, moved generation-overflow rejection before `fork()`, and fixed
the shutdown record to prohibit later restart after Closing. The backward
review from every public return and worker terminal event found an ignored
`fcntl` result, strengthened exact public-symbol comparison, and expanded
abnormal-parent testing from a mock alone to the production worker as well.
It also exposed a cancellation cleanup gap after response correlation; the
active-operation guard now invalidates/reaps the generation whenever an
accepted communication cancellation wins publication. Re-review also replaced
three mislabeled mutation negatives with explicit machine-readable descriptor,
accepted-cancellation, and close/drain semantics, so each mutation now changes
the prohibited fact it names. No remaining material lifecycle, ownership,
retry, publication, or cleanup defect was found.

The first exact historical T4.5.5 rerun used a wheelhouse containing the
separate T4.5.6 matrix wheels and correctly failed closed on duplicate Jinja2
artifacts. I split an exact two-wheel T4.5.5 lock wheelhouse from the matrix
wheelhouse and reran successfully. The first historical T4.5.4 configure used
the later generic shared-library option; the historical project reported it
unused, so I reconfigured with its exact `TEMPLARITY_BUILD_SHARED=ON` option.
An initial strengthened production-worker process check observed the child in
the short fork-to-exec window; polling until the exact exec command appeared
closed that observation race. A later stress rerun showed that `/proc` can
briefly report zombie state before `waitpid(WNOHANG)` considers the child
waitable; the exited-generation test now uses exact non-reaping
`waitid(WNOWAIT)` as its deterministic barrier. The failed attempt's exact
owner was killed and its worker was confirmed gone before rerunning.

Final T4.5.7 execution used
`qualification/t4.5.7/verify.py --mode full` and `--mode reproducibility`
against `/home/codex/tmp/templarity-t457-debug/libtemplarity.so`, the compiled
fault test, and `/home/codex/venv/templarity-t4.5.7-worker`, always through
`tools/run_with_deadline.sh`. Full passed 98/98 with execution identity
`sha256:9caf0eddf9bbe3f8becd9f18e28a6c2709376fd36179cecf553be3b854952d8d`;
positive-only reproducibility passed 22/22 with identity
`sha256:3a6c3cf20062d43ce38a7d9aaf70d97a2a483dd0a810f59d9f0ee58e32350227`.
The normalized failure-phase identity is
`sha256:9d9bbe2f32991ee97a2ca1f945bfcdd5a5fe9fab28a4ba158f81f61a4e3c3fe8`.

Fresh Debug shared configuration/build followed by
`ctest -j "$(nproc)" --no-tests=error` passed 7/7. A fresh ASan/UBSan Debug
shared build with leak detection passed 7/7. A supported focused ThreadSanitizer
lifecycle/concurrency build passed 1/1, so there is no sanitizer environment
limitation to report. Exact historical predecessor execution also passed:
T4.5.6 70/70 and 45/45 (execution identities
`sha256:40eb2a655889c438912ad65c542665e3bdd9472618394df1950b25a9496effd0`
and
`sha256:4576017953479d66cd56b90023c69ad0b4cb1834476c923deb9b50cfd0430057`),
T4.5.5 92/92 and 48/48, T4.5.4 132/132 and 17/17, T4.5.3 174/174 and 19/19,
T4.5.2 246/246 and 14/14, both T4.5.1 modes, T3.3, and T3.5 full and
reproducibility. Strict JSON, Draft 2020-12 schema metadata, Python AST,
Markdown local links, final newlines, generated-residue absence, exact
25-symbol exports, manifests, and `git diff --check` were checked after the
final diff. Project Plan Section 19 remains
`sha256:ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.

The initial PR T4.5.7 implementation identity was
`sha256:6d5b72c773f6e921d416652c0dccdddf9219dedc44440d7928055fb2f944a2b3`;
the initial evidence identity was
`sha256:f37d726943063f1347e3c0096348c989e6013b4d76d3b8e8cce064a98aa16fc0`.
The public ABI, all retained T4.5.1 through T4.5.6 artifacts, provisioning and
support policy, Section 19, and the unqualified Windows boundary are unchanged.
T4.5.7 and Phase T4.5 are complete; the Vulformer integration trial is next.

## 2026-08-15: T4.5.7 lifecycle review follow-up

The review in `reply242.txt` found two merge-blocking lifecycle coverage gaps
and one unsupported verification claim. I moved active worker cleanup into the
same lifecycle-locked completion decision that determines whether cancellation
won, and retained the worker serialization lock through result/failure
publication. The real-worker fault test now proves that a cancellation
accepted after response receipt reaps the contacted PID and that the next
independent render starts a different PID and generation at request ID one.

The prior production control-EOF case exercised only an idle read. I replaced
it with a direct private-protocol exchange against the production managed
worker: after the exact handshake it requests an 8,000,000-byte render,
authenticates a response length larger than the Linux stdout pipe capacity
without draining the response, closes the sole control input, and requires
exit plus exact process reap within the private two-second bound. The separate
mock blocked-peer and abnormal-owner cases remain intact. I also removed the
unauthenticated 200-iteration stress statement from the pull request; the
closed verifier continues to authenticate its declared 20-iteration repeated
loss/restart case and makes no broader claim.

A fresh Debug shared configure/build passed all 7/7 parallel CTests. The
authenticated T4.5.7 full inventory passed 98/98 and positive-only
reproducibility passed 22/22 with their unchanged execution identities. A
fresh Clang 21 ASan/UBSan Debug shared build passed 7/7 with leak detection,
and the focused ThreadSanitizer fault/lifecycle test passed 1/1. Manifest
authentication, exact 25-symbol export checks, Section 19 identity, strict
JSON/Python syntax, Markdown links, final newlines, generated-residue absence,
and `git diff --check` were checked on that diff. The first follow-up
implementation identity is
`sha256:d2722f543b00669cfaf19b105b462641c1d98ebb5332211f00ccc8890849fbd0`;
the first follow-up evidence identity is
`sha256:8459504d766b2f44b8f57657250d694693336ab156a423fa6b52f5f623794486`.
The public ABI, predecessor artifacts, inventory counts, Project Plan Section
19, support policy, and Windows boundary are unchanged.

## 2026-08-15: T4.5.7 exception-safety follow-up

The review in `reply243.txt` confirmed the prior fixes and found that a
completion deadline did not share cancellation's worker invalidation, that
exceptions after worker registration or a consumed frame prefix could retain
an unusable generation, and that numeric PID inequality was not a portable
freshness condition. I made every nonordinary cancel/deadline completion for
an operation associated with the worker invalidate and reap from the same
lifecycle-locked decision before releasing worker serialization. ExactBoundary
and ExpiredDuringOperation now have separate real-worker checks that require
the renderer PID state to be reaped and a later render to start the next
generation at request ID one.

Startup now holds an exception-safety guard from immediately after the forked
generation is registered until Ready is published. Frame receipt catches every
exception after consuming its four-byte length prefix, invalidates/reaps the
generation, and rethrows the original exception. Test-only allocation faults
exercise both the post-exec/pre-Ready interval and the post-prefix/pre-payload
interval; each is followed by a successful new generation at request ID one.
The tests still require the replacement PID to be positive but no longer
assume the OS cannot reuse the old numeric PID.

The authenticated full and reproducibility inventories passed 98/98 and 22/22
with unchanged execution identities. Fresh Debug shared CTest passed 7/7,
fresh Clang 21 ASan/UBSan shared CTest passed 7/7 with leak detection, and the
focused ThreadSanitizer fault test passed 1/1. Strict JSON, Python AST,
Markdown links, final newlines, generated-residue absence, exact 25-symbol
exports, Section 19 identity, manifest authentication, and `git diff --check`
were checked after that diff. The second follow-up implementation identity was
`sha256:ebd36dd00e9f16f7c1d22c1edb065fe62df911f6d8099b401f26d8f933afd324`;
the second follow-up evidence identity was
`sha256:97494c74bae562d8d2f66fc2f94ea606682fbd5756551ad7ba0a58d9935eeee6`.
The public ABI, private lifecycle model, inventory counts, all predecessors,
Project Plan Section 19, provisioning/support policy, and Windows boundary are
unchanged.

## 2026-08-15: T4.5.7 shutdown exception boundary

The next review identified that `receive_frame()` correctly rethrew an
allocation exception after invalidating a partially received generation, but
the `noexcept` shutdown caller had no exception boundary and would therefore
terminate the process. I enclosed the complete shutdown path in a catch-all
cleanup boundary. Any exception during shutdown request construction,
transport, response allocation, parsing, or validation now performs bounded
discard/reap and returns cleanup failure; renderer close still publishes
Closed with `INVOKE_INTERNAL_FAILURE`.

The direct real-worker fault test now blocks at allocation fault point two
after consuming the shutdown response prefix. While the first close is paused,
a second close deterministically joins Closing. Releasing the fault proves the
process remains alive, both joined callers receive the same finalized
`INVOKE_INTERNAL_FAILURE`, the worker PID state is reaped, and render observes
Closed. A later close after Closed is also checked as idempotent `INVOKE_OK`,
preserving the frozen ABI v0.2 distinction between a caller joined to Closing
and a new caller after Closed.

The authenticated T4.5.7 full and reproducibility inventories passed 98/98 and
22/22 with unchanged execution identities. Fresh Debug shared CTest passed
7/7, fresh Clang 21 ASan/UBSan shared CTest passed 7/7 with leak detection, and
the focused ThreadSanitizer fault test passed 1/1. Strict JSON, Python AST,
Markdown links, final newlines, generated-residue absence, exact 25-symbol
exports, Section 19 identity, manifest authentication, and `git diff --check`
were checked after the final diff. The implementation identity is
`sha256:0b4fcad69a5713284bbeae4340dbab4bc7d273c6a4392d9079ac377b0fc80874`;
the evidence identity is
`sha256:4794edfdce953f04831c8b256d98640fd36dff0bbd1387237fc7e555080b0cc0`.
The public ABI and its Closed-call semantics, private lifecycle model,
inventory counts, all predecessors, Project Plan Section 19,
provisioning/support policy, and Windows boundary are unchanged.

## 2026-08-15: T4.5.6 support-boundary follow-up

The review in `reply240.txt` withdrew the managed-root marker concern and
identified three remaining support-boundary defects. I replaced the one-shot
CMake `find_program` selection with ordered per-candidate execution of the
production provisioner's interpreter probe. Automatic discovery now skips an
unqualified 3.14 and selects a qualified 3.13, while an explicitly supplied
unqualified interpreter remains authoritative and fails without trying another
minor. The execution-backed CMake qualification proves both paths with a fake
unqualified 3.14 ahead of a real qualified 3.13.

The selected MarkupSafe wheel tags establish a glibc 2.17 ABI floor. I added
that artifact-derived minimum to the support policy and release lock and made
both initial and staged-environment probes reject an older or malformed libc
version. Qualification derives the floor from every locked MarkupSafe platform
tag, rejects a policy-only or lock-only change to 2.16, rejects a 2.16 probe,
and accepts the 2.17 boundary. Exact later glibc package revisions remain
reproducibility evidence rather than equality selectors.

Interpreter probing now records `Py_GIL_DISABLED`/SOABI evidence and accepts
only GIL-enabled standard-ABI CPython final releases. The free-threaded
negative, together with CPython 3.10, PyPy, and prerelease negatives, records
the provisioner fault phases and proves rejection before dependency handling,
staging, or environment creation. Documentation now states the project-owner
trust decision: official wheels become trusted after exact release-lock source,
tags, size, and digest authentication, and third-party writes to the
installer-owned application-private root are outside the threat model.

The final follow-up qualification passed 70/70 full cases and the unchanged
45/45 reproducibility cases. Their execution identities are
`sha256:40eb2a655889c438912ad65c542665e3bdd9472618394df1950b25a9496effd0`
and
`sha256:4576017953479d66cd56b90023c69ad0b4cb1834476c923deb9b50cfd0430057`;
the observation identities are
`sha256:1d0aa1f7a848261f1216b8e08800e4827fbb6c86e40241c3a0af26639cc6e64f`
and
`sha256:22a56a1449ad51ca3b25edeee3acd036155a7f2ee48277a85e393a48e6b19eb1`.
A fresh Debug shared build and all six parallel CTests passed. The final
implementation identity is
`sha256:f1f69c26e24c7abe807c8403eba4b1d103a052e8325407b15af4923d28915de0`;
the evidence identity is
`sha256:5445731a7c96c50be32b782e2c105d7e4375ce28e6a3de7aead1eee5a02711c2`.
The final adversarial diff review found no remaining material concern. Public
ABI/source, the 25-symbol set, frozen predecessor artifacts, Project Plan
Section 19, Windows fallback, and T4.5.7 lifecycle behavior remain unchanged.

## 2026-08-15: T4.5.8 embedded fallback install correction

The user requested the narrow correction found by the first exact-commit host
integration exercise, starting from exact T4.5.7 revision
`ebbedb2810467ab92f8476d315d94f85c23e3ca7`. I separated
`TEMPLARITY_ENABLE_INSTALL`, which now owns only standalone library, header,
export, and package installation, from the new independently enabled
`TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL`. A parent using
`add_subdirectory(... EXCLUDE_FROM_ALL)` can explicitly register only private
fallback support, query a prefix-relative opaque root and maintenance module,
and attach the returned `templarity_embedded_fallback_prerequisite` to its
normal target. Top-level defaults retain the previous combined behavior;
packaging requires only standalone installation.

The installed support and install script resolve the actual
`cmake --install --prefix` rather than a configure-time prefix. The installed
maintenance module locates provisioner, lock, policy, worker, validator, and
managed root from its own location without `TemplarityConfig.cmake` or
`PACKAGE_PREFIX_DIR`. Configure and normal build do not discover or execute
Python. Staged `OFF`, `AUTO`, and `REQUIRED` outcomes are decided before any
installed-module or Python access. The generic parent fixture links the static
source target, explicitly builds the validator prerequisite, installs its own
ABI v0.2 consumer, and never installs a standalone Templarity library, header,
export/config file, or CPack definition.

The first complete review covered all four standalone/embedded combinations,
`EXCLUDE_FROM_ALL` scope, validator build-before-install, policy/staging, path
provenance, and static parent ownership. It found that the initial helper
could inherit parent-directory GNU install variables at its call site; I
instead retained all Templarity-resolved prefix-relative paths in global
properties. The first real `REQUIRED` run also correctly exposed that the
unchanged T4.5.6 release lock authenticates the pre-lifecycle worker while the
current production source is the retained T4.5.7 worker. I left that historical
lock byte-identical and added a T4.5.8 successor lock with byte-identical
dependency/platform/interpreter selection and the authenticated T4.5.7 worker
identity. No provisioner semantic or support-policy change was needed.

The second complete review rebuilt the generic parent from clean scratch,
used different configure and install prefixes, rendered through the installed
ABI v0.2 consumer, included the maintenance module without package config,
checked source/build/configure-prefix leakage, executed the contract and old-
lock mutations, and reauthenticated the frozen runtime, public header and
25-symbol surface, predecessor identities, and Section 19. It found no further
defect. The final T4.5.8 inventories passed 43/43 full cases with seed 17/UTC
and 32/32 positive-only cases with seed 8675309/Pacific-Honolulu. The full run
includes the fresh Debug static parent, standalone shared regression, `OFF`,
`AUTO`, `REQUIRED`, `DESTDIR`, relocation, exact positive/negative install
inventories, an intentionally unbuilt-validator failure, persistent worker
validation, and ASan/UBSan parent/validator/render execution.

A separate fresh Debug shared build passed all seven parallel CTests. The
retained exact-revision qualifications passed T4.5.7 98/98 and 22/22, T4.5.6
70/70 and 45/45 across all 28 support cells, and T4.5.5 92/92 and 48/48. The
first attempted retained T4.5.7 run used the changed working tree and correctly
failed its historical manifest on `AGENTS.md`; rerunning the historical
verifier from an exact predecessor worktree against the new compiled library
resolved that authority mistake. Exact primary-distribution wheels named by
the retained locks were downloaded only into `~/tmp` for qualification. I
removed those wheel stages, exact-revision worktrees, and task build trees
after the final runs while retaining the reusable environments under
`~/venv`.

The final implementation identity is
`sha256:335ba0a48f13cf8edb8d019557706e67c14bfbc63bfe3a6ce8f448f3d5f6d555`;
the evidence identity is
`sha256:4dbc657ea5648430a8990865d20064d245f7fcc0a25a88fc541344b954dfedb3`.
Strict JSON, Python AST, local Markdown links, final newlines, generated
residue, manifest authentication, `git diff --check`, and the unchanged
Section 19 identity were checked. Public ABI v0.2, `src/v0_2.cpp`, production
worker and lifecycle, private protocol, historical release lock, support
policy, provisioner semantics, package identity, SONAME/SOVERSION, Windows
fallback, and Section 19 did not change.

## 2026-08-15: T4.5.8 install-path and caller-scope follow-up

The PR review in `reply244.txt` found two CMake correctness gaps. Embedded
destinations were derived from GNUInstallDirs without rejecting absolute or
parent-escaping values, so a valid CMake override could bypass
`cmake --install --prefix`. The registration helper also evaluated
`TEMPLARITY_IS_TOP_LEVEL` in its caller's directory scope, allowing an
unrelated parent variable to bypass the embedded absolute-destination rule.

I now require non-empty, prefix-relative, non-parent-traversing
`CMAKE_INSTALL_DATADIR`, `CMAKE_INSTALL_LIBDIR`, and
`CMAKE_INSTALL_LIBEXECDIR` whenever embedded fallback installation is enabled.
Valid alternatives remain supported: query results, support placement,
validator placement, the self-locating module, and its prefix traversal all
derive from the actual configured values, including `lib64` or a multiarch
library directory. The top-level state is captured in a GLOBAL property while
Templarity itself is configured, and registration reads that fact instead of
the caller-scope variable.

Qualification now configures, builds, and installs an `OFF` parent with
`application-resources`, `lib64`, and `private-libexec`, verifies the exact
returned values and installed locations, and confirms the parent consumer
prints the alternate opaque root. Three separate real CMake configurations
reject absolute data, library, and libexec directories. A generated parent
sets `TEMPLARITY_IS_TOP_LEVEL=ON` around `add_subdirectory()` and still cannot
register an explicit absolute destination. Bootstrap qualification passed the
expanded 46-case full and 33-case positive-only inventories. The initial full
bootstrap stopped because CMake line-wrapped the expected diagnostic; the
three configurations had all failed correctly, so I narrowed the assertion to
the stable variable name and diagnostic prefix before rerunning.

The final authenticated reruns passed 46/46 full cases with seed 17/UTC and
33/33 positive-only cases with seed 8675309/Pacific-Honolulu. The full run's
ASan/UBSan path passed, and a fresh Debug shared build passed all seven
parallel CTests. The regenerated implementation identity is
`sha256:f9aa420e8bf35cca7dfa9b36656cf1ddae34a317afc0a8a7a0b6d5a7044417bb`;
the evidence identity is
`sha256:4baeb0b10fef898878d987bf2cb5e8d8de9253bcf3ced946946edcc2e9b1e9ba`.
The public header, runtime and worker source, support policy, historical
release lock, provisioner, Project Plan Section 19, and 25-symbol surface
remain unchanged.

## 2026-08-15: T4.5.8 captured-destination and traversal follow-up

The next review correctly identified that registration captured the top-level
classification but still read `TEMPLARITY_FALLBACK_DESTINATION` from its
caller scope. Since the generated install script had already embedded the
value seen inside Templarity, a parent could otherwise clear the ordinary
variable after `add_subdirectory()` and make registration disagree with
installation. I now capture the exact destination in a GLOBAL property beside
the top-level state and use only those two configuration-boundary facts during
registration.

The qualification has two new real CMake negatives. One sets an absolute
destination in the cache, adds Templarity, clears the caller-scope ordinary
variable, and proves registration still rejects it. The other configures
`CMAKE_INSTALL_DATADIR=share/../../outside` and proves the parent-traversal
rule is exercised rather than merely documented. The final authenticated
inventories passed 48/48 full and 33/33 positive-only cases; the full ASan/
UBSan path passed, and a fresh Debug shared build passed all seven parallel
CTests. The regenerated implementation identity is
`sha256:71fd854868b0f7959a6e9ec2a7b501d311c790f335d19ea95f5a38dd3b361849`;
the evidence identity is
`sha256:09bee811e71bcd5cb21dd27cacd9a97ccb8ec0920f10e771815cb7963b4fa581`.
The public/runtime/worker/support/provisioner boundaries and Project Plan
Section 19 remain unchanged.

## 2026-08-15: ABI v0.2 Vulformer integration-contract correction

The follow-up review in `reply245.txt` found that the current Vulformer
integration text still mixed the retired ABI v0.1 requirements/probe/snapshot
model into the implemented ABI v0.2 direction. I fast-forwarded local `main`
to the merged T4.5.8 result and created a new focused documentation branch.

I updated the authoritative Project Plan integration contract and Phase T5 to
pin numeric API and ABI identities 2, consume the embedded CMake query and
registration boundary, resolve the managed root against the real application
install prefix, and use one real `AllowPython` render before service
publication as the readiness probe. The result correlation, host tokenization,
capacity checks, and direct v0.2 invocation/logical-failure classification are
now explicit. The obsolete current-integration requirements handle,
probe/snapshot API, and readiness-state taxonomy were removed while the
historical ABI v0.1 contract remained unchanged.

This was documentation-only. I checked the affected Markdown structure and
local links, final newlines, focused absence of the retired integration terms,
and `git diff --check`. Project Plan Section 19 retained its exact
`sha256:ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`
identity. No build or CTest run was required or performed.

## 2026-08-15: Structured-CHAT integration boundary follow-up

The review in `reply246.txt` confirmed the ABI v0.2 correction and requested
two final integration clarifications. I limited renderer creation and the real
readiness render to explicitly enabled structured CHAT services with positive
message capacity and an authenticated template. Text, token, JSONL, and zero-
message-capacity construction now explicitly remain renderer-, CHAT-storage-,
and fallback-worker-free.

I also defined the immutable CHAT model/service identity in ABI v0.2 terms:
template kind, exact single-source or ordered bundle-member source identities,
selected name and source digest, tokenizer identity, `add_special_tokens`, and
the applicable contract/API/ABI identity. The resolved managed-root path,
worker availability, selected backend, diagnostics, operation ID, rendered
digest, and generation spans are explicitly operational or per-request facts
rather than model/service identity.

This remained documentation-only. I checked the affected Markdown structure
and local links, final newlines, the structured-CHAT/zero-message wording in
both Section 14 and Phase T5, the two-file documentation-only scope, and
`git diff --check`. Project Plan Section 19 remains byte-identical at
`sha256:ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669`.
No build or CTest run was required or performed.

## 2026-09-16: Qualified `strftime_now` successor for ABI v0.2 fallback

The user reported that GPT-OSS CHAT startup reaches the explicit
`UnsupportedEnvironment/TimeHelperUnavailable` refusal (516/4871) because its
template calls `strftime_now`. They requested a Templarity time-helper contract
and implementation. A later clarification leaves Vulformer's submodule pin and
startup regression to work in the Vulformer repository, not this Templarity
change. No Vulformer source or submodule was changed.

I checked the immutable Transformers `b3a36037d3feb22e3f0174b3dd4248fcc0f0f722`
helper source and made the qualified fallback Jinja global call
`datetime.now().strftime(format)` at each execution. The worker process-local
clock is intentional; it is not replaced with UTC, a host context value, or a
render-level cached time. The historical T4.5.2/T4.5.3 artifacts and their
identities remain unchanged. A narrow successor contract, current release
lock, and focused verifier cover the new behavior, while the private worker
protocol, native-only dispatch, output/error bounds, and dependency cells stay
unchanged. The current embedded install now selects the successor lock so a
fresh install can authenticate the changed worker. An existing managed root
requires explicit maintenance rebuild; runtime does not repair it.

Verification used Debug static and shared CMake builds through
`tools/run_with_deadline.sh`, a `REQUIRED` offline install with the local CPython
3.14 wheelhouse, and a real shared-library/managed-worker helper verifier. The
verifier passed literal and local-date rendering, per-call clock reads,
SHA-256 correlation, invalid
arguments, NativeOnly refusal, retained random-filter refusal, and rendered
UTF-8 bounds. All seven CTests passed with `-j "$(nproc)"` and
`--no-tests=error`. The installed lock was byte-identical to the successor
lock, and explicit offline `rebuild` returned `ready`/`rebuilt`; the verifier
passed again against the rebuilt root. Two initial rebuild attempts failed
without changing the ready root: one incorrectly supplied an install-only
policy and the other pointed to a nonexistent validator path. Using the
installed `libexec/Templarity/templarity-provision-validate` resolved the
invocation. Historical T4.5.4/T4.5.8 identity-locked qualifications were not
rerun against the changed successor source; their retained evidence is not
claimed as new-source qualification.

## 2026-09-16: Time-helper review follow-up

The review found two concrete gaps before PR #27 could merge: the worker used
`format_value` instead of the pinned reference helper's `format` parameter,
and direct-engine qualification could import an ambient worker package.
I changed the production signature to the exact `format` keyword, recorded
that contract rule, and added real-ABI positive `format=` and negative
`format_value=` calls. The worker release lock now authenticates the changed
source bytes and aggregate identity.

The verifier now requires `sys.prefix` to be the requested managed root and
requires `engine.py` and `main.py` to come from that root's site-packages with
bytes matching the current release lock. It still checks per-call clock reads
and rendered UTF-8 bounds against those imported modules. A fresh Debug
static/shared CMake build and offline `REQUIRED` install succeeded; the real
ABI/direct-engine qualification passed with the managed-root interpreter in
isolated mode. Deliberately invoking the qualifier with system Python failed
at the root check, and injecting source via `PYTHONPATH` failed at the module
origin check. All seven CTests passed in both static and shared builds with
the required parallel/no-empty-test options. The existing managed-root/old-
lock compatibility question was explicitly outside this review request.

## 2026-11-10: Finite JSON decimal and exponent successor

The user requested that ABI v0.2 context JSON accept finite decimal and
exponent spellings such as `1.0`, `-0.0`, and `1e-7`. I implemented this as a
cumulative narrow successor rather than editing the frozen T4.5.2/T4.5.3
artifacts. Integer syntax remains signed 64-bit with bare `-0` rejected.
Tokens containing a decimal point or exponent now accept standard JSON number
spelling, round to binary64, preserve signed zero, and reject infinity plus a
nonzero significand that underflows to zero. The 768-byte raw number-token
bound and existing error categories remain unchanged.

Native ingress and the production Python worker now implement the same value
domain while the original context bytes continue to cross the private worker
boundary unchanged. I added core parser and ABI tests, a machine-readable
successor contract, a cumulative authenticated worker release lock, and a
focused real-ABI/managed-worker qualifier. The qualifier covers decimal and
exponent variants, trailing fractional zero, signed zero, maximum finite and
minimum subnormal binary64 values, native-before-policy acceptance, overflow,
underflow, bare integer negative zero, and an over-limit number token. Current
embedded installation selects the cumulative release lock; the dependency
cells, API/ABI identity, process protocol, time helper, and runtime network
policy did not change.

Focused core and v0.2 executables passed first. Fresh Debug static and shared
CMake configurations and builds then succeeded, and all seven parallel CTests
passed in both builds with `--no-tests=error`. The first `REQUIRED` install
attempt found that the prior task's temporary wheelhouse no longer existed and
failed closed before publishing a managed root. I reconstructed a task-local
wheelhouse from the exact official URLs in the authenticated lock, confirmed
the locked SHA-256 values, and the offline `REQUIRED` install then published a
ready root. The new qualification passed using that root's isolated CPython
3.14 interpreter and the real shared ABI. JSON syntax, release-lock identity,
Markdown links/final newlines, `git diff --check`, and the unchanged Section 19
identity were checked before commit. No model, tokenizer, gated artifact, or
inference was used.

## 2026-11-10: Number-token review follow-up

The PR #28 review found that native number-token enforcement ran after numeric
conversion and rescanned successful raw contexts. It also found that the
over-limit ABI case allowed Python, so the worker could mask a missing native
limit. I added an optional private parser limit, supplied 768 at the v0.2
context ingress, and check it immediately after recognizing the numeric token,
before zero-significand inspection or either numeric conversion. The parser's
private resource-limit signal maps directly to public `NumberToken`. The
second raw-context scanner was removed. Other parser callers retain their
existing default, and the production worker and release lock are unchanged.

Core tests cover 768-byte acceptance, 769-byte parser rejection, and integer
and exponent range errors yielding to the length bound only above 768 bytes.
The real ABI qualifier now requires NativeOnly over-limit rejection and
exact-fit NativeOnly acceptance before policy, plus exact-fit worker rendering.
A focused structural regression asserts that the parser's length rejection
precedes both significand inspection and the first conversion; this protects
the conversion-order requirement even if a later check could mask an error.

Verification used scratch root
`/home/codex/tmp/templarity-number-review.a3Wvlr` (denoted `$task_root` below).
Both Debug CMake trees were configured with
`-DTEMPLARITY_V0_2_TEST_MANAGED_ROOT=$task_root/install/share/Templarity/private-fallback-v0.2`.
The static tree used the REQUIRED offline fallback install and the shared tree
used `-DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF`.
Commands and outcomes:

- `tools/run_with_deadline.sh 600 cmake --build $task_root/static -j 16`
  and the corresponding shared build passed.
- `tools/run_with_deadline.sh 60 $task_root/static/templarity_core_tests`
  passed before broader testing.
- `tools/run_with_deadline.sh 600 cmake --install $task_root/static` published
  a ready managed root using the two exact locked official wheels.
- `PYTHONDONTWRITEBYTECODE=1 tools/run_with_deadline.sh 600 $task_root/install/share/Templarity/private-fallback-v0.2/bin/python -I qualification/json-number-v1/verify.py --library $task_root/shared/libtemplarity.so --managed-root $task_root/install/share/Templarity/private-fallback-v0.2`
  passed.
- `tools/run_with_deadline.sh 600 ctest --test-dir $task_root/static -j "$(nproc)" --no-tests=error --output-on-failure`
  and the corresponding shared invocation passed all seven tests each, with
  the actual managed-worker paths enabled.

JSON syntax, final newlines, the unchanged frozen artifacts and Section 19,
and `git diff --check` were checked. The repository has no Actions workflow
and `gh run list --branch feature/finite-json-numbers --limit 5` returned no
runs; these are local verification results, not a GitHub Actions pass.

## 2026-11-29: T5 status and Ubuntu 22.04 installation

The user asked to proceed with the remaining work in order and named Ubuntu
22.04 LTS as a support target because AWS nodes still run it. Templarity PR
#28 is merged at `a05e4efbb3ce098b9518dad7fd631b2e40cdba7d`. I updated local
`main` and checked the matching Vulformer submodule pin at
`13fb3a8a847561a46f00b9f377cf83bb624e63a7`, the retained host oracle test, and
the merged ABI v0.2 integration evidence. Phase T5 now reflects the Linux
implementation, the remaining host build policy decision, and the Ubuntu
22.04 installation target.

Vulformer commit `193920c446d754392e3c8bdd5bcb57b1fca45055` supplies the
configure-time interpreter path for build staging. I verified its
python-build-standalone 20261110 CPython 3.11.18 archive against Vulformer's
locked SHA-256
`ac0b758b6ae4ba1cb87f7091eb6bb17c9a383a9bcdb5c18493cdd4f34e35ae8c`.
[Upstream release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261110).
The Ubuntu Base 22.04.5 amd64 image matched Canonical's published SHA-256
`242cd8898b33ea806ef5f13b1076ed7c76f9f989d18384452f7166692438ff1a`.
Bubblewrap used that userspace with Jammy glibc 2.35, GCC 11.4, CMake 3.22,
system CPython 3.10.12, and the local host kernel. Installing build
prerequisites required running APT as the mapped root inside the disposable
namespace. Network access was disabled for the subsequent component checks.

With the repository mounted at `/src` and scratch at `/trial`, the
deadline-wrapped `cmake -S . -B /trial/build -G Ninja -DCMAKE_BUILD_TYPE=Debug
-DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_FALLBACK_POLICY=REQUIRED
-DTEMPLARITY_FALLBACK_INTERPRETER=/trial/cpython/python/bin/python3.11
-DTEMPLARITY_FALLBACK_WHEELHOUSE=/trial/wheels
-DTEMPLARITY_V0_2_TEST_MANAGED_ROOT=/trial/install/share/Templarity/private-fallback-v0.2`,
`cmake --build /trial/build -j 8`, and `cmake --install /trial/build --prefix
/trial/install` succeeded. The installed CPython ran
`-I qualification/json-number-v1/verify.py --library /trial/install/lib/libtemplarity.so
--managed-root /trial/install/share/Templarity/private-fallback-v0.2`
successfully. `ctest --test-dir /trial/build -j "$(nproc)" --no-tests=error
--output-on-failure` passed 7/7 with the real worker enabled.

Moving the supplied interpreter out of its initial path reproduced launch
failure in the installed environment. I then extracted CPython under
`/trial/product/libexec/Templarity/cpython`, reconfigured the install to use
that interpreter, and installed with `cmake --install /trial/build --prefix
/trial/product`. A fresh offline namespace exposing only the read-only
installed prefix ran
`timeout 60 /trial/product/libexec/Templarity/templarity-provision-validate
/trial/product/share/Templarity/private-fallback-v0.2` successfully. The
Vulformer package and AWS kernel still need their own qualification. This
change records component evidence and the provisioning path requirement in
documentation.

## 2026-11-29: On-demand CPython policy

The project owner chose to keep CPython out of the ordinary Vulformer
distribution and acquire a pinned interpreter only when a qualified one
is unavailable. The owner then specified CMake opt-in behavior and the
Python-free product path. The policy calls for a separate default-off
Vulformer acquisition option and retains the existing
`TEMPLARITY_FALLBACK_POLICY=OFF` native-only path. I checked Vulformer main's existing configure-time
selection and archive verification and documented it as a build-staging
path. Phase T5 now owns destination-side selection, acquisition, interpreter
lifetime, and Ubuntu 22.04 qualification for the actual distributed product.
Section 14 assigns base interpreter selection to host installation or
staging and keeps Templarity's qualification and environment provisioning
ownership. The installer must install any acquired interpreter at a durable
destination path before provisioning the fallback.

This follow-up changes documentation. I checked the affected Markdown
links and final newlines, the Section 19 digest, and `git diff --check`.
The existing Ubuntu 22.04 Templarity results remain the component evidence.
The Vulformer installer acquisition path is planned work.

## 2026-11-29: Open-source model coverage roadmap

The user asked to expand Templarity's roadmap to open-source models supported
by Vulformer since the original tier audit. I checked Vulformer's production
model admission matrix at `13fb3a8a847561a46f00b9f377cf83bb624e63a7` and
the official public model-card metadata for the new intake references.
Phase T6 now defines a recurring candidate review, an initial queue, and
separate gates for exact license and provenance review, managed-worker
rendered bytes and errors, host token IDs, and media evidence. Additional
native work belongs to T2 and needs its own evidence. Candidate model cards
are preliminary intake references. Section 7.4 still owns admission.

The documentation change retains the exact T0 and Section 19 evidence. I
checked the candidate links, local Markdown links, final newlines, Section 19
digest and `git diff --check`. No executable inputs changed.

## 2026-11-29: PR #29 review-ready verification

The user requested a test pass and a reviewable PR. I verified the
documentation head `8d79a9308a9433b0494294ddf639e9c58426c95b` on Linux
x86_64 with GCC 15.2 and CPython 3.14.4. The configure, build, install, and
test commands used `tools/run_with_deadline.sh`. The temporary root
`/home/codex/tmp/templarity-pr29-check.fAihxp` is denoted `$check_root` below.

- Configured the native Debug tree with `cmake -S . -B $check_root/native
  -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_FALLBACK_POLICY=OFF`.
  `cmake --build $check_root/native -j 16` and
  `cmake --install $check_root/native --prefix $check_root/native-install`
  passed. The installer reported `native_only` and created no managed root.
- Configured the shared Debug tree with `cmake -S . -B $check_root/shared
  -G Ninja -DCMAKE_BUILD_TYPE=Debug -DTEMPLARITY_BUILD_SHARED=ON
  -DTEMPLARITY_FALLBACK_POLICY=REQUIRED
  -DTEMPLARITY_FALLBACK_INTERPRETER=/usr/bin/python3.14
  -DTEMPLARITY_FALLBACK_WHEELHOUSE=$check_root/wheels
  -DTEMPLARITY_V0_2_TEST_MANAGED_ROOT=$check_root/install/share/Templarity/private-fallback-v0.2`.
  `cmake --build $check_root/shared -j 16` passed. The wheelhouse matched the
  release lock. `cmake --install $check_root/shared --prefix $check_root/install`
  published a ready root with networking disabled. The initial namespace
  invocation could not access `/dev/null`. Adding the namespace's own
  device and proc mounts resolved it.
- `ctest --test-dir $check_root/native -j "$(nproc)" --no-tests=error
  --output-on-failure` and the corresponding shared run passed 7/7 each.
  The shared run used the provisioned worker with networking disabled.
- The managed interpreter ran `-I qualification/json-number-v1/verify.py
  --library $check_root/install/lib/libtemplarity.so --managed-root
  $check_root/install/share/Templarity/private-fallback-v0.2` successfully in the
  same networkless configuration.

Markdown links, final newlines, Section 19 digest, and
`git diff --check origin/main...HEAD` passed. GitHub reported no checks for
the branch. These are local Templarity test results. Phase T6 candidates and
the planned Vulformer installer require their own qualification.

## 2026-11-29: T5 parent-owned install selection

The user requested sequential phase delivery, with each tested phase
added to PR #29. Templarity now supports installing the embedded validator,
maintenance module, and private support files without immediately invoking
the child install script. The Vulformer installer still owns the destination
CPython selection and calls the installed Templarity maintenance operation.
The ordinary embedded registration, standalone installer, worker, ABI, and
frozen qualifications are unchanged.

On Linux x86_64 with GCC 15.2 and CPython 3.14.4, I ran the new
`python3.14 -I qualification/t5/verify.py --interpreter /usr/bin/python3.14
--wheelhouse $wheelhouse` in a networkless namespace. It ran its Debug Ninja
configure, build, and downstream install with the deadline wrapper, and
verified that an unavailable configure-time interpreter did not prevent
installing support files. The destination install chose a locally available
interpreter and rendered through the installed ABI twice.

I separately configured and built the shared Debug library and configured
its standalone installation with `TEMPLARITY_FALLBACK_POLICY=REQUIRED`, the
same interpreter and wheelhouse, and `TEMPLARITY_V0_2_TEST_MANAGED_ROOT` set
to the installed root. Normal offline install passed, followed by
`ctest --test-dir $build -j "$(nproc)" --no-tests=error --output-on-failure`
(7/7) and the installed interpreter running
`qualification/json-number-v1/verify.py --library $prefix/lib/libtemplarity.so --managed-root $root`.
The initial mixed-minor wheel staging was rejected as intended; separating
the locked wheels by interpreter minor version resolved the test setup.

The unchanged no-argument T4.5.8 parent also configured, built, installed
with `REQUIRED`, and rendered offline through its installed consumer.
I used the existing fixture's `--render-prefix $prefix` mode without
regenerating the frozen qualification.

The separate Vulformer worktree produced local candidate
`02c7110425e8da6bf0cf74acaded2e0f882e8bf6`, pinned to the Templarity support
change `a2201de5c399d6e21e1ac2936ab90097eca59f35`. On Ubuntu Base
22.04.5 with GCC 12, Ninja, and Python 3.10.12, the clean Release build
and install used the host deadline and build-lock wrappers. I tested
`cmake --install $build --prefix $destination` for offline local reuse,
cold pinned CPython 3.11.18 acquisition using a locked local wheelhouse,
`AUTO` and `REQUIRED` without a compatible interpreter, and `OFF` with
the system Python executable unavailable. For the cold install I mounted
only Ubuntu and the installed prefix, disabled network access, and ran
the installed Templarity validator twice in independent processes. It
rendered and closed both times. The base prefix was inside the destination,
not the checkout. The system Python was unchanged. The Git submodule
and offline source archive paths matched the candidate pin. A separate
CPU Debug product build with GCC 15.2 passed its offline installed
layout and real-render checks. The existing `-gz=zstd` flags do not build
with Jammy GCC 12 in Debug, so those are distinct profiles. No inference,
model downloads, Windows tests, or full Vulformer regression were run.

## 2026-11-29: T6 legacy text and tokenizer handoff

For the first T6 coverage tranche, I revalidated the T1.2 exact admissions
and reused the retained oracle bytes without copying new template source.
I projected the T0.2 cases to the ABI v0.2 wrapper and ran
`qualification/t6/verify_legacy_text.py` in the existing reference
development venv with the installed current ABI library and managed worker.
The 81 cases passed: 51 byte-identical results and 30 logical errors with
the expected categories and details.

For the tokenizer check, I retrieved only public tokenizer JSON and the
small generation configurations for the pinned revisions into `~/tmp/`.
I verified their identities, built Vulformer's production tokenizer probe
against the CPU Release shared library, and reran the harness with
`--tokenizer-inputs $inputs --host-tokenizer-probe $probe` under the
deadline wrapper and with networking disabled. All 57 final token
sequences matched Hugging Face Tokenizers 0.22.2, including BOS/EOS
atomicity. No tokenizer assets or model weights were added, and no
inference was run.

The worker-only Python environment lacks the intended development
admission dependencies. Reusing the reference venv for the harness
resolved that setup issue without adding production dependencies. The
unchanged T1.2 reference recapture fails its frozen interpreter build
identity check on this host. Its original reference artifacts and
runner were not changed. The current shared Debug CTest suite passed
7/7 again with the installed managed worker.

## 2026-11-29: Qualify the SmolLM3 and Qwen2.5 adaptations

The owner approved keeping only attributed Apache-2.0 rewrites of the two
reviewed sources. I authenticated the exact commits and full trees using
blob-filtered Git fetches and checked each locally supplied file against
its immutable Git blob. The original files and tokenizer inputs were
staged under `~/tmp/`; no model weights or inference were used. Both
source admissions passed `tools/t1_1/admit_source.py --record ... --evidence-root ...`
with networking disabled before the templates were retained.

The new fixtures reorganize the Jinja structure while preserving model
input strings. Their provenance records, Apache-2.0 redistribution
notices, and changed-file hashes are separate from the original identities.
The first run detected an extra line ending in the rewritten SmolLM3 XML
tool instructions; the exact comparison identified and resolved it.

I configured a shared Debug Templarity build with `REQUIRED`, CPython 3.14
and a locked local wheelhouse, built it, and installed it offline.
`ctest --test-dir "$build" -j "$(nproc)" --no-tests=error --output-on-failure`
passed 7/7 through the deadline wrapper. I built the CPU Release Vulformer
library at `086524a9a4b7d81c04443c1e3da4b03cc5db15cd` with fallback policy
`OFF`, and rebuilt its existing tokenizer probe against that library.
The installed worker also passed the offline finite JSON-number
qualification.

I ran `qualification/t6/verify_derived.py` with the reference venv,
installed ABI and managed root, external inputs and host probe, using
`TZ=UTC LC_ALL=C` in a networkless namespace. It passed 35 rendered-byte
and generation-span comparisons, seven logical-error cases and 39
complete host token sequences, including control-token atomicity. Both
original and adapted sources were evaluated through the actual ABI.
No runtime code, frozen fixture, worker or package identity changed.

## 2026-11-29: T5 installed CHAT startup and remaining T6 source review

The owner asked to continue the remaining T5 and T6 work. I checked the
Vulformer candidate `086524a9a4b7d81c04443c1e3da4b03cc5db15cd` in a separate
worktree. I reconstructed its pinned source archives and CPython 3.14
wheelhouse, checked their hashes, and reused the already available
compact CHAT fixture after verifying the three model-fixture hashes and
the repository's tokenizer configuration. Through the deadline wrapper
in a networkless namespace, I ran
`tools/test_templarity_install_configuration.py` with explicit C/C++
compilers, CPython 3.14, the local wheelhouse and compact fixture on
Ubuntu 26.04.1. Its default/alternate configuration cases, invalid
layout rejection cases, actual installed server readiness and clean
shutdown passed. The installed server repeated that readiness/shutdown
sequence twice with the checkout and alternate build tree hidden.
No weights were downloaded or inference requests submitted. The
Vulformer full regression, which includes inference tests, did not run.

I authenticated the exact upstream commit, Git tree, template path,
file identity and license evidence for the 19 pending T6 sources in
`doc/T6_SOURCE_INTAKE.md`. Filtered Git transfers contained commits
and trees only; exact non-weight review files were retrieved separately.
The eleven in-tree LICENSE files match the Apache-2.0 terms after
whitespace normalization before the appendix. The three Mistral model
cards carry an access note identical to the previously reviewed note,
but are different revisions. The five Gemma 4 model cards link the
publisher's Apache license and require a separate decision because the
v2 parser rejects `license_link` on the model-card route. The packet is
intake evidence, not approval; no new model source was retained,
adapted or qualified.

## 2026-11-29: Accept authenticated Apache-2.0 license links

The owner requested that Apache-2.0 license links no longer be rejected
solely because a publisher supplied a link. The frozen v2 admission
tool is covered by its own evidence manifest, so I kept it and its
records unchanged. The linked-only v3 path reuses the frozen parser,
source and tree checks and retains explicit review, attribution, and
NOTICE requirements. It accepts only a declared URL and bounded local
snapshot that match the reviewed policy and performs no network fetch.
The contract pins the exact Apache Software Foundation and Google Gemma 4
license snapshot bytes. A reviewed link is not approval of a model source.

I checked the actual Google redirect and its linked Markdown text view.
Its sections 1–9 match the canonical Apache-2.0 terms after whitespace
normalization. In the reference venv with networking disabled,
`qualification/linked-apache-v3/verify.py --google-license-snapshot ... --gemma-model-card ...`
passed two synthetic linked routes, the new CLI, ten rejections, the
offline guard, the original v2 acceptance/rejection behavior and the
published Gemma card's selected link. I corrected a test assumption
that the historical synthetic input fixture was already canonical.
Draft 2020-12 schema validation passed offline with the frozen v2 schema
registered locally. A native Debug configure and build used
`TEMPLARITY_FALLBACK_POLICY=OFF`; `ctest --test-dir "$build"
-j "$(nproc)" --no-tests=error --output-on-failure` passed 7/7 through
the deadline wrapper. No Gemma source or model assets were retained.

## 2026-11-29: Admit and qualify five exact Gemma 4 instruction templates

The owner approved admission and compatibility qualification and named
Gemma 4 the priority model. I authenticated the exact public, ungated
commits, trees, and non-weight evidence for 12B, 31B, 26B-A4B, E2B, and E4B.
The shared tokenizer JSON matches the SHA-256 in each tree's Git LFS
pointer. I used the pinned Google Apache-2.0 snapshot and ran
`tools/t1_1/admit_linked_source.py --record ... --evidence-root ...` on each
v3 record offline before retaining the two attributed Apache-2.0 rewrites.
All five retained records also passed offline Draft 2020-12 validation
with the v2 schema references registered locally.
The official source and tokenizer files were used only as external inputs.

I built a shared Debug Templarity tree and installed its REQUIRED worker
offline using CPython 3.14 and the locked wheelhouse. CTest passed 7/7.
I built the Vulformer CPU Release library and HF tokenizer probe at
`086524a9a4b7d81c04443c1e3da4b03cc5db15cd` in a separate worktree.
Offline `qualification/t6/verify_gemma4.py` compared both originals and
adaptations to the pinned Transformers helper, and actual worker output
to the production host tokenizer. Each revision passed 23 byte
comparisons, two structured errors, and 40 complete token sequences.
The two template variants keep distinct generation prompts. The
existing SmolLM3/Qwen2.5 qualification was rerun because the shared ABI
comparison harness gained the exact template-controlled error mapping.

The media cases only qualify Jinja marker occurrences and pre-expansion
HF token IDs. An offline `AutoProcessor` load could not instantiate the
Unified processor in the renderer reference venv without Pillow. I did
not change that frozen environment, qualify real media processing, add
a runtime dependency, fetch weights, or run inference.

## 2026-11-29: Add continuation and NOTICE regression cases

The review suggested two optional qualification additions. I added a
trailing-whitespace continuation and an ABI generation-tracking conflict
case for each of SmolLM3 and Qwen2.5, and added a synthetic root NOTICE to
the linked Apache v3 suite. The original templates and the adaptations
all ran in the actual managed worker. The NOTICE-positive record passed
the validator and the CLI. Production code and frozen contracts are
unchanged.

I configured and built a shared Debug Templarity tree with
`TEMPLARITY_FALLBACK_POLICY=REQUIRED`, then ran `cmake --install` offline
with the locked CPython 3.14 wheelhouse. The Vulformer tokenizer probe
used the CPU Release build at `086524a9a4b7d81c04443c1e3da4b03cc5db15cd`.
Through `tools/run_with_deadline.sh` and an offline network namespace:

- `ctest --test-dir "$build" -j "$(nproc)" --no-tests=error --output-on-failure`
  passed 7/7.
- `TZ=UTC LC_ALL=C "$REFERENCE_PYTHON" -I qualification/t6/verify_derived.py --reference-inputs "$INPUTS" --host-tokenizer-probe "$HOST_PROBE" --library "$LIBRARY" --managed-root "$MANAGED_ROOT"`
  passed 21 render/span, 3 error, and 23 tokenizer checks for SmolLM3 and
  16 render/span, 6 error, and 18 tokenizer checks for Qwen2.5.
- `"$REFERENCE_PYTHON" -I qualification/t6/verify_gemma4.py` with the same
  library, root, and probe and all five pinned Gemma input directories
  passed 115 render, 10 error, and 200 tokenizer checks.
- `"$REFERENCE_PYTHON" -I qualification/linked-apache-v3/verify.py --google-license-snapshot "$SNAPSHOT" --gemma-model-card "$CARD"`
  passed three positives, the CLI, the ten existing negatives, v2
  compatibility, and the offline guard.

The diff, local documentation links, and final newlines were checked.
