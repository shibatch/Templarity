# Templarity

Templarity is an independent, bounded Hugging Face chat-template renderer
project. It is currently in the contract-design phase; no production renderer
has been implemented.

Project documents:

- [Project plan](doc/PROJECT_PLAN.md)
- [First reference-profile qualification](doc/REFERENCE_PROFILE_QUALIFICATION.md)
- [Frozen T0.1 profile manifest](profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json)
- [Retained T0.1 qualification evidence](qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json)
- [Frozen logical request/result contract](doc/REQUEST_RESULT_CONTRACT.md)
- [T0.2 contract manifest](contracts/t0.2/contract-manifest.json)
- [T0.2 logical bounds](contracts/t0.2/bounds.json)

The first frozen reference profile identifies the exact audited Transformers
source revision, CPython/Jinja environment, bounded observable helper surface,
and a platform-specific qualification lock. It does not implement a renderer,
worker, formatter, tokenizer, or inference integration.

T0.2 freezes the logical request, successful result, host-tokenization,
normalizer, processor identity, capability, correlation, bounds, and
host-ownership contracts. T0.3 remains the next task for error/status, C ABI,
fallback, and worker protocol mapping.

The project license and contribution policy remain open decisions.
