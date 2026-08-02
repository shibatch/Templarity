# Templarity

Templarity is an independent, bounded Hugging Face chat-template renderer
project. It is currently in the design and reference-qualification phase; no
production renderer has been implemented.

Project documents:

- [Project plan](doc/PROJECT_PLAN.md)
- [First reference-profile qualification](doc/REFERENCE_PROFILE_QUALIFICATION.md)
- [Frozen T0.1 profile manifest](profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json)
- [Retained T0.1 qualification evidence](qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json)

The first frozen reference profile identifies the exact audited Transformers
source revision, CPython/Jinja environment, bounded observable helper surface,
and a platform-specific qualification lock. It does not implement a renderer,
worker, formatter, tokenizer, or inference integration.

The project license and contribution policy remain open decisions.
