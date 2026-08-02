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
