# Verified Apache-2.0 license links

The linked-license admission route accepts an official, immutable model card
declaring `license: apache-2.0` with a `license_link` whose published license
text has been reviewed and pinned. This is a development-only admission
route. It does not change the runtime, approve a model, or add a license to
the Apache-2.0-only allowlist.

The [v3 policy](../contracts/linked-apache-v3/policy.json) binds the
[v3 record schema](../schemas/templarity.template-source-admission.v3.schema.json),
the frozen T1.1 v2 contract identity, and each reviewed link. Each entry pins
the declared URL, resolved page, exact text snapshot URL, byte count, and
SHA-256. Its contract identity is SHA-256 of the exact policy file bytes.
Qualification compares the linked text with the Apache-2.0 terms, disregarding
whitespace and the standard non-normative appendix where present. The
accepted snapshots are the [Apache Software Foundation plain text](https://www.apache.org/licenses/LICENSE-2.0.txt)
and the [Google Gemma 4 publisher text](https://gemma.ai/resources/apache-2.md.txt)
linked from its official model card. A URL not yet reviewed, or a change to
the linked bytes, requires a separately reviewed policy update.

The v3 record retains the exact URI from the card and the approved snapshot
metadata under `license.linked_text`, plus the relative path to the supplied
offline snapshot. It still binds the exact official source, revision, complete
tree, and original card. The validator rejects conflicting `license_name`
metadata, an unreviewed or mismatched URL, absent or changed snapshot evidence,
and missing exact-file human approval. A root `LICENSE` candidate still
requires the in-tree evidence route. Attribution and `NOTICE` rules are
unchanged. A reviewer must still decide exact-file coverage and check for
other applicable conditions.

Prepare the evidence files under `~/tmp/`, independently of the validator.
The validator does not resolve or fetch any URL:

```sh
tools/run_with_deadline.sh 30 "$REFERENCE_PYTHON" -B \
  tools/t1_1/admit_linked_source.py --record "$RECORD" --evidence-root "$INPUTS"
```

The existing `admit_source.py` remains the historical T1.1 v2 entry point.
It still rejects `license_link` on the v2 model-card route. Do not edit an
upstream card to make it pass v2. The v3 validator checks a canonical record
read-only; it does not publish or write an admission record.

The [qualification](../qualification/linked-apache-v3/verify.py) takes the
exact Google text snapshot and the [fixed Gemma 4-12B model card](https://huggingface.co/google/gemma-4-12B-it/blob/707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7/README.md)
as external inputs. It exercises both links on a synthetic source, including
one positive with a repository-root `NOTICE` file whose bytes and identity
are bound to the admission record. It also confirms that the real card
selects the reviewed Google link and checks the failure cases. It does not
admit Gemma 4 or retain its source.
