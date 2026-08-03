"""Bounded offline T1.3 raw, canonical AST, surface, and candidate tooling."""

from __future__ import annotations

import argparse
from collections import Counter
import ctypes
import errno
import hashlib
import inspect
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "t1_1"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "t1_2"))

from common import (  # type: ignore[import-not-found]
    ContractError,
    canonical_json_bytes,
    install_network_guard,
    read_bounded_file,
    require_relative_file,
    sha256_bytes,
    strict_json_bytes,
)
from admit_source import validate_record  # type: ignore[import-not-found]
import capture_oracles  # type: ignore[import-not-found]
import reference_runner  # type: ignore[import-not-found]


ROOT = Path(__file__).resolve().parents[2]
PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
REPORT_SCOPE = "development observation and candidate-review input only; not template source, equivalence proof, registry entry, support claim, or runtime dispatch authority"
GROUP_LIMITATIONS = [
    "candidate grouping is not a registry entry",
    "candidate grouping does not authorize native or runtime dispatch",
    "canonical or AST identity equality alone is not semantic equivalence",
    "equivalence is limited to the exact retained T1.2 27-case plan and outcomes",
    "unexercised inputs and every different raw identity remain unverified",
]
REQUIRED_CONTRACT_PATHS = (
    "contracts/t1.3/bounds.json",
    "contracts/t1.3/parser-environment-v1.json",
    "contracts/t1.3/canonicalizer-v1.json",
    "contracts/t1.3/candidate-group-policy-v1.json",
    "schemas/templarity.t1.3-template-analysis.v1.schema.json",
    "schemas/templarity.t1.3-candidate-group.v1.schema.json",
    "tools/t1_3/analyze_templates.py",
    "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json",
    "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/environment-lock.json",
    "tools/t1_1/common.py",
    "tools/t1_1/admit_source.py",
    "tools/t1_1/reference_runner.py",
    "tools/t1_2/capture_oracles.py",
    "contracts/t1.1/contract-manifest-v2.json",
    "contracts/t1.2/contract-manifest.json",
    "contracts/t1.2/capture-plan.json",
    "fixtures/t1.2/equivalence-report.json",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/README.md",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tokenizer_config.json",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tree-evidence.json",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/admission-record.json",
    "fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.2/README.md",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.2/tokenizer_config.json",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.2/tree-evidence.json",
    "fixtures/t1.2/sources/mistral-7b-instruct-v0.2/admission-record.json",
    "fixtures/t1.2/oracles/mistral-7b-instruct-v0.2.json",
    "fixtures/t1.2/sources/mixtral-8x7b-instruct-v0.1/README.md",
    "fixtures/t1.2/sources/mixtral-8x7b-instruct-v0.1/tokenizer_config.json",
    "fixtures/t1.2/sources/mixtral-8x7b-instruct-v0.1/tree-evidence.json",
    "fixtures/t1.2/sources/mixtral-8x7b-instruct-v0.1/admission-record.json",
    "fixtures/t1.2/oracles/mixtral-8x7b-instruct-v0.1.json",
)


def load(path: Path) -> Any:
    return strict_json_bytes(path.read_bytes())


def require_environment() -> None:
    if (
        os.environ.get("LC_ALL") != "C"
        or os.environ.get("TZ") != "UTC"
        or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
        or os.environ.get("PYTHONHASHSEED") not in {"1", "987654"}
    ):
        raise ContractError("analysis locale, timezone, bytecode, and hash seed must be fixed")


def require_maximum(actual: int, maximum: int, message: str) -> None:
    if actual > maximum:
        raise ContractError(message)


