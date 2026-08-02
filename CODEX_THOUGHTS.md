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

Follow `/home/codex/templarity_t0.1.txt`, qualify and freeze the first exact
Transformers reference profile without implementing the renderer, and rename
`doc/CHAT_TEMPLATE_RENDERER.md` to `doc/PROJECT_PLAN.md`.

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
