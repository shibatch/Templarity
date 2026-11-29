#!/usr/bin/env python3
"""Qualify the linked-license successor without admitting a real model."""

from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/t1_1"))

import admit_linked_source as v3
import admit_source as v2
from common import ContractError, canonical_json_bytes, sha256_bytes, strict_json_bytes


ASF = "https://www.apache.org/licenses/LICENSE-2.0.txt"
GOOGLE = "https://ai.google.dev/gemma/docs/gemma_4_license"
CANONICAL_TEXT = ROOT / "LICENSES/Apache-2.0.txt"
FIXTURE_ROOT = ROOT / "fixtures/t1.1/synthetic-repositories/model-card-license"
FIXTURE_RECORD = ROOT / "fixtures/t1.1/valid/model-card-license-admission.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def terms(data, representation):
    text = data.decode("ascii")
    if representation == "single_fenced_ascii_terms_block":
        match = re.fullmatch(r"# Apache License 2\.0\n\n```text\n([^\x60]+)\n```\n?", text)
        require(match is not None, "unexpected Google license snapshot envelope")
        text = match[1]
    else:
        require(representation == "plain_ascii", "unexpected snapshot representation")
    body, end, tail = text.partition("END OF TERMS AND CONDITIONS")
    require(end and (not tail.strip() or (
        representation == "plain_ascii" and tail.lstrip().startswith("APPENDIX:")
    )), "unexpected content outside Apache terms")
    return (body + end).split()


def resign(record):
    record["provenance_record_identity"] = sha256_bytes(v2.identity_payload(record))
    return record


def set_card(record, root, data):
    (root / "README.md").write_bytes(data)
    record["license"]["model_card_bytes"] = len(data)
    record["license"]["model_card_sha256"] = sha256_bytes(data)
    resign(record)


def add_tree_path(record, root, path):
    tree_path = root / "tree-evidence.json"
    tree = strict_json_bytes(tree_path.read_bytes())
    tree["paths"].append(path)
    data = canonical_json_bytes(tree, newline=True)
    tree_path.write_bytes(data)
    record["repository_tree"].update(evidence_bytes=len(data), evidence_sha256=sha256_bytes(data))


def rejected(call, diagnostic):
    try:
        call()
    except ContractError as exc:
        require(diagnostic in str(exc), f"wrong diagnostic: {exc!s}")
    else:
        raise RuntimeError(f"expected rejection: {diagnostic}")


def candidate(root, policy, url, snapshot):
    shutil.copytree(FIXTURE_ROOT, root)
    record = strict_json_bytes(FIXTURE_RECORD.read_bytes())
    record.update(schema="templarity.template-source-admission.v3", semantic_version=3,
                  admission_contract_identity=v3.CONTRACT_IDENTITY, evidence_recording=v3.RECORDING)
    link = {key: val for key, val in policy["links"][url].items() if key != "representation"}
    link.update(declared_url=url, snapshot_path="linked-license.snapshot")
    (root / link["snapshot_path"]).write_bytes(snapshot)
    record["license"].update(evidence_kind=v3.EVIDENCE_KIND, linked_text=link)
    card = (FIXTURE_ROOT / "README.md").read_bytes().replace(
        b"license: apache-2.0\n", f"license: apache-2.0\nlicense_link: {url}\n".encode(), 1)
    set_card(record, root, card)
    return record, card