def authenticated_contract() -> tuple[str, dict[str, Any]]:
    manifest = load(ROOT / "contracts/t1.3/contract-manifest.json")
    if manifest.get("schema") != "templarity.t1.3-contract-manifest.v1":
        raise ContractError("T1.3 contract manifest version mismatch")
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or len(artifacts) != len(REQUIRED_CONTRACT_PATHS):
        raise ContractError("T1.3 contract manifest inventory mismatch")
    paths: list[str] = []
    for item in artifacts:
        if (
            not isinstance(item, dict)
            or set(item) != {"path", "bytes", "sha256"}
            or type(item["bytes"]) is not int
            or item["bytes"] < 0
            or not isinstance(item["sha256"], str)
            or len(item["sha256"]) != 64
            or any(character not in "0123456789abcdef" for character in item["sha256"])
        ):
            raise ContractError("T1.3 contract manifest inventory mismatch")
        path = require_relative_file(ROOT, item["path"])
        paths.append(item["path"])
        data = read_bounded_file(path, 100 * 1024 * 1024)
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ContractError("T1.3 contract artifact mismatch")
    if tuple(paths) != REQUIRED_CONTRACT_PATHS:
        raise ContractError("T1.3 contract manifest inventory mismatch")
    listing = b"".join(
        (item["path"] + "\0" + item["sha256"] + "\n").encode("utf-8")
        for item in artifacts
    )
    identity = sha256_bytes(listing)
    if manifest.get("contract_identity") != identity:
        raise ContractError("T1.3 aggregate contract identity mismatch")
    return identity, manifest


def verify_parser(parser_contract: dict[str, Any]) -> tuple[Any, Any, str]:
    ctu, jinja2 = reference_runner.verify_environment()
    profile_file = parser_contract["profile_file"]
    lock_file = parser_contract["environment_lock"]
    for item in (profile_file, lock_file):
        data = read_bounded_file(ROOT / item["path"], 1024 * 1024)
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ContractError("parser profile artifact mismatch")
    if parser_contract["compatibility_profile"] != PROFILE:
        raise ContractError("parser profile mismatch")
    compiled = ctu._compile_jinja_template("{{ value }}")
    environment = compiled.environment
    observed = {
        "python":{"implementation":sys.implementation.name,"version":".".join(map(str, sys.version_info[:3]))},
        "jinja2":{
            "version":jinja2.__version__,
            "nodes_module_sha256":hashlib.sha256(Path(inspect.getsourcefile(jinja2.nodes)).read_bytes()).hexdigest(),
            "parser_module_sha256":hashlib.sha256(Path(inspect.getsourcefile(__import__("jinja2.parser", fromlist=["parser"]))).read_bytes()).hexdigest(),
        },
        "environment":{
            "class":type(environment).__module__ + "." + type(environment).__name__,
            "undefined_class":environment.undefined.__module__ + "." + environment.undefined.__name__,
            "trim_blocks":environment.trim_blocks,
            "lstrip_blocks":environment.lstrip_blocks,
            "extensions":sorted(type(value).__module__ + "." + type(value).__name__ for value in environment.extensions.values()),
        },
    }
    expected = {key:parser_contract[key] for key in ("python", "jinja2", "environment")}
    expected["python"] = {"implementation":"cpython","version":expected["python"]["version"]}
    if observed != expected:
        raise ContractError("parser environment mismatch")
    parser_identity = sha256_bytes(canonical_json_bytes(observed, newline=False))
    return ctu, jinja2, parser_identity


