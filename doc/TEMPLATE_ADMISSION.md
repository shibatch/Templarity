# Model-template admission and redistribution

Native implementation and distribution are independently gated by provenance
and license eligibility. A template or formatter variant may enter the
verified registry only when the exact source file at an immutable official
revision is confirmed to be redistributable under a project-approved
permissive open-source license. The initial allowlist contains Apache-2.0 only.
Adding another license requires an explicit project-policy change. Eligibility
may be established by either an authenticated in-tree license file or exact
`README.md` bytes from the same immutable official publisher repository whose
parsed model-card metadata declares `license: apache-2.0`. The latter is a
repository-level declaration, not a mutable model-page label: the retained
record must bind publisher authority, repository URL, revision, tree, README
bytes and digest, and explicit human review of exact-source coverage,
conflicting terms, and per-file notices. An unauthenticated, mutable, mirrored,
copied, or unreviewed label is never sufficient.

The model-card route is unavailable when the complete tree contains any of the
root candidates `LICENSE`, `LICENSE.txt`, `LICENSE.md`, `COPYING`,
`COPYING.txt`, or `COPYING.md`. Such a file must be authenticated through the
in-tree route, or the candidate must be rejected when evidence conflicts.

The [linked Apache-2.0 v3 route](LINKED_APACHE_ADMISSION.md) also accepts
`license_link` on an immutable official model card when the declared URL
and its exact offline text evidence match a reviewed Apache-2.0 policy
entry. A link alone does not establish coverage. Unreviewed links,
changed evidence, conflicting metadata, and incomplete human review fail
closed. Historical T1.1 v2 still uses its original model-card rule.

Before model-specific implementation or fixture capture, the retained
eligibility record must identify:

- the official repository, immutable revision, and exact source path;
- the exact source byte count and SHA-256 identity;
- the license evidence that covers that file and revision;
- the human-reviewed repository authority, exact-file coverage, conflict, and
  per-file-terms decisions when model-card metadata supplies the declaration;
- required attribution, copyright, and `NOTICE` handling, including a recorded
  absence when the upstream revision contains no applicable notice; and
- the oracle and reference-environment provenance used for conformance.

Only an eligible source may contribute model-specific native code, registry
entries, raw identities, copied or reconstructed fixed strings, or oracle
fixtures distributed by Templarity. Gated, custom-license, non-allowlisted, or
license-ambiguous sources remain ineligible even if a contributor can access
them. A generic caller-supplied template may still execute mechanically through
the optional Python fallback when the frozen profile and request contract
permit it, but that path is unqualified, unsupported, and must not be presented
as official model support.

Llama 3.x and Gemma 3 are explicitly excluded from Templarity's official
support scope. The project does not access their gated template artifacts,
implement dedicated formatters, publish their registry identities or fixtures,
or make conformance claims for them. Reconsidering either family requires an
explicit policy change before evidence acquisition or implementation begins.

Templarity-created source, headers, build definitions, documentation, tests,
and qualification tooling use the Boost Software License 1.0 (`BSL-1.0`).
That root project license does not relicense admitted third-party material.
Existing Apache-2.0 source, evidence, template artifacts, attribution, and
admission records remain governed by this section and their retained license.

For new T6 qualification fixtures, an owner-approved Apache-2.0 adaptation
may be retained instead of the original source. A rewrite does not replace
exact-source admission or the need to retain applicable notices. Mark the
adaptation as modified, record its identity separately, and use the exact
original as an authenticated external comparison input. Qualification
does not grant the adaptation the original's identity or runtime authority.

Model-family names and generic Jinja success do not establish official
compatibility. Review the exact public, ungated model revision and applicable
artifact terms separately; public visibility or a license for code or weights
alone does not establish the template's eligibility. Qualify rendered UTF-8
and errors, media/processor behavior, and final host token IDs as separate
claims. See [qualification evidence](VERIFICATION.md).
