# Templarity Agent Instructions

These instructions apply to the entire repository.

## Project status

Templarity has completed the T1 reference and registry-candidate tooling phase,
the T2.1 native skeleton, Phase T3, T4.1 CMake install/export qualification,
and T4.2 native-only package qualification through Linux x86_64 static/shared
archives.
The common bounded request front end,
immutable requirements, entry-free ProjectDefault registry, renderer lifecycle,
exact optional worker package and discovery, bounded local process protocol,
probe, queue/concurrency limits, complete operation deadlines, WorkerLost
handling, and the retained T1.2 Mistral/Mixtral `AllowPython` oracle path are
implemented. `CompareWithPython` remains fail-closed before worker startup
until a native formatter exists. Static and shared native install trees are
qualified through relocated independent C11/C++ consumers. Templarity-created
material now uses BSL-1.0 and the contribution policy is recorded in
`CONTRIBUTING.md`. T4.2 and T4.3 are complete. T4.4 qualified the implemented
16-symbol native ABI, `1.0.0` package labels, `SOVERSION 1`, same-major
installed-package metadata, and the isolated Git-submodule/`add_subdirectory()`
boundary as a pre-release ABI v0.1 candidate. The project owner subsequently
decided that no formal 1.0 or stable ABI has been released and that ABI v0.1
compatibility will not constrain the next ABI. T4.5.1 is complete: an
independent Jinja2/MarkupSafe-only candidate matched all 82 reference-parity
cases and ten candidate-only closed-bundle cases, so no demonstrated semantic
gap requires Transformers in production. T4.5.2 froze and qualified the
generic bounded Jinja and ordered-JSON logical contract. T4.5.3 is complete: it
froze a definition-only public C ABI v0.2 with numeric API/ABI identities 2,
three opaque objects, nine versioned functions, and no production export.
T4.5.4, production Jinja2/MarkupSafe-only fallback worker and private process
integration, is complete. The source-tree library implements all nine v0.2
functions. The project-owner-approved T4.5.4 precedence amendment retains the
frozen T4.5.2/T4.5.3 artifacts byte-for-byte and replaces only their
conflicting Jinja-validation/backend-resolution precedence. The real
native/subprocess qualification passes 132 full and 17 positive-only
reproducibility cases. T4.5.5 is complete: it implements Templarity-owned application-private
environment provisioning with private install/rebuild/status/remove
operations, `AUTO`/`REQUIRED`/`OFF` install policy, closed exact dependency
selection, real-worker prepublication validation, and failure-atomic Linux
publication. Its final full and positive-only inventories contain 92 and 48
cases. T4.5.6 is complete: Linux x86_64 with glibc 2.17 or newer is qualified
for GIL-enabled standard-ABI CPython 3.11 through 3.14, Jinja2 3.1.0 through
3.1.6, and MarkupSafe 3.0.3 across the
complete 28-cell product. Exact qualification environment identities remain
reproducibility evidence, not Linux-kernel or CPython-patch equality
requirements. T4.5.7 and Phase T4.5 are complete; the private Linux worker
lifecycle passes 98 full and 22 positive-only cases. T4.5.8 is complete: it
separates standalone install/export/package rules from explicitly registered
application-private fallback support, and its generic embedding-parent
qualification passes 48 full and 33 positive-only cases. Vulformer has
implemented the Linux ABI v0.2 integration. Ubuntu 22.04 LTS x86_64 is an
installation support target. Vulformer reuses a compatible CPython for CHAT.
Acquiring a pinned interpreter when none is available requires a separate,
default-off Vulformer CMake option. `TEMPLARITY_FALLBACK_POLICY=OFF` selects
native-only product installation. The T5 destination-side Linux product
installation passed local Ubuntu 22.04 qualification in a Vulformer
candidate. Its delivery and full regression gate remain in Vulformer.
See `doc/PROJECT_PLAN.md`, Phase T5.
The first T6 text migration passes ABI v0.2 render and error comparisons
and Vulformer HF tokenizer parity for the three admitted T1.2 revisions.
See `doc/LEGACY_TEXT_QUALIFICATION.md` for the exact scope and commands.
T6 also qualifies the two approved SmolLM3 and Qwen2.5 Apache-2.0
adaptations against their external originals. See
`doc/DERIVED_TEMPLATE_QUALIFICATION.md`. These are qualification fixtures;
the product does not install or dispatch them.
Gemma 4 is the owner's T6 priority. Its five exact instruction revisions
pass source admission, template comparison, and pre-expansion HF token
checks. The Unified and standard processor paths remain separately scoped;
see `doc/GEMMA4_TEMPLATE_QUALIFICATION.md`.
After T4.5.8, a narrow successor adds the `strftime_now(format)` Jinja global
to the qualified Python fallback. The frozen T4.5.2/T4.5.3 artifacts and
historical qualifications remain unchanged; the effective contract,
predecessor release lock, and focused real-worker qualification are under
`contracts/time-helper-v1` and `qualification/time-helper-v1`.
A cumulative narrow successor accepts standard finite JSON decimal and
exponent syntax, including signed decimal zero, while retaining signed-64
integer syntax and bounded binary64 conversion. Its effective contract,
current release lock, and qualification are under `contracts/json-number-v1`
and `qualification/json-number-v1`; frozen T4.5.2/T4.5.3 files remain
unchanged.
Windows build, package, extraction,
PE, and runtime qualification remain unperformed and unqualified; by
project-owner decision, Windows support moves to a future Windows integration
phase coordinated with Vulformer rather than remaining part of T4.2. The
remaining T2 native-formatter work stays paused.
Vulformer pins an exact Templarity Git commit as a submodule and uses CMake
`add_subdirectory()`.
Installed config-mode `find_package` remains an independent-consumer boundary,
not a Vulformer integration condition.
The repository contains the design
contract in `doc/PROJECT_PLAN.md`, a portable C++17 core behind the frozen
historical ABI v0.1 candidate,
and development-only Python qualification tooling for the frozen reference
profile and source admission, oracle evidence, identity analysis, candidate
publication, and qualified worker/development packaging. The native CMake
build has seven registered CTest smoke/core/lifecycle/fault-injection tests. The retained T1.4 registry candidate still has no
native formatter, accepted-registry status, runtime lookup, or dispatch
authority.

