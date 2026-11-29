# Templarity Agent Instructions

These instructions apply to the entire repository. Use English for repository
documentation, comments, commits, and pull requests.

## Authorities and scope

- [Architecture](doc/ARCHITECTURE.md) defines the host boundary, trust model,
  and engineering controls. [Public API](doc/API.md) and
  [compatibility policy](doc/ABI_COMPATIBILITY.md) describe the two shipped
  generations. [Installation](doc/INSTALL.md) and
  [native packages](doc/NATIVE_PACKAGING.md) define consumer deployment.
- v0.2 is the current ABI; v0.1 remains shipped. The library does not tokenize,
  open media, expand media soft tokens, or run inference. It is independent of
  Vulformer source and types. The legacy v0.1 registry is entry-free.
  The v0.2 [native formatters](doc/NATIVE_FORMATTERS.md) require exact source
  authority and execution-backed evidence for every supported input domain.
- Preserve the frozen historical contracts, schemas, fixtures, profiles, and
  qualification tools, including the T0–T4 manifests. Historical tools that
  authenticate old tree bytes run at the revisions in
  [verification](doc/VERIFICATION.md). Do not change historical identities to
  match a current implementation. The effective v0.2 contract uses the
  T4.5.4 precedence amendment and the time-helper and JSON-number successors.
- Before changing public behavior, review all applicable specifications,
  examples, and tests. Update the [native source map](doc/CODEMAP.md) when
  adding or moving production code. Keep public structures versioned and
  size-tagged; specify ownership, lifetime, concurrency, and unknown fields.
- Apply the [template admission policy](doc/TEMPLATE_ADMISSION.md) before
  retaining model-specific sources, fixed strings, identities, or fixtures.
  Keep rendered UTF-8/error parity, media/processor parity, and final host
  token-ID parity separate. Do not access gated artifacts, fetch weights,
  run inference, or use community mirrors to bypass upstream restrictions.

## Network and installation

Network access is permitted for task-relevant primary documentation, exact
dependency reconstruction, repository verification, and standards research.
Record immutable identities for external evidence that materially affects a
frozen contract. Never expose credentials.

The optional v0.2 worker is a renderer-managed process over inherited
anonymous pipes. Do not add runtime networking, provisioning, dependency
repair, model-selected commands or endpoints, or callbacks. Explicit install
or maintenance may provision an application-private environment using an
authenticated release lock. Python must not constrain the native build.
Transformers remains a development/reference dependency, not a runtime
requirement of v0.2. Follow the [trust model](doc/ARCHITECTURE.md) and validate
external data once per actual ingress; do not add redundant controls without
a demonstrated boundary and cost justification.

## Workspace and verification

- Preserve unrelated user changes and inspect Git status before editing.
  Use focused branches and reviewable commits. Do not rewrite published
  history or run destructive Git commands without explicit authorization.
- Keep reusable, project- and purpose-specific virtual environments under
  `~/venv/`. Do not recreate or delete a valid reusable environment for one
  task. Put scratch builds, temporary files, downloads, and wheel staging
  under `~/tmp/`, never `/tmp/`. Delete task-specific scratch once unused;
  resolve the exact paths and confirm no process is using them first.
- Run configuration, builds, and tests through `tools/run_with_deadline.sh`.
  Use `ctest -j "$(nproc)" --no-tests=error`. Use Debug for the repository's
  assertion-based tests. Do not rewrite the deadline helper or add build
  locking without a demonstrated need.
- Run focused checks then the locally applicable suite. For docs-only changes
  check structure, examples, links, final newlines, and `git diff --check`.
  Record commands, outcomes, and limitations in the PR, not in a repository
  work log. Do not report external or platform checks that did not run.
