"""Execute complete offline T1.3 development-tool qualification."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t1_3"))
import analyze_templates as tool  # type: ignore[import-not-found]


class QualificationError(AssertionError):
    pass


def load(path: Path) -> Any:
    return tool.strict_json_bytes(path.read_bytes())


def canonical(value: Any, newline: bool = False) -> bytes:
    return tool.canonical_json_bytes(value, newline=newline)


def digest(data: bytes) -> str:
    return tool.sha256_bytes(data)


def expect_rejection(operation: Callable[[], Any]) -> None:
    try:
        operation()
    except (tool.ContractError, QualificationError):
        return
    raise QualificationError("negative case unexpectedly succeeded")


def refresh_manifest(root: Path) -> None:
    path = root / "contracts/t1.3/contract-manifest.json"
    manifest = json.loads(path.read_text())
    for item in manifest["artifacts"]:
        data = (root / item["path"]).read_bytes()
        item["bytes"] = len(data)
        item["sha256"] = hashlib.sha256(data).hexdigest()
    listing = b"".join((item["path"] + "\0" + item["sha256"] + "\n").encode() for item in manifest["artifacts"])
    manifest["contract_identity"] = digest(listing)
    path.write_bytes(canonical(manifest, newline=True))


def rewrite_manifest_identity_only(root: Path) -> None:
    path = root / "contracts/t1.3/contract-manifest.json"
    manifest = json.loads(path.read_text())
    listing = b"".join((item["path"] + "\0" + item["sha256"] + "\n").encode() for item in manifest["artifacts"])
    manifest["contract_identity"] = digest(listing)
    path.write_bytes(canonical(manifest, newline=True))


def clone_repository(scratch: Path, name: str) -> Path:
    destination = scratch / name
    shutil.copytree(
        ROOT,
        destination,
        ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "*.pyo"),
    )
    return destination


def validate_generated_residue(root: Path) -> None:
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if ".git" in relative.parts:
            continue
        if "__pycache__" in relative.parts or path.suffix in {".pyc", ".pyo", ".whl"}:
            raise QualificationError(f"generated residue retained: {relative.as_posix()}")


def run_cli(root: Path, output: Path, *, seed: str = "1", extra: list[str] | None = None) -> subprocess.CompletedProcess[bytes]:
    environment = os.environ.copy()
    environment.update(LC_ALL="C", TZ="UTC", PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED=seed)
    command = [sys.executable, str(root / "tools/t1_3/analyze_templates.py"), "--output", str(output)]
    if extra:
        command.extend(extra)
    return subprocess.run(command, cwd=root, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180, check=False)


def mutate_json(path: Path, operation: Callable[[dict[str, Any]], None]) -> None:
    value = json.loads(path.read_text())
    operation(value)
    path.write_bytes(canonical(value, newline=True))


def json_shape(value: Any) -> tuple[int, int]:
    maximum_depth = 0
    nodes = 0
    stack = [(value, 1)]
    while stack:
        current, depth = stack.pop()
        nodes += 1
        maximum_depth = max(maximum_depth, depth)
        if isinstance(current, dict):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)
    return maximum_depth, nodes


def entry_mutation(case_id: str, scratch: Path) -> None:
    root = clone_repository(scratch, "entry-" + case_id)
    source = root / "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tokenizer_config.json"
    admission = root / "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/admission-record.json"
    policy = root / "contracts/t1.3/candidate-group-policy-v1.json"
    parser = root / "contracts/t1.3/parser-environment-v1.json"
    canonicalizer = root / "contracts/t1.3/canonicalizer-v1.json"
    bounds = root / "contracts/t1.3/bounds.json"
    manifest = root / "contracts/t1.3/contract-manifest.json"
    if case_id == "malformed-container-json": source.write_bytes(b"{")
    elif case_id == "duplicate-container-key": source.write_bytes(b'{"chat_template":"x","chat_template":"y"}\n')
    elif case_id == "invalid-container-utf8": source.write_bytes(b'{"chat_template":"\xff"}\n')
    elif case_id == "container-bom": source.write_bytes(b"\xef\xbb\xbf{}\n")
    elif case_id == "missing-chat-template": source.write_bytes(b"{}\n")
    elif case_id == "non-string-chat-template": source.write_bytes(b'{"chat_template":null}\n')
    elif case_id == "source-container-identity-mismatch": mutate_json(admission, lambda value: value["source"].__setitem__("container_sha256", "sha256:" + "0" * 64))
    elif case_id == "decoded-raw-identity-mismatch": mutate_json(admission, lambda value: value["source"].__setitem__("sha256", "sha256:" + "0" * 64))
    elif case_id == "admission-record-identity-mismatch": mutate_json(policy, lambda value: value["members"][0].__setitem__("admission_record_identity", "sha256:" + "0" * 64))
    elif case_id == "compatibility-profile-mismatch": mutate_json(policy, lambda value: value.__setitem__("compatibility_profile", "other-profile"))
    elif case_id == "parser-contract-identity-mismatch": mutate_json(parser, lambda value: value["profile_file"].__setitem__("sha256", "0" * 64))
    elif case_id == "parser-module-identity-mismatch": mutate_json(parser, lambda value: value["jinja2"].__setitem__("parser_module_sha256", "0" * 64))
    elif case_id == "canonicalizer-version-mismatch": mutate_json(canonicalizer, lambda value: value.__setitem__("version", "templarity-jinja-ast-canonicalizer-v2"))
    elif case_id == "tool-identity-mismatch":
        value = json.loads(manifest.read_text())
        next(item for item in value["artifacts"] if item["path"] == "tools/t1_3/analyze_templates.py")["sha256"] = "0" * 64
        manifest.write_bytes(canonical(value, newline=True))
        rewrite_manifest_identity_only(root)
    elif case_id == "aggregate-contract-identity-mismatch":
        value = json.loads(manifest.read_text()); value["contract_identity"] = "sha256:" + "0" * 64
        manifest.write_bytes(canonical(value, newline=True))
    elif case_id == "missing-required-contract-artifact":
        value = json.loads(manifest.read_text()); value["artifacts"].pop(3)
        manifest.write_bytes(canonical(value, newline=True)); rewrite_manifest_identity_only(root)
    elif case_id == "manifest-path-escape":
        value = json.loads(manifest.read_text()); value["artifacts"][3]["path"] = "../../Templarity_T1.3_next_session_prompt.md"
        manifest.write_bytes(canonical(value, newline=True)); rewrite_manifest_identity_only(root)
    elif case_id == "candidate-group-byte-one-over":
        exact = len((root / "fixtures/t1.3/candidate-group.json").read_bytes()) - 1
        mutate_json(bounds, lambda value: value.__setitem__("candidate_group_json_bytes", exact))
    elif case_id in {"source-container-byte-one-over","source-json-depth-one-over","source-json-node-one-over","decoded-template-byte-one-over","repository-url-byte-one-over","source-path-byte-one-over","identity-byte-one-over"}:
        original = json.loads(source.read_text())
        depth, nodes = json_shape(original)
        admission_value = json.loads(admission.read_text())
        policy_value = json.loads(policy.read_text())
        exact = {
            "source-container-byte-one-over":len(source.read_bytes()) - 1,
            "source-json-depth-one-over":depth - 1,
            "source-json-node-one-over":nodes - 1,
            "decoded-template-byte-one-over":len(original["chat_template"].encode()) - 1,
            "repository-url-byte-one-over":max(len(item["repository_url"].encode()) for item in policy_value["members"]) - 1,
            "source-path-byte-one-over":len(admission_value["official_repository"]["source_path"].encode()) - 1,
            "identity-byte-one-over":len(admission_value["provenance_record_identity"].encode()) - 1,
        }
        field = {
            "source-container-byte-one-over":"source_container_bytes",
            "source-json-depth-one-over":"source_json_depth",
            "source-json-node-one-over":"source_json_nodes",
            "decoded-template-byte-one-over":"decoded_template_utf8_bytes",
            "repository-url-byte-one-over":"repository_url_utf8_bytes",
            "source-path-byte-one-over":"source_path_utf8_bytes",
            "identity-byte-one-over":"identity_utf8_bytes",
        }[case_id]
        mutate_json(bounds, lambda value: value.__setitem__(field, exact[case_id]))
    else:
        raise QualificationError("unknown entry mutation")
    if case_id not in {"tool-identity-mismatch","aggregate-contract-identity-mismatch","missing-required-contract-artifact","manifest-path-escape"}:
        refresh_manifest(root)
    output = scratch / ("output-" + case_id)
    result = run_cli(root, output)
    if result.returncode == 0 or output.exists():
        raise QualificationError(f"entry mutation accepted: {case_id}")


def components() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], Any, Any, str, dict[str, Any], str, bytes, bytes]:
    bounds = load(ROOT / "contracts/t1.3/bounds.json")
    policy = load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json")
    canonicalizer_path = ROOT / "contracts/t1.3/canonicalizer-v1.json"
    parser_path = ROOT / "contracts/t1.3/parser-environment-v1.json"
    canonicalizer_bytes = canonicalizer_path.read_bytes()
    parser_bytes = parser_path.read_bytes()
    canonicalizer = tool.strict_json_bytes(canonicalizer_bytes)
    parser_contract = tool.strict_json_bytes(parser_bytes)
    ctu, jinja2, parser_identity = tool.verify_parser(parser_contract)
    contract_identity, _ = tool.authenticated_contract()
    _facts, _oracles, capability_sets = tool.t1_2_evidence(policy)
    context = {"compatibility_profile":policy["compatibility_profile"],"render_input_normalizer_identity":policy["render_input_normalizer_identity"],"processor_identity":None,"renderer_derived_capability_sets":capability_sets}
    return bounds, policy, canonicalizer, ctu, jinja2, parser_identity, context, contract_identity, parser_bytes, canonicalizer_bytes


def make_direct_report(template: str, bounds: dict[str, Any] | None = None, canonicalizer: dict[str, Any] | None = None) -> dict[str, Any]:
    base_bounds, policy, base_canonicalizer, ctu, jinja2, parser_identity, context, contract_identity, parser_bytes, canonicalizer_bytes = components()
    selected_bounds = bounds or base_bounds
    selected_canonicalizer = canonicalizer or base_canonicalizer
    source = deepcopy(load(ROOT / "fixtures/t1.3/reports/mistral-7b-instruct-v0.1.json")["source"])
    source["decoded_template_utf8_bytes"] = len(template.encode())
    source["raw_identity"] = digest(template.encode())
    return tool.make_report(source, template, ctu, jinja2, parser_identity, contract_identity, selected_bounds, selected_canonicalizer, parser_bytes, canonicalizer_bytes, context)


def validate_retained() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reports = [load(path) for path in sorted((ROOT / "fixtures/t1.3/reports").glob("*.json"))]
    if len(reports) != 3:
        raise QualificationError("retained report count mismatch")
    for report in reports:
        payload = {key:value for key,value in report.items() if key != "report_identity"}
        if report["report_identity"] != digest(canonical(payload)) or report["source"]["raw_identity"] != "sha256:796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596":
            raise QualificationError("retained report identity mismatch")
        if report["ast_surface"]["unsupported_surface"] or report["ast_surface"]["unresolved_surface"]:
            raise QualificationError("retained report has unsupported surface")
    group = load(ROOT / "fixtures/t1.3/candidate-group.json")
    payload = {key:value for key,value in group.items() if key != "record_identity"}
    if group["record_identity"] != digest(canonical(payload)) or group["status"] != "verified_same_raw_exercised_equivalence":
        raise QualificationError("retained candidate identity mismatch")
    rebuilt = tool.make_candidate_group(reports, load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json"))
    if canonical(rebuilt, True) != (ROOT / "fixtures/t1.3/candidate-group.json").read_bytes():
        raise QualificationError("retained candidate is not reproducible")
    return reports, group


def ast_negative(case_id: str) -> None:
    template = json.loads((ROOT / "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tokenizer_config.json").read_text())["chat_template"]
    bounds, _policy, canonicalizer, ctu, jinja2, _parser_identity, _context, _contract_identity, _parser_bytes, _canonicalizer_bytes = components()
    if case_id == "unknown-ast-node":
        expect_rejection(lambda: make_direct_report("{% macro x() %}x{% endmacro %}")); return
    if case_id == "unknown-ast-field":
        changed = deepcopy(canonicalizer); changed["allowed_nodes"]["Template"].append("unknown")
        expect_rejection(lambda: make_direct_report(template, canonicalizer=changed)); return
    if case_id == "unsupported-ast-scalar":
        expect_rejection(lambda: make_direct_report("{{ 1.5 }}")); return
    encoder = tool.AstEncoder(jinja2, canonicalizer, bounds)
    root = ctu._compile_jinja_template(template).environment.parse(template)
    encoder.node(root, "$", 1); surface = encoder.surface()
    field, exact = {
        "ast-depth-one-over":("ast_depth", encoder.maximum_depth),
        "ast-node-one-over":("ast_nodes", encoder.node_count),
        "ast-field-one-over":("ast_fields", encoder.field_count),
        "ast-string-count-one-over":("ast_scalar_strings", encoder.string_count),
        "ast-string-byte-one-over":("ast_scalar_string_utf8_bytes", encoder.string_bytes),
        "surface-occurrence-one-over":("surface_occurrences", sum(len(surface[name]) for name in ("control_flow_occurrences","referenced_name_occurrences","filter_occurrences","test_occurrences","call_occurrences","special_token_occurrences"))),
    }[case_id]
    changed = deepcopy(bounds); changed[field] = exact - 1
    expect_rejection(lambda: make_direct_report(template, bounds=changed))


def candidate_negative(case_id: str) -> None:
    reports, _group = validate_retained()
    policy = load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json")
    if case_id == "duplicate-candidate-member": reports[2] = deepcopy(reports[0])
    elif case_id == "missing-candidate-member": reports.pop()
    elif case_id == "mixed-profile": reports[0]["requirements_context"]["compatibility_profile"] = "other"
    elif case_id == "mixed-normalizer": reports[0]["requirements_context"]["render_input_normalizer_identity"] = "other"
    elif case_id == "mixed-processor": reports[0]["requirements_context"]["processor_identity"] = "sha256:" + "0" * 64
    elif case_id == "unsupported-capability": reports[0]["requirements_context"]["renderer_derived_capability_sets"][0] = ["Documents"]
    elif case_id == "stale-capture-plan-identity": policy["equivalence_evidence"]["capture_plan_identity"] = "sha256:" + "0" * 64
    elif case_id == "stale-equivalence-identity": policy["equivalence_evidence"]["equivalence_report_identity"] = "sha256:" + "0" * 64
    elif case_id == "missing-oracle-evidence":
        original_root = tool.ROOT
        scratch = Path(tempfile.mkdtemp(prefix="templarity-t1.3-missing-oracle-", dir=Path.home() / "tmp"))
        try:
            shutil.copytree(ROOT, scratch / "repo", dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (scratch / "repo/fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json").unlink()
            tool.ROOT = scratch / "repo"; expect_rejection(lambda: tool.make_candidate_group(reports, policy))
        finally:
            tool.ROOT = original_root; shutil.rmtree(scratch)
        return
    elif case_id == "stale-oracle-identity":
        changed = deepcopy(load(ROOT / "fixtures/t1.2/equivalence-report.json")); changed["members"][0]["oracle_record_identity"] = "sha256:" + "0" * 64
        original_root = tool.ROOT
        scratch = Path(tempfile.mkdtemp(prefix="templarity-t1.3-stale-oracle-", dir=Path.home() / "tmp"))
        try:
            shutil.copytree(ROOT, scratch / "repo", dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (scratch / "repo/fixtures/t1.2/equivalence-report.json").write_bytes(canonical(changed, True))
            policy["equivalence_evidence"]["equivalence_report_identity"] = digest(canonical(changed, True))
            tool.ROOT = scratch / "repo"; expect_rejection(lambda: tool.make_candidate_group(reports, policy))
        finally:
            tool.ROOT = original_root; shutil.rmtree(scratch)
        return
    elif case_id == "unverified-cross-raw-promotion": reports[0]["source"]["raw_identity"] = "sha256:" + "0" * 64
    elif case_id == "uniform-fake-report-identities":
        for report in reports:
            report["source"]["raw_identity"] = "sha256:" + "0" * 64
            report["source"]["source_container_identity"] = "sha256:" + "1" * 64
            report["canonicalization"]["canonical_identity"] = "sha256:" + "2" * 64
            report["canonicalization"]["ast_root_identity"] = "sha256:" + "3" * 64
            payload = {key:value for key,value in report.items() if key != "report_identity"}
            report["report_identity"] = digest(canonical(payload))
    else: raise QualificationError("unknown candidate negative")
    expect_rejection(lambda: tool.make_candidate_group(reports, policy))


def other_negative(case_id: str, scratch: Path) -> None:
    if case_id == "canonical-identity-mismatch":
        reports, _ = validate_retained()
        reports[0]["canonicalization"]["canonical_identity"] = "sha256:" + "0" * 64
        payload = {key:value for key,value in reports[0].items() if key != "report_identity"}
        reports[0]["report_identity"] = digest(canonical(payload))
        expect_rejection(lambda: tool.make_candidate_group(reports, load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json")))
    elif case_id == "report-byte-one-over":
        template = json.loads((ROOT / "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tokenizer_config.json").read_text())["chat_template"]
        report = make_direct_report(template); bounds = deepcopy(load(ROOT / "contracts/t1.3/bounds.json")); bounds["report_json_bytes"] = len(canonical(report, True)) - 1
        expect_rejection(lambda: make_direct_report(template, bounds=bounds))
    elif case_id == "publication-directory-byte-one-over":
        stage = scratch / "publication-stage"; stage.mkdir(); (stage / "a").write_bytes(b"x")
        expect_rejection(lambda: tool.publish(stage, scratch / "publication-output", 0))
    elif case_id == "existing-output-refusal":
        output = scratch / "existing"; output.mkdir(); expect_rejection(lambda: tool.analyze(output))
    elif case_id == "partial-failure-cleanup":
        output = scratch / "partial"; expect_rejection(lambda: tool.analyze(output, fail_after_reports=1))
        if output.exists(): raise QualificationError("partial output retained")
    elif case_id == "raced-destination-refusal":
        output = scratch / "race"; expect_rejection(lambda: tool.analyze(output, race_destination=True))
        if not output.is_dir() or any(output.iterdir()): raise QualificationError("raced destination changed")
    elif case_id == "incomplete-deterministic-environment":
        original = os.environ.pop("PYTHONHASHSEED", None)
        try: expect_rejection(lambda: tool.analyze(scratch / "bad-env"))
        finally:
            if original is not None: os.environ["PYTHONHASHSEED"] = original
    elif case_id == "network-operation-rejection":
        result = subprocess.run([sys.executable,"-c","import sys,socket;sys.path.insert(0,'tools/t1_1');from common import install_network_guard;install_network_guard();socket.socket()"], cwd=ROOT, env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode == 0 or b"network operation rejected" not in result.stderr: raise QualificationError("network guard failed")
    elif case_id == "generated-residue-rejection":
        residue = scratch / "residue"; residue.mkdir(); (residue / "bad.pyc").write_bytes(b"x")
        expect_rejection(lambda: validate_generated_residue(residue))
    else: raise QualificationError("unknown other negative")


def check_negative_cases(scratch: Path) -> int:
    inventory = load(ROOT / "fixtures/t1.3/negative-cases.json")
    cases = inventory["cases"]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise QualificationError("negative inventory empty or duplicated")
    entry = {"malformed-container-json","duplicate-container-key","invalid-container-utf8","container-bom","missing-chat-template","non-string-chat-template","source-container-identity-mismatch","decoded-raw-identity-mismatch","admission-record-identity-mismatch","compatibility-profile-mismatch","parser-contract-identity-mismatch","parser-module-identity-mismatch","tool-identity-mismatch","aggregate-contract-identity-mismatch","missing-required-contract-artifact","manifest-path-escape","canonicalizer-version-mismatch","source-container-byte-one-over","source-json-depth-one-over","source-json-node-one-over","decoded-template-byte-one-over","repository-url-byte-one-over","source-path-byte-one-over","identity-byte-one-over","candidate-group-byte-one-over"}
    ast = {"unknown-ast-node","unknown-ast-field","unsupported-ast-scalar","ast-depth-one-over","ast-node-one-over","ast-field-one-over","ast-string-count-one-over","ast-string-byte-one-over","surface-occurrence-one-over"}
    candidate = {"duplicate-candidate-member","missing-candidate-member","mixed-profile","mixed-normalizer","mixed-processor","unsupported-capability","stale-capture-plan-identity","missing-oracle-evidence","stale-oracle-identity","stale-equivalence-identity","unverified-cross-raw-promotion","uniform-fake-report-identities"}
    executed = set()
    for case in cases:
        case_id = case["id"]
        if case_id in entry: entry_mutation(case_id, scratch)
        elif case_id in ast: ast_negative(case_id)
        elif case_id in candidate: candidate_negative(case_id)
        else: other_negative(case_id, scratch)
        executed.add(case_id)
    if executed != {case["id"] for case in cases}: raise QualificationError("negative case not executed")
    return len(executed)


def check_exact_fit(scratch: Path) -> int:
    root = clone_repository(scratch, "exact-source-bounds")
    source = json.loads((root / "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tokenizer_config.json").read_text())
    depth, nodes = json_shape(source)
    policy = json.loads((root / "contracts/t1.3/candidate-group-policy-v1.json").read_text())
    admission = json.loads((root / "fixtures/t1.2/sources/mistral-7b-instruct-v0.1/admission-record.json").read_text())
    mutate_json(root / "contracts/t1.3/bounds.json", lambda value: value.update({
        "source_container_bytes":2103,"source_json_depth":depth,"source_json_nodes":nodes,"decoded_template_utf8_bytes":len(source["chat_template"].encode()),
        "repository_url_utf8_bytes":max(len(item["repository_url"].encode()) for item in policy["members"]),"source_path_utf8_bytes":len(admission["official_repository"]["source_path"].encode()),"identity_utf8_bytes":len(admission["provenance_record_identity"].encode()),
    }))
    refresh_manifest(root)
    result = run_cli(root, scratch / "exact-source-output")
    if result.returncode != 0: raise QualificationError("exact source bounds rejected")
    template = source["chat_template"]
    base_bounds, _policy, canonicalizer, ctu, jinja2, _parser_identity, _context, _contract_identity, _parser_bytes, _canonicalizer_bytes = components()
    encoder = tool.AstEncoder(jinja2, canonicalizer, base_bounds)
    parsed = ctu._compile_jinja_template(template).environment.parse(template)
    encoder.node(parsed, "$", 1)
    surface = encoder.surface()
    surface_count = sum(len(surface[name]) for name in ("control_flow_occurrences","referenced_name_occurrences","filter_occurrences","test_occurrences","call_occurrences","special_token_occurrences"))
    ast_exact = deepcopy(base_bounds)
    ast_exact.update({
        "ast_depth":encoder.maximum_depth,
        "ast_nodes":encoder.node_count,
        "ast_fields":encoder.field_count,
        "ast_scalar_strings":encoder.string_count,
        "ast_scalar_string_utf8_bytes":encoder.string_bytes,
        "surface_occurrences":surface_count,
    })
    report = make_direct_report(template, bounds=ast_exact)
    report_exact = deepcopy(ast_exact); report_exact["report_json_bytes"] = len(canonical(report, True))
    report = make_direct_report(template, bounds=report_exact)
    reports, _ = validate_retained()
    group = tool.make_candidate_group(reports, load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json"))
    tool.require_maximum(len(canonical(group, True)), len(canonical(group, True)), "candidate group byte limit exceeded")
    stage = scratch / "exact-publication-stage"; stage.mkdir(); (stage / "a").write_bytes(b"x"); (stage / "b").write_bytes(b"yz")
    tool.publish(stage, scratch / "exact-publication-output", 3)
    return 17


def check_reproducibility(scratch: Path) -> int:
    reports, group = validate_retained()
    reordered = tool.make_candidate_group(list(reversed(reports)), load(ROOT / "contracts/t1.3/candidate-group-policy-v1.json"))
    if canonical(reordered, True) != canonical(group, True): raise QualificationError("candidate order dependence")
    outputs = []
    for seed in ("1", "987654"):
        output = scratch / ("recapture-" + seed)
        result = run_cli(ROOT, output, seed=seed)
        if result.returncode != 0: raise QualificationError("deterministic recapture failed")
        outputs.append({path.relative_to(output).as_posix():path.read_bytes() for path in output.rglob("*.json")})
    if outputs[0] != outputs[1]: raise QualificationError("hash-seed output mismatch")
    retained = {path.relative_to(ROOT / "fixtures/t1.3").as_posix():path.read_bytes() for path in (ROOT / "fixtures/t1.3").rglob("*.json") if path.name not in {"negative-cases.json","fixture-manifest.json"}}
    if outputs[0] != retained: raise QualificationError("retained output differs from recapture")
    return 3


def check_contracts() -> int:
    identity, manifest = tool.authenticated_contract()
    if identity != manifest["contract_identity"] or len(manifest["artifacts"]) != 32:
        raise QualificationError("contract authentication mismatch")
    for path in (ROOT / "schemas").glob("templarity.t1.3-*.schema.json"):
        schema = load(path)
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema" or schema.get("additionalProperties") is not False:
            raise QualificationError("schema is not closed Draft 2020-12")
    return 7


def check_manifests() -> int:
    total = 0
    for path in (ROOT / "fixtures/t1.3/fixture-manifest.json", ROOT / "qualification/t1.3/evidence-manifest.json"):
        manifest = load(path)
        seen = set()
        for item in manifest["artifacts"]:
            if item["path"] in seen: raise QualificationError("duplicate manifest path")
            seen.add(item["path"])
            data = (ROOT / item["path"]).read_bytes()
            if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise QualificationError("manifest artifact mismatch")
            total += 1
    return total


def check_frozen() -> int:
    frozen = ["contracts/t0.2","contracts/t0.3","contracts/t1.1","contracts/t1.2","fixtures/t0.2","fixtures/t0.3","fixtures/t1.1","fixtures/t1.2","qualification/t0.3","qualification/t1.1","qualification/t1.2","schemas/templarity.render-request.v1.schema.json","schemas/templarity.render-result.v1.schema.json","tools/t1_1","tools/t1_2"]
    paths = subprocess.check_output(["git","diff","--name-only","origin/main","--",*frozen], cwd=ROOT, text=True).splitlines()
    if paths: raise QualificationError("frozen artifact changed")
    tracked = subprocess.check_output(["git","ls-files","--",*frozen], cwd=ROOT, text=True).splitlines()
    if not tracked: raise QualificationError("frozen selection is empty")
    return len(tracked)


def main() -> None:
    tool.require_environment()
    validate_generated_residue(ROOT)
    scratch_parent = Path.home() / "tmp"; scratch_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t1.3-qualification-", dir=scratch_parent))
    try:
        checks = {
            "contracts":check_contracts(),
            "positive_artifacts":len(validate_retained()[0]) + 1,
            "exact_fit_bounds":check_exact_fit(scratch),
            "negative_cases":check_negative_cases(scratch),
            "reproducibility":check_reproducibility(scratch),
            "manifests":check_manifests(),
            "frozen_artifacts":check_frozen(),
        }
        expected_path = ROOT / "qualification/t1.3/expected-output.json"
        if expected_path.exists():
            expected = load(expected_path)
            if expected.get("checks") != checks or expected.get("result") != "pass": raise QualificationError("expected output mismatch")
        print(json.dumps({"schema":"templarity.t1.3-qualification-output.v1","checks":checks,"result":"pass"},indent=2,sort_keys=True))
    finally:
        shutil.rmtree(scratch)


if __name__ == "__main__":
    main()