## Authoritative documentation

`doc/PROJECT_PLAN.md` is the current source of truth for:

- the renderer's responsibility and host boundary;
- compatibility profiles, template identity, and fail-closed dispatch;
- structured request, result, tokenization, and fallback contracts;
- the historical ABI v0.1 and managed-worker protocol;
- the decided ABI v0.2 and managed-Jinja-fallback direction in
  `doc/ABI_V0_2_DIRECTION.md`;
- implementation phases and unresolved decisions; and
- the supportability audit and its evidence.

`doc/REQUEST_RESULT_CONTRACT.md` is the frozen normative T0.2 logical
contract. `doc/ERROR_ABI_WORKER_CONTRACT.md` is the frozen normative T0.3
error, candidate ABI, lifecycle, limits, fallback, and managed-worker
contract. Do not duplicate or weaken either contract in implementation notes.
`doc/ABI_COMPATIBILITY.md` records the pre-release status of the qualified
v0.1 candidate and the lack of a compatibility promise. `doc/C_API.md` and
`doc/C_API_REFERENCE.dox` are consumer-facing descriptions of that implemented
historical API. They do not override the public header, either normative T0
contract, or the future v0.2 direction.
`doc/ABI_V0_2_LOGICAL_CONTRACT.md` is the normative T4.5.2 generic logical
contract. Its v2 schemas and machine-readable environment, error, bounds, and
qualification inventories do not alter or supersede the retained v1 files.
`doc/ABI_V0_2_C_CONTRACT.md` is the normative definition-only T4.5.3 public C
ABI contract. Its contract-local candidate header and authenticated machine
inventories remain frozen definition artifacts. T4.5.4 implements an
automatically checked equivalent source-tree declaration without changing or
installing the frozen header; installer exposure remains future work.
`contracts/t4.5.4/precedence-amendment.json` is the effective authority only
for the conflict it identifies. Native strict context, operation-ID,
template/bundle selection, and generic wrapper projection/re-accounting precede
policy resolution. Jinja syntax, static-environment, AST, and include-graph
checks occur only after a usable selected backend can evaluate them. Do not
edit the historical T4.5.2 or T4.5.3 artifacts to restate this amendment.
`contracts/time-helper-v1/contract.json` supersedes only the historical
T4.5.2 exclusion of `strftime_now` for the qualified Python fallback. It does
not change public ABI identity, native-only dispatch, or worker-network policy.
`contracts/json-number-v1/contract.json` cumulatively supersedes only the
historical T4.5.2 non-integer number syntax and negative-decimal-zero
exclusion. It does not change the v1 logical family, public ABI identity,
number-token bound, or non-finite-value rejection.
`doc/PRIVATE_FALLBACK_PROVISIONING.md` describes the private installer and
maintenance boundary. T4.5.8's machine-readable embedded-parent CMake
registration/query and relocation rules are authenticated under
`contracts/t4.5.8` and `qualification/t4.5.8`; they preserve the retained
T4.5.5--T4.5.7 provisioning, support, and lifecycle authorities and add no
stable public CLI, C ABI, worker protocol, or environment-layout promise.

Before changing a contract or adding implementation, inspect every affected
section of that document. Update all sections that express the changed rule,
including examples, API snippets, development phases, retained decisions, and
open decisions. Do not leave a normative rule only in the supportability audit.