def source_record(slug: str, expected: dict[str, Any], bounds: dict[str, Any]) -> tuple[dict[str, Any], str]:
    root = ROOT / "fixtures/t1.2/sources" / slug
    admission_path = root / "admission-record.json"
    admission = load(admission_path)
    if validate_record(admission, root) != admission_path.read_bytes():
        raise ContractError("admission record is not canonical")
    repository = admission["official_repository"]
    actual = {
        "slug":slug,
        "repository_url":repository["url"],
        "revision":repository["revision"],
        "tree_identity":repository["tree_identity"],
        "source_path":repository["source_path"],
        "admission_record_identity":admission["provenance_record_identity"],
    }
    if actual != expected:
        raise ContractError("candidate source policy mismatch")
    require_maximum(len(actual["repository_url"].encode("utf-8")), bounds["repository_url_utf8_bytes"], "repository URL byte limit exceeded")
    require_maximum(len(actual["source_path"].encode("utf-8")), bounds["source_path_utf8_bytes"], "source path byte limit exceeded")
    for identity in (actual["revision"], actual["tree_identity"], actual["admission_record_identity"]):
        require_maximum(len(identity.encode("utf-8")), bounds["identity_utf8_bytes"], "identity byte limit exceeded")
    container = read_bounded_file(root / repository["source_path"], bounds["source_container_bytes"])
    value = strict_json_bytes(
        container,
        maximum_depth=bounds["source_json_depth"],
        maximum_nodes=bounds["source_json_nodes"],
        opaque_numbers=True,
    )
    if not isinstance(value, dict) or "chat_template" not in value:
        raise ContractError("chat_template member missing")
    template = value["chat_template"]
    if not isinstance(template, str):
        raise ContractError("chat_template member is not a string")
    try:
        template_bytes = template.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ContractError("decoded template is invalid UTF-8") from error
    if b"\x00" in template_bytes:
        raise ContractError("decoded template contains NUL")
    require_maximum(len(template_bytes), bounds["decoded_template_utf8_bytes"], "decoded template byte limit exceeded")
    if (
        admission["source"]["container_bytes"] != len(container)
        or admission["source"]["container_sha256"] != sha256_bytes(container)
        or admission["source"]["decoded_utf8_bytes"] != len(template_bytes)
        or admission["source"]["sha256"] != sha256_bytes(template_bytes)
    ):
        raise ContractError("source or admission identity mismatch")
    source = {
        **actual,
        "source_container_bytes":len(container),
        "source_container_identity":sha256_bytes(container),
        "decoded_template_utf8_bytes":len(template_bytes),
        "raw_identity":sha256_bytes(template_bytes),
    }
    return source, template


