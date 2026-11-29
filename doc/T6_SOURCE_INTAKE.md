# T6 candidate source review

This is a review packet, not an admission record or compatibility claim. It
records the initial source review for the exact template sources named in
the opening T6 queue and the corresponding Section 19 groups. Later
discoveries have their own intake.
No source template, weights, or tokenizer assets from this review are retained.

For each row, the official revision API reported a public, ungated repository
and an Apache-2.0 declaration. A blob-filtered Git fetch authenticated the
commit and complete tree without fetching any file content. The exact source
and license evidence were then read separately and matched against their Git
blob IDs. No candidate tree has a repository-root standard NOTICE file.
For inline sources, the reviewed file is the container and the template to
adapt is its `chat_template` string. A separately published
`chat_template.jinja` is used instead for Qwen3-Coder and Qwen3.5.

| Exact official revision | Source path | Git tree | Source bytes; SHA-256 | License evidence |
|---|---|---|---|---|
| [`Qwen/Qwen3-8B@b968826d`](https://huggingface.co/Qwen/Qwen3-8B/blob/b968826d9c46dd6066d109eabc6255188de91218/tokenizer_config.json) | `tokenizer_config.json` | `9109a77d673170611f8ad8373a717fcea8adbafe` | 9732; `d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101` | root LICENSE |
| [`Qwen/Qwen3-30B-A3B@ad44e777`](https://huggingface.co/Qwen/Qwen3-30B-A3B/blob/ad44e777bcd18fa416d9da3bd8f70d33ebb85d39/tokenizer_config.json) | `tokenizer_config.json` | `6089cb90742e8ccc2b3b38fd0f77fbad828f49b9` | 9732; `d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101` | root LICENSE |
| [`Qwen/Qwen3-4B-Instruct-2507@cdbee75f`](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/tokenizer_config.json) | `tokenizer_config.json` | `69abe910ae0a2c31018c0fe511908e9ca4f23f72` | 9377; `a62ff0a2472a0fa1b8eaabcb57c59b58afa42a22831dc141400b6e0cf2b65ce3` | root LICENSE |
| [`Qwen/Qwen3-30B-A3B-Instruct-2507@0d7cf239`](https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507/blob/0d7cf23991f47feeb3a57ecb4c9cee8ea4a17bfe/tokenizer_config.json) | `tokenizer_config.json` | `e59983631e83526b657762b6c63ba32ca755c2d8` | 9377; `a62ff0a2472a0fa1b8eaabcb57c59b58afa42a22831dc141400b6e0cf2b65ce3` | root LICENSE |
| [`Qwen/Qwen3-4B-Thinking-2507@768f209d`](https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507/blob/768f209d9ea81521153ed38c47d515654e938aea/tokenizer_config.json) | `tokenizer_config.json` | `0222c36b020fc90697e7a2a14752b56592196967` | 10834; `60adcfc35f5f251e19a196ec977b4ca0fcfb534852911b3196d68d5e3b146aa0` | root LICENSE |
| [`Qwen/Qwen3-30B-A3B-Thinking-2507@144afc2f`](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507/blob/144afc2f379b542fdd4e85a1fcd5e1f79112d95d/tokenizer_config.json) | `tokenizer_config.json` | `e6875d1163fc986ff6a72192c32e04230d329b89` | 10835; `9c9cfea24361f234a5ef67d3f49f69733163f77c0d1fcced5b5aa72913b8ea22` | root LICENSE |
| [`Qwen/Qwen3-Coder-30B-A3B-Instruct@b2cff646`](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/b2cff646eb4bb1d68355c01b18ae02e7cf42d120/chat_template.jinja) | `chat_template.jinja` | `5df3720f4a8cf57661f48d8e9f5e3d516fbaa6ee` | 6211; `5a38bfa05833266240066aedc497decc9b00cc0d3e3b8cceea98cf530196ab06` | root LICENSE |
| [`Qwen/Qwen3-Next-80B-A3B-Instruct@9c7f2fbe`](https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct/blob/9c7f2fbe84465e40164a94cc16cd30b6999b0cc7/tokenizer_config.json) | `tokenizer_config.json` | `a91505a5126f4554a2b07c824ae04c4d660d13a9` | 9377; `a62ff0a2472a0fa1b8eaabcb57c59b58afa42a22831dc141400b6e0cf2b65ce3` | root LICENSE |
| [`Qwen/Qwen3.5-9B@c2022362`](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/chat_template.jinja) | `chat_template.jinja` | `81e4174cb8e00fecde0bf26108fb79f7139449aa` | 7756; `a4aee8afcf2e0711942cf848899be66016f8d14a889ff9ede07bca099c28f715` | root LICENSE |
| [`google/gemma-4-12B-it@707f0a3b`](https://huggingface.co/google/gemma-4-12B-it/blob/707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7/chat_template.jinja) | `chat_template.jinja` | `49f54ad5fd3631cafe3ef09c1114ab5f9183cf66` | 18683; `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` | model card; reviewed v3 link |
| [`google/gemma-4-31B-it@842da379`](https://huggingface.co/google/gemma-4-31B-it/blob/842da3794eaa0b77d5f08bae87a17459d91ff475/chat_template.jinja) | `chat_template.jinja` | `a4b84a58f94d403aa6e709306b9b512026e598d1` | 18683; `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` | model card; reviewed v3 link |
| [`google/gemma-4-26B-A4B-it@4d7ae498`](https://huggingface.co/google/gemma-4-26B-A4B-it/blob/4d7ae4984b7db7de8f8457170b3f1a419ee76d52/chat_template.jinja) | `chat_template.jinja` | `2ff3988e0138895f2d58d43004ec0ad78035d199` | 18683; `ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4` | model card; reviewed v3 link |
| [`google/gemma-4-E2B-it@3e22461f`](https://huggingface.co/google/gemma-4-E2B-it/blob/3e22461f65e89153144f8adb70e3b8c2cc9845a7/chat_template.jinja) | `chat_template.jinja` | `5f63566df5890a6523e52f108e4c08a75e7a298e` | 18569; `0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5` | model card; reviewed v3 link |
| [`google/gemma-4-E4B-it@ee0ef602`](https://huggingface.co/google/gemma-4-E4B-it/blob/ee0ef6023621cff504d758262d4e04895a5af4a2/chat_template.jinja) | `chat_template.jinja` | `149b47bd9f27049d52c172a2385dc4fe6355ac97` | 18569; `0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5` | model card; reviewed v3 link |
| [`openai/gpt-oss-20b@6cee5e81`](https://huggingface.co/openai/gpt-oss-20b/blob/6cee5e81ee83917806bbde320786a8fb61efebee/chat_template.jinja) | `chat_template.jinja` | `cab196bc1e21b162e87a4e5ee69320a85bb44594` | 16738; `a4c9919cbbd4acdd51ccffe22da049264b1b73e59055fa58811a99efbd7c8146` | root LICENSE |
| [`openai/gpt-oss-120b@b5c939de`](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/chat_template.jinja) | `chat_template.jinja` | `a8308a732a7c7e92bf36e60572b3ca0992e02d2a` | 16738; `a4c9919cbbd4acdd51ccffe22da049264b1b73e59055fa58811a99efbd7c8146` | root LICENSE |
| [`mistralai/Mistral-7B-Instruct-v0.3@c170c708`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3/blob/c170c708c41dac9275d15a8fff4eca08d52bab71/tokenizer_config.json) | `tokenizer_config.json` | `4313c274e9ea672517dd91321952ad74c89897da` | 140874; `0533dec9cfe319163801b6618d0f3ec9cfa126b6288e3df5deca6e32acb09cd2` | model card; access note |
| [`mistralai/Mixtral-8x22B-Instruct-v0.1@cc88a6cc`](https://huggingface.co/mistralai/Mixtral-8x22B-Instruct-v0.1/blob/cc88a6cc19fbd17d9f1c0ee0b0d70a748dce698d/tokenizer_config.json) | `tokenizer_config.json` | `8329ac6951c72052e9e5c50fde5c6ec88dff3201` | 140874; `0533dec9cfe319163801b6618d0f3ec9cfa126b6288e3df5deca6e32acb09cd2` | model card; access note |
| [`mistralai/Mistral-Nemo-Instruct-2407@04d8a905`](https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407/blob/04d8a90549d23fc6bd7f642064003592df51e9b3/tokenizer_config.json) | `tokenizer_config.json` | `f090e339cdb3c52cb65c2b21fee51c52389620bc` | 181297; `67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a` | model card; access note |

## Decisions requested

- **In-tree licenses (11 revisions):** The nine Qwen and two GPT-OSS
  revisions have an authenticated root `LICENSE`; its terms match the local
  Apache-2.0 text disregarding whitespace before the appendix. Retain
  applicable upstream notices, including the exact Alibaba Cloud copyright
  year in the Qwen license for each revision. Ask the owner to approve
  exact-file coverage, absence of conflicting or per-file terms, and
  attribution for the listed files only.
- **Mistral model cards (three revisions):** The exact README declares
  Apache-2.0 and carries an access/privacy note. Its parsed text is the same
  as in the previously reviewed T1.2 Mistral record. The old decision is
  revision-limited; ask the owner whether the note should be treated as
  non-conflicting access/data-handling text for these three revisions too.
- **Gemma 4 model cards (five revisions):** The exact README declares
  Apache-2.0 and has no root license file. Its `license_link` resolves to
  [Google's Gemma 4 Apache-2.0 text](https://ai.google.dev/gemma/docs/gemma_4_license).
  Historical v2 rejects `license_link` on the model-card route. The
  [linked Apache-2.0 v3 route](LINKED_APACHE_ADMISSION.md) now accepts the
  reviewed Google snapshot. The owner subsequently approved these five
  exact template sources. Their completed admission and scoped tests are
  recorded in [Gemma 4 template qualification](GEMMA4_TEMPLATE_QUALIFICATION.md).

After an exact-source decision, validate its admission before retaining an
adaptation or capturing an oracle. Compare the exact external original with
the attributed Apache-2.0 adaptation through the managed renderer and host
tokenizer. Matching source hashes do not qualify a second repository,
revision, tokenizer, or host route.