Keep `CODEX_THOUGHTS.md` as a concise chronological work log. For each task,
record the user request, material actions, unexpected problems, their
resolution, and verification performed. Do not use it as a second design
specification or roadmap.

`doc/CODEMAP.md` maps native production modules to ownership and direct tests.
Read and update it when adding or moving production source. `doc/ARCHITECTURE.md`
and `doc/ROADMAP.md` do not currently exist. Do not copy
Vulformer versions into this repository. If the project later splits current
implementation status or the roadmap out of the design document, create
Templarity-specific files and update this section in the same change.

## Architectural boundaries

Preserve these current decisions unless the user explicitly requests a design
change:

- Templarity is independent of Vulformer and must not depend on Vulformer
  source or types.
- The planned versioned production boundary returns rendered UTF-8 and a
  host-tokenization contract. Tokenization, model execution, KV state, and
  inference remain host responsibilities.
- The renderer never opens media, builds media tensors, or expands dynamic
  media soft tokens.
- Native formatter dispatch is fail-closed and is authorized by authenticated
  template identity, render-input normalizer identity, processor identity or
  null, renderer-derived required capabilities, compatibility profile, and
  registry semantics.
- Python is optional and must not constrain native-core platform support.
  Production fallback uses a separate process and an application-private
  environment provisioned by Templarity during install or explicit
  maintenance, never by runtime rendering or recovery.
- ABI v0.2 does not expose package-relative worker names, executable selection,
  process protocol, environment layout, or worker identity. A qualified
  interpreter may be discovered or selected only by installation tooling;
  runtime uses only the managed application-private environment.
- The first Python-enabled runtime may authenticate an entry-free
  ProjectDefault registry. Its semantic identity permits renderer creation but
  grants no native formatter, accepted entry, T1.4-candidate promotion, lookup,
  or dispatch authority.
- Strict request decoding, T0.2 validation, selection, capability derivation,
  and requirements construction belong to one common native front end shared
  by later native and Python paths.
- Library-owned formatters without authenticated template source are outside
  the initial API. Do not disguise them as Jinja fallback requests.
- The historical v0.1 fallback readiness tuple remains retained evidence, not
  the v0.2 public design. ABI v0.2 uses a bounded generic Jinja context and
  keeps process and environment observations private.

Treat templates, messages, tools, metadata, registry artifacts, and worker
responses as untrusted input. Preserve bounded inputs and outputs, checked
arithmetic, deterministic behavior, structured errors, and fail-closed
identity/capability checks in all future implementation work.

An official dependency package becomes trusted installation input after its
exact authorized source, filename/tags, byte count, and SHA-256 match the
authenticated release lock. The application-private managed fallback root is
installer-owned configuration; third-party write access to that installation
directory is outside the threat model. Marker, status, and environment checks
establish ownership, compatibility, and reproducibility, not a security
boundary against an installer or another writer with installation authority.

## Trust boundaries and control cost

Follow the normative engineering rule in `doc/PROJECT_PLAN.md`, Section 15.8.
Validate externally controlled data once at its actual ingress boundary and
carry authenticated typed facts through a single-process pipeline; do not
reparse, rehash, reconstruct, or semantically revalidate internally produced
values without a later independently mutable boundary. Before adding a
security or recovery control, identify the concrete actor, asset, reachable
authority boundary, consequence, insufficiency of existing controls, and
runtime/CI/maintenance cost. A repository writer is not an independent
adversary to an in-repository self-check.

Do not add retries, rollback, duplicate authoritative state, exhaustive
internal-bug mutation matrices, or measurable repeated work solely as
"defense in depth." Fix the invariant, preserve the frozen T0.3 lifecycle and
worker-isolation results, and require explicit project-owner approval plus a
measurement before accepting material production or qualification cost.
Environment-independent negative inventories run once; other environment/hash
configurations perform only the positive environment and reproducibility work
that depends on them.

## Evidence and conformance

Phase T6 draws open-source CHAT candidates from Vulformer's implemented
model and input scope. Use the exact official model release, applicable host
path, and template admission and qualification rules in
`doc/PROJECT_PLAN.md`, Sections 7.4 and 16. Family names and generic fallback
success do not establish model support.

Changes to compatibility claims or registry eligibility require reproducible
official evidence. Prefer immutable upstream revisions and record source path,
byte count, digest, license/provenance, and reference-environment identity as
applicable. Do not use community mirrors to fill gaps in gated official
sources. Do not infer formatter equivalence from architecture names, visible
syntax, or a shared raw hash without the required output and error fixtures.