class AstEncoder:
    def __init__(self, jinja2: Any, contract: dict[str, Any], bounds: dict[str, Any]) -> None:
        self.nodes = jinja2.nodes
        self.allowed = contract["allowed_nodes"]
        self.control = set(contract["control_flow_nodes"])
        self.special = set(contract["special_token_variables"])
        self.bounds = bounds
        self.node_count = 0
        self.field_count = 0
        self.string_count = 0
        self.string_bytes = 0
        self.maximum_depth = 0
        self.node_types: Counter[str] = Counter()
        self.fields: dict[str, tuple[str, ...]] = {}
        self.control_occurrences: list[dict[str, Any]] = []
        self.names: list[dict[str, Any]] = []
        self.filters: list[dict[str, Any]] = []
        self.tests: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []
        self.specials: list[dict[str, Any]] = []

    def _string(self, value: str) -> dict[str, Any]:
        try:
            size = len(value.encode("utf-8"))
        except UnicodeEncodeError as error:
            raise ContractError("AST string is invalid UTF-8") from error
        self.string_count += 1
        self.string_bytes += size
        require_maximum(self.string_count, self.bounds["ast_scalar_strings"], "AST scalar string count exceeded")
        require_maximum(self.string_bytes, self.bounds["ast_scalar_string_utf8_bytes"], "AST scalar string bytes exceeded")
        return {"kind":"string","value":value}

    def value(self, value: Any, path: str, depth: int) -> dict[str, Any]:
        if isinstance(value, self.nodes.Node):
            return self.node(value, path, depth)
        if isinstance(value, list):
            return {"kind":"list","items":[self.value(item, f"{path}[{index}]", depth) for index, item in enumerate(value)]}
        if isinstance(value, tuple):
            return {"kind":"tuple","items":[self.value(item, f"{path}[{index}]", depth) for index, item in enumerate(value)]}
        if value is None:
            return {"kind":"null"}
        if type(value) is bool:
            return {"kind":"boolean","value":value}
        if type(value) is int and -(2**63) <= value <= 2**63 - 1:
            return {"kind":"integer","value":value}
        if isinstance(value, str):
            return self._string(value)
        raise ContractError("unsupported AST scalar or container")

    def _callee(self, node: Any) -> str:
        if isinstance(node, self.nodes.Name):
            return node.name
        if isinstance(node, self.nodes.Getattr):
            return self._callee(node.node) + "." + node.attr
        return type(node).__name__

    def node(self, node: Any, path: str, depth: int) -> dict[str, Any]:
        if type(node).__module__ != "jinja2.nodes":
            raise ContractError("unsupported AST node module")
        name = type(node).__name__
        if name not in self.allowed:
            raise ContractError("unknown AST node")
        fields = tuple(node.fields)
        if fields != tuple(self.allowed[name]):
            raise ContractError("unknown AST field or field order")
        self.node_count += 1
        self.field_count += len(fields)
        self.maximum_depth = max(self.maximum_depth, depth)
        require_maximum(self.node_count, self.bounds["ast_nodes"], "AST node limit exceeded")
        require_maximum(self.field_count, self.bounds["ast_fields"], "AST field limit exceeded")
        require_maximum(depth, self.bounds["ast_depth"], "AST depth limit exceeded")
        self.node_types[name] += 1
        previous = self.fields.setdefault(name, fields)
        if previous != fields:
            raise ContractError("inconsistent AST field surface")
        if name in self.control:
            self.control_occurrences.append({"path":path,"node_type":name})
        if isinstance(node, self.nodes.Name):
            occurrence = {"path":path,"node_type":name,"name":node.name,"context":node.ctx}
            self.names.append(occurrence)
            if node.name in self.special:
                self.specials.append(occurrence.copy())
        if isinstance(node, self.nodes.Filter):
            self.filters.append({"path":path,"node_type":name,"name":node.name})
        if isinstance(node, self.nodes.Test):
            self.tests.append({"path":path,"node_type":name,"name":node.name})
        if isinstance(node, self.nodes.Call):
            self.calls.append({"path":path,"node_type":name,"callee":self._callee(node.node)})
        encoded_fields = [
            {"name":field,"value":self.value(getattr(node, field), f"{path}.{field}", depth + 1)}
            for field in fields
        ]
        return {"node":name,"fields":encoded_fields}

    def surface(self) -> dict[str, Any]:
        occurrences = sum(map(len, (self.control_occurrences, self.names, self.filters, self.tests, self.calls, self.specials)))
        require_maximum(occurrences, self.bounds["surface_occurrences"], "AST surface occurrence limit exceeded")
        return {
            "observation_kind":"parser_bound_direct_observation_with_separate_derived_classifications",
            "root_node_type":"Template",
            "node_count":self.node_count,
            "maximum_node_depth":self.maximum_depth,
            "node_type_counts":[{"name":name,"count":self.node_types[name]} for name in sorted(self.node_types)],
            "node_field_surface":[{"node_type":name,"fields":list(self.fields[name])} for name in sorted(self.fields)],
            "control_flow_occurrences":self.control_occurrences,
            "referenced_name_occurrences":self.names,
            "filter_occurrences":self.filters,
            "test_occurrences":self.tests,
            "call_occurrences":self.calls,
            "special_token_occurrences":self.specials,
            "derived_unique_names":sorted({item["name"] for item in self.names}),
            "derived_unique_filters":sorted({item["name"] for item in self.filters}),
            "derived_unique_tests":sorted({item["name"] for item in self.tests}),
            "unsupported_surface":[],
            "unresolved_surface":[],
        }


def make_report(
    source: dict[str, Any],
    template: str,
    ctu: Any,
    jinja2: Any,
    parser_identity: str,
    contract_identity: str,
    bounds: dict[str, Any],
    canonicalizer: dict[str, Any],
    parser_contract_bytes: bytes,
    canonicalizer_bytes: bytes,
    requirements_context: dict[str, Any],
) -> dict[str, Any]:
    parsed = ctu._compile_jinja_template(template).environment.parse(template)
    encoder = AstEncoder(jinja2, canonicalizer, bounds)
    root = encoder.node(parsed, "$", 1)
    canonicalizer_identity = sha256_bytes(canonicalizer_bytes)
    profile_identity = sha256_bytes((ROOT / "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json").read_bytes())
    ast_root_identity = sha256_bytes(canonical_json_bytes(root, newline=False))
    preimage = {
        "schema":"templarity.t1.3-canonical-ast.v1",
        "canonicalizer_identity":canonicalizer_identity,
        "canonicalizer_version":canonicalizer["version"],
        "parser_identity":parser_identity,
        "profile_identity":profile_identity,
        "root":root,
    }
    report = {
        "schema":"templarity.t1.3-template-analysis.v1",
        "semantic_version":1,
        "scope":REPORT_SCOPE,
        "source":source,
        "analysis_environment":{
            "compatibility_profile":PROFILE,
            "profile_identity":profile_identity,
            "reference_environment_identity":"sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49",
            "parser_contract_identity":sha256_bytes(parser_contract_bytes),
            "parser_identity":parser_identity,
            "tool_identity":sha256_bytes(Path(__file__).read_bytes()),
            "t1_3_contract_identity":contract_identity,
        },
        "requirements_context":requirements_context,
        "canonicalization":{
            "canonicalizer_version":canonicalizer["version"],
            "canonicalizer_identity":canonicalizer_identity,
            "canonical_preimage_schema":"templarity.t1.3-canonical-ast.v1",
            "ast_root_identity":ast_root_identity,
            "canonical_identity":sha256_bytes(canonical_json_bytes(preimage, newline=False)),
        },
        "ast_surface":encoder.surface(),
        "report_identity":"sha256:" + "0" * 64,
    }
    report["report_identity"] = sha256_bytes(canonical_json_bytes({key:value for key,value in report.items() if key != "report_identity"}, newline=False))
    require_maximum(len(canonical_json_bytes(report, newline=True)), bounds["report_json_bytes"], "analysis report byte limit exceeded")
    return report