def verify(google_snapshot, gemma_card):
    policy, _ = v3.load_contract()
    v2.ensure_network_guard()
    require(v2.exercise_network_guard(), "offline guard did not reject networking")
    _, bounds = v2.load_policy_and_bounds()
    card_bytes = v2.read_bounded_file(gemma_card, bounds["model_card_utf8_bytes"])
    require(sha256_bytes(card_bytes) ==
            "sha256:04a06469e3d83b941eaa776a3647b8690b5a7cc5c833af2381e5345bb1bb45c0",
            "unexpected Gemma 4-12B model card")
    metadata = v2.parse_model_card(card_bytes, bounds)
    require(metadata["license"] == "apache-2.0" and metadata["license_link"] == GOOGLE,
            "published Gemma card does not select reviewed Apache link")

    canonical = CANONICAL_TEXT.read_bytes()
    google = v2.read_bounded_file(google_snapshot, 65536)
    for url, data in ((ASF, canonical), (GOOGLE, google)):
        target = policy["links"][url]
        require(len(data) == target["snapshot_bytes"] and sha256_bytes(data) == target["snapshot_sha256"],
                "snapshot differs from reviewed policy evidence")
        require(terms(data, target["representation"]) == terms(canonical, "plain_ascii"),
                "linked snapshot terms are not the standard Apache-2.0 text")

    scratch = Path.home() / "tmp"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="templarity-linked-apache-check.", dir=scratch) as tmp:
        root = Path(tmp)
        asf_record, asf_card = candidate(root / "asf", policy, ASF, canonical)
        google_record, _ = candidate(root / "google", policy, GOOGLE, google)
        notice_root = root / "google-with-notice"
        notice_record, _ = candidate(notice_root, policy, GOOGLE, google)
        notice_data = b"Synthetic template project\nCopyright 2026 Synthetic Template Authors\n"
        (notice_root / "NOTICE").write_bytes(notice_data)
        add_tree_path(notice_record, notice_root, "NOTICE")
        notice_record["notice"] = {
            "status": "present", "path": "NOTICE", "bytes": len(notice_data),
            "sha256": sha256_bytes(notice_data), "handling": "Retain upstream NOTICE with redistribution.",
        }
        resign(notice_record)
        for data, directory in ((asf_record, root / "asf"), (google_record, root / "google"),
                                (notice_record, notice_root)):
            require(v3.validate_record(data, directory) == canonical_json_bytes(data, newline=True),
                    "linked Apache record did not validate canonically")

        staged = root / "linked-record.json"
        staged.write_bytes(canonical_json_bytes(notice_record, newline=True))
        process = subprocess.run(
            [sys.executable, "-B", ROOT / "tools/t1_1/admit_linked_source.py",
             "--record", staged, "--evidence-root", notice_root],
            capture_output=True, text=True, timeout=15,
        )
        require(process.returncode == 0 and notice_record["provenance_record_identity"] in process.stdout,
                f"v3 CLI did not accept the verified link with NOTICE: {process.stderr}")

        legacy = strict_json_bytes(FIXTURE_RECORD.read_bytes())
        require(v2.validate_record(legacy, FIXTURE_ROOT) == canonical_json_bytes(legacy, newline=True),
                "v2 success drift")
        linked_legacy = deepcopy(legacy)
        set_card(linked_legacy, root / "asf", asf_card)
        rejected(lambda: v2.validate_record(linked_legacy, root / "asf"), "license_link conflicts")

        def negative(change, message):
            record = deepcopy(asf_record)
            directory = root / "asf"
            set_card(record, directory, asf_card)
            (directory / "linked-license.snapshot").write_bytes(canonical)
            shutil.copyfile(FIXTURE_ROOT / "tree-evidence.json", directory / "tree-evidence.json")
            change(record, directory)
            rejected(lambda: v3.validate_record(resign(record), directory), message)

        def other_link(record, directory):
            url = "https://example.invalid/LICENSE-2.0.txt"
            record["license"]["linked_text"]["declared_url"] = url
            set_card(record, directory, asf_card.replace(ASF.encode(), url.encode()))

        def replaced_snapshot(record, directory):
            changed = canonical + b"Additional terms.\n"
            (directory / "linked-license.snapshot").write_bytes(changed)
            record["license"]["linked_text"].update(
                snapshot_bytes=len(changed), snapshot_sha256=sha256_bytes(changed))

        negative(other_link, "no reviewed Apache-2.0 snapshot")
        negative(lambda r, p: r["license"]["linked_text"].update(declared_url=GOOGLE),
                 "differs from immutable model card")
        negative(replaced_snapshot, "differs from reviewed snapshot")
        negative(lambda r, p: (p / "linked-license.snapshot").unlink(), "evidence file unavailable")
        negative(lambda r, p: (p / "linked-license.snapshot").write_bytes(b"x" * len(canonical)),
                 "evidence digest mismatch")
        negative(lambda r, p: set_card(r, p, asf_card.replace(
            b"license: apache-2.0", b"license: other")), "declaration missing or conflicting")
        negative(lambda r, p: set_card(r, p, asf_card.replace(
            b"license: apache-2.0", b"license: apache-2.0\nlicense_name: Custom")),
                 "declaration missing or conflicting")
        negative(lambda r, p: add_tree_path(r, p, "LICENSE"), "root license candidate")
        negative(lambda r, p: r["license_review"].update(exact_file_coverage_decision="not_approved"),
                 "human license review not complete")
        negative(lambda r, p: r["access"].update(gated=True), "not public and ungated")
    print("PASS: three linked Apache cases (including NOTICE), v3 CLI, ten negatives, v2 compatibility, offline guard")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--google-license-snapshot", type=Path, required=True)
    parser.add_argument("--gemma-model-card", type=Path, required=True)
    args = parser.parse_args()
    verify(args.google_license_snapshot, args.gemma_model_card)