Apply the template-license gate in `doc/PROJECT_PLAN.md`, Section 7.4 before
retaining model-specific source or generating fixtures. The initial allowlist
is Apache-2.0 and requires proof that the exact file at the immutable revision
is covered, plus attribution and `NOTICE` handling. Evidence may be an exact
in-tree license file or exact immutable publisher-authored `README.md`
model-card metadata under the Section 7.4 authority, complete-tree,
root-license, and human-review requirements. A model-card `license_link`
uses the separate offline v3 route with a reviewed Apache-2.0 snapshot;
the frozen v2 route is unchanged. An unauthenticated, mutable,
mirrored, copied, or unreviewed license label never establishes coverage. Do
not add native code,
registry entries, raw identities, copied or reconstructed fixed strings, or
oracle fixtures for gated, custom-license, non-allowlisted, or ambiguous
sources. Llama 3.x and Gemma 3 are explicitly excluded; do not research their
gated templates or claim official native or fallback support unless the user
first requests an explicit policy change.

Keep these conformance levels distinct:

- exact rendered UTF-8 and structured error parity;
- media annotation and processor-contract parity; and
- final host token-ID parity.

Do not download model weights or access gated artifacts unless the user has
placed them in scope and the required credentials are already available. Never
print, commit, or persist authentication tokens.

## Network access

Network access is permitted for task-relevant primary documentation,
dependency reconstruction, repository verification, and standards research.
Record every external source that materially affects a frozen contract, using
an immutable identity where one is available.

Do not download model weights, run inference, access gated artifacts, copy
non-allowlisted model templates into this repository, or add runtime network
access to Templarity or its worker. An allowlisted template may be retained
only through the provenance and notice process in Section 7.4. The initial
worker protocol uses only a renderer-managed local process over inherited
anonymous pipes. Model metadata must not select an endpoint, executable,
command, argument, environment value, or network resource.

## Editing and implementation discipline

- Make the smallest change that fully resolves the request.
- Preserve unrelated user changes and inspect `git status` before editing.
- Create reusable Python virtual environments under `~/venv/`, using a
  project- and purpose-specific directory name. Do not place virtual
  environments under `~/tmp/`, and do not remove a valid reusable environment
  at task completion. Rebuild or remove one only when its recorded environment
  identity is no longer applicable, it is corrupt, or the user requests it.
- Create temporary files, directories, downloads, wheel staging, and other
  scratch artifacts only under `~/tmp/`, never under `/tmp/`. Create `~/tmp/`
  first when needed.
- Remove task-specific temporary artifacts as soon as they are no longer
  needed. Before deleting them, resolve the exact targets, confirm that no
  active process uses them, and do not remove unrelated user or project files.
- Use English for repository documentation, code comments, commit messages,
  pull-request titles, and pull-request descriptions.
- Keep the public C ABI versioned and size-tagged. Define ownership, lifetime,
  thread-safety, and unknown-field/unknown-bit behavior for new API surface.
- ABI v0.2 intentionally supports the standard Jinja language over a bounded
  JSON-compatible context plus a documented chat-template environment. It
  does not accept arbitrary Python objects, callbacks, or plugins.
- Transformers remains a development/reference dependency unless a concrete
  conformance gap proves it necessary in production. Do not preserve it as a
  runtime dependency merely because the v0.1 oracle worker called it.
- Installation and explicit rebuild tooling may create an application-private
  environment and invoke `pip`. Do not add installation, model-directed
  execution, network access, or dependency repair to runtime rendering,
  probing, worker restart, or recovery.
- When adding or moving production files, create or update a concise source map
  that identifies module ownership and direct tests. Do not copy Vulformer's
  source map.

## Verification

Match verification to the repository state and the change:

- Documentation-only changes: review all affected contract sections, validate
  fenced JSON/C examples when applicable, check Markdown structure, and run
  `git diff --check`. No build or CTest run is required when no executable
  inputs or build system exist.
- Source, build, generated-artifact, or CI changes: run the smallest relevant
  build and focused tests first, then the complete locally available suite.
  Record exact commands and outcomes in `CODEX_THOUGHTS.md`.
- Configure native builds through CMake and run configuration, build, and test
  commands through `tools/run_with_deadline.sh`. Run every CTest invocation
  with `-j "$(nproc)"` and `--no-tests=error`. The retained deadline script
  must not be rewritten. Do not add build-directory locking or Ninja-log
  maintenance without a demonstrated concurrent writer.
- Do not report tests, CI, external checks, or platform coverage as passing
  unless they were actually run and inspected.

Before a pull request, inspect the final diff for consistency with the design
boundary and confirm that `CODEX_THOUGHTS.md` describes the completed
verification. Documentation-only changes do not justify creating placeholder
source files or build infrastructure solely to run a test.

## Git and pull requests

- Use a focused branch and keep commits reviewable.
- Do not rewrite published history or use destructive Git commands unless the
  user explicitly requests it.
- A pull request must explain the user-visible or contract-level change, list
  verification actually performed, and identify unresolved decisions without
  presenting them as implemented behavior.
- GitHub communication must be in English.