def t1_2_evidence(policy: dict[str, Any]) -> tuple[dict[str, Any], dict[str, dict[str, Any]], list[list[str]]]:
    evidence = policy["equivalence_evidence"]
    plan_bytes = read_bounded_file(ROOT / evidence["capture_plan_path"], 1024 * 1024)
    equivalence_bytes = read_bounded_file(ROOT / evidence["equivalence_report_path"], 1024 * 1024)
    if sha256_bytes(plan_bytes) != evidence["capture_plan_identity"] or sha256_bytes(equivalence_bytes) != evidence["equivalence_report_identity"]:
        raise ContractError("stale T1.2 plan or equivalence identity")
    plan = strict_json_bytes(plan_bytes)
    equivalence = strict_json_bytes(equivalence_bytes)
    case_ids = [case["id"] for case in plan["cases"]]
    if len(case_ids) != evidence["case_count"] or equivalence["exercised_case_ids"] != case_ids or equivalence["result"] != evidence["required_result"]:
        raise ContractError("T1.2 equivalence scope mismatch")
    equivalence_members = {item["repository_url"]:item for item in equivalence["members"]}
    oracles: dict[str, dict[str, Any]] = {}
    capability_sets: set[tuple[str, ...]] = set()
    for member in policy["members"]:
        path = ROOT / "fixtures/t1.2/oracles" / f"{member['slug']}.json"
        raw = read_bounded_file(path, 16 * 1024 * 1024)
        oracle = strict_json_bytes(raw)
        payload = {key:value for key,value in oracle.items() if key != "record_identity"}
        if oracle["record_identity"] != sha256_bytes(canonical_json_bytes(payload, newline=False)):
            raise ContractError("stale T1.2 oracle identity")
        if [case["id"] for case in oracle["cases"]] != case_ids:
            raise ContractError("T1.2 oracle plan mismatch")
        if oracle["source"]["admission_record_identity"] != member["admission_record_identity"]:
            raise ContractError("T1.2 oracle source mismatch")
        equivalent = equivalence_members.get(member["repository_url"])
        if equivalent is None or equivalent["oracle_path"] != f"fixtures/t1.2/oracles/{member['slug']}.json" or equivalent["oracle_record_identity"] != oracle["record_identity"]:
            raise ContractError("stale T1.2 oracle equivalence identity")
        for case in oracle["cases"]:
            capability_sets.add(tuple(capture_oracles.required_capabilities(case["request"])))
        oracles[member["slug"]] = oracle
    allowed = set(policy["allowed_capabilities"])
    if any(not set(item) <= allowed for item in capability_sets):
        raise ContractError("unsupported candidate capability")
    return {"plan":plan,"equivalence":equivalence}, oracles, [list(item) for item in sorted(capability_sets)]


def validate_candidate_reports(
    reports: list[dict[str, Any]],
    policy: dict[str, Any],
    oracles: dict[str, dict[str, Any]],
    capability_sets: list[list[str]],
) -> None:
    contract_identity, _manifest = authenticated_contract()
    bounds = load(ROOT / "contracts/t1.3/bounds.json")
    parser_path = ROOT / "contracts/t1.3/parser-environment-v1.json"
    canonicalizer_path = ROOT / "contracts/t1.3/canonicalizer-v1.json"
    parser_bytes = parser_path.read_bytes()
    canonicalizer_bytes = canonicalizer_path.read_bytes()
    parser_contract = strict_json_bytes(parser_bytes)
    canonicalizer = strict_json_bytes(canonicalizer_bytes)
    if parser_contract.get("schema") != "templarity.t1.3-parser-environment.v1":
        raise ContractError("parser contract version mismatch")
    if canonicalizer.get("schema") != "templarity.t1.3-development-canonicalizer.v1" or canonicalizer.get("version") != "templarity-jinja-ast-canonicalizer-v1":
        raise ContractError("canonicalizer version mismatch")
    ctu, jinja2, parser_identity = verify_parser(parser_contract)
    context = {
        "compatibility_profile":policy["compatibility_profile"],
        "render_input_normalizer_identity":policy["render_input_normalizer_identity"],
        "processor_identity":policy["processor_identity"],
        "renderer_derived_capability_sets":capability_sets,
    }
    expected_members = {member["slug"]:member for member in policy["members"]}
    for report in reports:
        try:
            slug = report["source"]["slug"]
            expected = expected_members[slug]
            oracle = oracles[slug]
        except (KeyError, TypeError) as error:
            raise ContractError("candidate report structure mismatch") from error
        source, template = source_record(slug, expected, bounds)
        oracle_source = {
            "repository_url":source["repository_url"],
            "revision":source["revision"],
            "tree_identity":source["tree_identity"],
            "source_path":source["source_path"],
            "source_container_identity":source["source_container_identity"],
            "decoded_template_identity":source["raw_identity"],
            "admission_record_identity":source["admission_record_identity"],
        }
        if oracle.get("source") != oracle_source:
            raise ContractError("T1.2 oracle source correlation mismatch")
        rebuilt = make_report(
            source,
            template,
            ctu,
            jinja2,
            parser_identity,
            contract_identity,
            bounds,
            canonicalizer,
            parser_bytes,
            canonicalizer_bytes,
            context,
        )
        if canonical_json_bytes(report, newline=True) != canonical_json_bytes(rebuilt, newline=True):
            raise ContractError("candidate report does not match authenticated source analysis")


def make_candidate_group(reports: list[dict[str, Any]], policy: dict[str, Any]) -> dict[str, Any]:
    if len(reports) != len(policy["members"]):
        raise ContractError("candidate member missing")
    by_slug: dict[str, dict[str, Any]] = {}
    for report in reports:
        try:
            slug = report["source"]["slug"]
        except (KeyError, TypeError) as error:
            raise ContractError("candidate report structure mismatch") from error
        if slug in by_slug:
            raise ContractError("duplicate candidate member")
        by_slug[slug] = report
    if set(by_slug) != {item["slug"] for item in policy["members"]}:
        raise ContractError("candidate member inventory mismatch")
    facts, oracles, capability_sets = t1_2_evidence(policy)
    validate_candidate_reports(reports, policy, oracles, capability_sets)
    contexts = [report["requirements_context"] for report in reports]
    if any(context != contexts[0] for context in contexts[1:]):
        raise ContractError("mixed candidate requirements tuple")
    expected_context = {
        "compatibility_profile":policy["compatibility_profile"],
        "render_input_normalizer_identity":policy["render_input_normalizer_identity"],
        "processor_identity":policy["processor_identity"],
    }
    if any(any(context[key] != value for key, value in expected_context.items()) for context in contexts):
        raise ContractError("candidate requirements policy mismatch")
    allowed = set(policy["allowed_capabilities"])
    if any(not set(item) <= allowed for context in contexts for item in context["renderer_derived_capability_sets"]):
        raise ContractError("unsupported candidate capability")
    if any(context["renderer_derived_capability_sets"] != capability_sets for context in contexts):
        raise ContractError("candidate capability evidence mismatch")
    raw_ids = {report["source"]["raw_identity"] for report in reports}
    canonical_ids = {report["canonicalization"]["canonical_identity"] for report in reports}
    root_ids = {report["canonicalization"]["ast_root_identity"] for report in reports}
    parser_ids = {report["analysis_environment"]["parser_identity"] for report in reports}
    canonicalizer_ids = {report["canonicalization"]["canonicalizer_identity"] for report in reports}
    if any(len(values) != 1 for values in (canonical_ids, root_ids, parser_ids, canonicalizer_ids)):
        raise ContractError("mixed candidate analysis identities")
    if len(raw_ids) != 1:
        raise ContractError("unverified cross-raw promotion rejected")
    members = []
    for expected in sorted(policy["members"], key=lambda item: item["slug"]):
        slug = expected["slug"]
        report = by_slug[slug]
        oracle = oracles[slug]
        if any(report["source"][key] != expected[key] for key in ("repository_url","revision","tree_identity","source_path","admission_record_identity")):
            raise ContractError("candidate source identity mismatch")
        members.append({
            "slug":slug,
            "repository_url":expected["repository_url"],
            "revision":expected["revision"],
            "tree_identity":expected["tree_identity"],
            "source_path":expected["source_path"],
            "source_container_identity":report["source"]["source_container_identity"],
            "admission_record_identity":expected["admission_record_identity"],
            "raw_identity":report["source"]["raw_identity"],
            "analysis_report_path":f"fixtures/t1.3/reports/{slug}.json",
            "analysis_report_identity":report["report_identity"],
            "oracle_record_path":f"fixtures/t1.2/oracles/{slug}.json",
            "oracle_record_identity":oracle["record_identity"],
        })
    first = reports[0]
    group = {
        "schema":"templarity.t1.3-candidate-group.v1",
        "semantic_version":1,
        "scope":policy["scope"],
        "status":policy["verified_status"],
        "basis":"same_exact_raw_identity_and_authenticated_exercised_oracle_parity",
        "requirements_context":contexts[0],
        "canonicalization":{
            "canonicalizer_version":first["canonicalization"]["canonicalizer_version"],
            "canonicalizer_identity":next(iter(canonicalizer_ids)),
            "parser_identity":next(iter(parser_ids)),
            "raw_identity":next(iter(raw_ids)),
            "canonical_identity":next(iter(canonical_ids)),
            "ast_root_identity":next(iter(root_ids)),
        },
        "members":members,
        "equivalence_evidence":{
            "capture_plan_path":policy["equivalence_evidence"]["capture_plan_path"],
            "capture_plan_identity":policy["equivalence_evidence"]["capture_plan_identity"],
            "equivalence_report_path":policy["equivalence_evidence"]["equivalence_report_path"],
            "equivalence_report_identity":policy["equivalence_evidence"]["equivalence_report_identity"],
            "exercised_case_ids":facts["equivalence"]["exercised_case_ids"],
            "oracle_outcome_count":sum(len(value["cases"]) for value in oracles.values()),
            "result":facts["equivalence"]["result"],
            "scope_limit":"exactly the retained T1.2 27-case plan and three oracle records; no claim for unexercised inputs or a different raw identity",
        },
        "limitations":GROUP_LIMITATIONS,
        "record_identity":"sha256:" + "0" * 64,
    }
    group["record_identity"] = sha256_bytes(canonical_json_bytes({key:value for key,value in group.items() if key != "record_identity"}, newline=False))
    return group


def _rename_noreplace(source: Path, destination: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        renameat2 = libc.renameat2
    except AttributeError as error:
        raise ContractError("atomic no-replace publication unavailable") from error
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1) != 0:
        value = ctypes.get_errno()
        if value == errno.EEXIST:
            raise ContractError("analysis output already exists")
        raise ContractError(f"atomic no-replace publication failed: errno {value}")


def publish(stage: Path, output: Path, maximum: int, after_preflight: Callable[[], None] | None = None) -> None:
    if output.exists():
        raise ContractError("analysis output already exists")
    entries = list(stage.rglob("*"))
    files = [path for path in entries if path.is_file()]
    if any(not path.is_file() and not path.is_dir() for path in entries):
        raise ContractError("analysis staging contains unsupported entry")
    require_maximum(sum(path.stat().st_size for path in files), maximum, "publication directory byte limit exceeded")
    if after_preflight is not None:
        after_preflight()
    _rename_noreplace(stage, output)


def analyze(
    output: Path,
    *,
    source_order: list[str] | None = None,
    fail_after_reports: int | None = None,
    race_destination: bool = False,
) -> None:
    require_environment()
    if output.exists():
        raise ContractError("analysis output already exists")
    contract_identity, _manifest = authenticated_contract()
    bounds = load(ROOT / "contracts/t1.3/bounds.json")
    parser_path = ROOT / "contracts/t1.3/parser-environment-v1.json"
    canonicalizer_path = ROOT / "contracts/t1.3/canonicalizer-v1.json"
    policy = load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json")
    parser_bytes = parser_path.read_bytes()
    canonicalizer_bytes = canonicalizer_path.read_bytes()
    parser_contract = strict_json_bytes(parser_bytes)
    canonicalizer = strict_json_bytes(canonicalizer_bytes)
    if parser_contract.get("schema") != "templarity.t1.3-parser-environment.v1":
        raise ContractError("parser contract version mismatch")
    if canonicalizer.get("schema") != "templarity.t1.3-development-canonicalizer.v1" or canonicalizer.get("version") != "templarity-jinja-ast-canonicalizer-v1":
        raise ContractError("canonicalizer version mismatch")
    if policy.get("schema") != "templarity.t1.3-candidate-group-policy.v1" or policy.get("semantic_version") != 1:
        raise ContractError("candidate policy version mismatch")
    if policy.get("compatibility_profile") != PROFILE:
        raise ContractError("candidate compatibility profile mismatch")
    if policy.get("processor_identity") is not None:
        raise ContractError("candidate processor requirement mismatch")
    ctu, jinja2, parser_identity = verify_parser(parser_contract)
    _facts, _oracles, capability_sets = t1_2_evidence(policy)
    requirements_context = {
        "compatibility_profile":policy["compatibility_profile"],
        "render_input_normalizer_identity":policy["render_input_normalizer_identity"],
        "processor_identity":policy["processor_identity"],
        "renderer_derived_capability_sets":capability_sets,
    }
    expected = {item["slug"]:item for item in policy["members"]}
    order = source_order if source_order is not None else list(expected)
    if len(order) != bounds["source_count"] or set(order) != set(expected):
        raise ContractError("analysis source inventory mismatch")
    scratch_parent = Path.home() / "tmp"
    scratch_parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t1.3-analysis-", dir=scratch_parent))
    stage = work / "t1.3"
    reports_dir = stage / "reports"
    reports_dir.mkdir(parents=True)
    reports = []
    try:
        for index, slug in enumerate(order):
            source, template = source_record(slug, expected[slug], bounds)
            report = make_report(source, template, ctu, jinja2, parser_identity, contract_identity, bounds, canonicalizer, parser_bytes, canonicalizer_bytes, requirements_context)
            reports.append(report)
            (reports_dir / f"{slug}.json").write_bytes(canonical_json_bytes(report, newline=True))
            if fail_after_reports is not None and index + 1 >= fail_after_reports:
                raise ContractError("injected analysis failure")
        group = make_candidate_group(reports, policy)
        group_bytes = canonical_json_bytes(group, newline=True)
        require_maximum(len(group_bytes), bounds["candidate_group_json_bytes"], "candidate group byte limit exceeded")
        (stage / "candidate-group.json").write_bytes(group_bytes)
        output.parent.mkdir(parents=True, exist_ok=True)
        hook = (lambda: output.mkdir()) if race_destination else None
        publish(stage, output, bounds["publication_directory_bytes"], hook)
    finally:
        shutil.rmtree(work)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qualification-fail-after-reports", type=int)
    parser.add_argument("--qualification-race-destination", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    install_network_guard()
    try:
        analyze(
            args.output,
            fail_after_reports=args.qualification_fail_after_reports,
            race_destination=args.qualification_race_destination,
        )
        print("PASS: 3 retained sources analyzed and grouped atomically")
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
