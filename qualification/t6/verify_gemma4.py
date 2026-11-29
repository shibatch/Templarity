#!/usr/bin/env python3
"""Qualify exact Gemma 4 adaptations and the production HF tokenizer handoff."""

from __future__ import annotations

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools/t1_1"))

import admit_linked_source as admission
from common import strict_json_bytes
from verify_derived import PROFILE, digest, msg, pinned_bytes, render_abi, render_reference, require
from verify_legacy_text import load_module


FIXTURES = ROOT / "fixtures/t6/gemma4"
MODELS = {"12b": "standard", "31b": "standard", "26b": "standard", "e2b": "edge", "e4b": "edge"}
EXTERNAL = {"config.json", "generation_config.json", "processor_config.json",
            "tokenizer_config.json", "tokenizer.json"}
MARKERS = (
    "<bos>", "<eos>", "<|turn>", "<turn|>", "<|think|>", "<|channel>", "<channel|>",
    "<|tool>", "<tool|>", "<|tool_call>", "<tool_call|>", "<|tool_response>",
    "<tool_response|>", '<|"|>', "<|image|>", "<|video|>", "<|audio|>",
)
OCCURRENCES = {
    "media-placeholders": {"<|image|>": 2, "<|video|>": 1, "<|audio|>": 2},
    "tool-structured-media": {"<|image|>": 1, "<|video|>": 1, "<|audio|>": 1},
}


def native_boundaries(bos):
    """Return additional cases with effective ABI options and known failures."""
    user = msg("user", "\u3000Café ☕\u2009")
    assistant = msg("assistant", "\u00a0Finish this 世界 \t\n")
    tool_use = msg("assistant", "", tool_calls=[
        {"id": "first", "function": {"name": "one", "arguments": {"b": -0.0, "A": 1e-7, "a": 1e15}}},
        {"id": "second", "function": {"name": "two", "arguments": {"x": 5e-324, "Z": 1e16}}},
    ])
    variables = {"bos_token": bos}
    continuation = {"continuation": "content", "track_generation": False}
    yield ("continue-text", [user, assistant], False, variables, None), continuation
    yield ("continue-structured-text", [
        user, msg("assistant", [{"type": "text", "text": "Café \t\n"}, {"type": "image"}]),
    ], False, variables, None), continuation
    yield ("continue-conflict", [user, assistant], False, variables,
           "ConflictWithGenerationTracking"), {"continuation": True}
    yield ("continue-missing-field", [user, {"role": "assistant"}], False, variables,
           ("ContinuationFailure", "SelectedFieldMissing", 0x1804)), continuation
    yield ("multiple-tool-calls", [
        user, tool_use, msg("tool", "résultat", tool_call_id="second"),
        msg("tool", [], tool_call_id="first"), assistant,
    ], True, variables, None), {}
    yield ("unicode-whitespace-and-missing-content", [
        user, {"role": "assistant"}, msg("user", None), assistant,
    ], True, variables, None), {}
    # 445 turns cost 99680 iterations. Splitting one assistant's thinking
    # text into 320 sections reaches exactly the qualified loop limit.
    messages = [msg("user", "") for _ in range(444)]
    yield ("exact-loop-bound", messages + [msg("assistant", "<channel|>" * 319)],
           True, variables, None), {}
    yield ("one-over-loop-bound", messages + [msg("assistant", "<channel|>" * 320)],
           True, variables, ("ResourceLimit", "LoopIterations", 0x1216)), {}


def cases(bos):
    user = msg("user", " Bonjour, café 世界 👋 ")
    assistant = msg("assistant", "Previous answer. ")
    text = {"type": "text", "text": " A second part. "}
    tool = {"type": "function", "function": {
        "name": "lookup", "description": "Look up café.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Search term", "enum": ["one", "two"]},
            "flags": {"type": "array", "items": {"type": "object", "properties": {
                "verbose": {"type": "boolean"}}, "required": ["verbose"]}},
        }, "required": ["query"]},
        "response": {"type": "object", "description": "Matching items"},
    }}

    def call(arguments, identifier="lookup-1"):
        return {"id": identifier, "type": "function",
                "function": {"name": "lookup", "arguments": arguments}}

    plain_call = msg("assistant", "", tool_calls=[call({"query": "café", "limit": 1.25,
                                                       "flags": [True, False, None, {"z": "yes"}]})])
    answer = msg("tool", "Search complete.", tool_call_id="lookup-1")
    definitions = {"tools": [tool]}
    values = [
        ("default", [user], True, {}, None),
        ("no-generation", [user], False, {}, None),
        ("thinking-generation", [user], True, {"enable_thinking": True}, None),
        ("explicit-null-thinking", [user], True, {"enable_thinking": None}, None),
        ("system", [msg("system", " Be concise. "), user], True, {}, None),
        ("developer-structured", [msg("developer", [text, text]), user], True, {}, None),
        ("no-messages", [], False, {}, None),
        ("multi-turn", [user, assistant, msg("user", "")], True, {}, None),
        ("consecutive-assistant", [user, assistant, msg("assistant", " Another answer. ")], False, {}, None),
        ("structured-parts", [msg("user", [text, {"type": "unknown"}, text])], True, {}, None),
        ("null-user-content", [msg("user", None)], True, {}, None),
        ("strip-inline-reasoning", [
            user, msg("assistant", "<|channel>thought\n private <channel|> public "), user,
        ], True, {}, None),
        ("explicit-reasoning", [user, msg("assistant", "Answer", reasoning="Inspect.")], False, {}, None),
        ("old-reasoning", [
            user, msg("assistant", "Answer", reasoning_content="Old reasoning"), user,
        ], True, {}, None),
        ("preserve-thinking-with-tools", [
            user, dict(plain_call, reasoning_content="Keep the tool reasoning"), answer, user,
        ], True, dict(definitions, preserve_thinking=True), None),
        ("tool-declaration", [user], True, definitions, None),
        ("tool-call-pending", [user, plain_call], True, definitions, None),
        ("tool-call-null-arguments", [
            user, msg("assistant", "", tool_calls=[call(None)]),
        ], True, definitions, None),
        ("tool-call-string-arguments", [
            user, msg("assistant", "", tool_calls=[call('{"query":"not a mapping"}')]),
        ], True, definitions, "TemplateError"),
        ("tool-call-array-arguments", [
            user, msg("assistant", "", tool_calls=[call(["not a mapping"])]),
        ], True, definitions, "TemplateError"),
        ("tool-response-thinking", [user, plain_call, answer], True,
         dict(definitions, enable_thinking=True), None),
        ("tool-response-object", [user, plain_call, msg("tool", {"result": 1}, tool_call_id="lookup-1")],
         True, definitions, "UndefinedError"),
        ("tool-response-empty-object", [user, plain_call, msg("tool", {}, tool_call_id="lookup-1")],
         True, definitions, None),
        ("tool-response-continuation", [
            user, plain_call, answer, msg("tool", "Second result", name="fallback"), assistant,
        ], True, definitions, None),
        ("legacy-tool-response", [
            user, dict(plain_call, tool_responses=[{"name": "lookup", "response": {"z": 1, "a": None}}]),
        ], False, definitions, None),
        ("media-placeholders", [
            msg("user", [text, {"type": "image"}, {"type": "image_url"}, {"type": "video"},
                         {"type": "audio"}, {"type": "input_audio"}, text]),
        ], True, {}, None),
        ("tool-structured-media", [
            user, plain_call, msg("tool", [text, {"type": "image"}, {"type": "audio"},
                                           {"type": "video"}], tool_call_id="lookup-1"),
        ], True, definitions, None),
    ]
    for name, messages, generate, context, error in values:
        yield name, messages, generate, {"bos_token": bos, **context}, error


def verify(inputs, probe, library, managed_root):
    from tokenizers import Tokenizer
    from transformers.utils import chat_template_utils as hf

    lock = json.loads((PROFILE / "environment-lock.json").read_bytes())
    for package in ("transformers", "Jinja2", "MarkupSafe", "tokenizers"):
        require(version(package) == lock["runtime_distributions"][package], f"wrong {package} version")
    profile = json.loads((PROFILE / "profile.json").read_bytes())
    helper = next(item for item in profile["source_authority"]["source_files"]
                  if item["path"].endswith("/utils/chat_template_utils.py"))
    pinned_bytes(Path(hf.__file__), {"bytes": helper["utf8_bytes"], "sha256": helper["sha256"]})

    abi = load_module("t6_gemma_abi", ROOT / "qualification/t4.5.4/verify.py")
    manifest = strict_json_bytes((FIXTURES / "manifest.json").read_bytes())
    require(manifest["schema"] == "templarity.t6-gemma4-adaptations.v1" and
            set(manifest["variants"]) == set(MODELS), "Gemma 4 manifest inventory differs")
    templates = {group: pinned_bytes(FIXTURES / (group + ".jinja"), value).decode()
                 for group, value in manifest["adaptations"].items()}
    reference_tokenizers = {}
    for tag, group in MODELS.items():
        directory = inputs / tag
        evidence = FIXTURES / tag
        item = manifest["variants"][tag]
        require(item["group"] == group, f"{tag}: wrong adaptation group")
        record_bytes = (evidence / "admission-record.json").read_bytes()
        record = strict_json_bytes(record_bytes)
        require((directory / "tree-evidence.json").read_bytes() ==
                (evidence / "tree-evidence.json").read_bytes(), f"{tag}: external tree inventory differs")
        require(admission.validate_record(record, directory) == record_bytes, f"{tag}: admission not canonical")
        origin = record["source"]
        original = pinned_bytes(directory / "chat_template.jinja",
                                {"bytes": origin["decoded_utf8_bytes"],
                                 "sha256": origin["sha256"].removeprefix("sha256:")}).decode()
        adaptation = templates[group]
        adaptation_hash = manifest["adaptations"][group]["sha256"]
        require(adaptation_hash != origin["sha256"].removeprefix("sha256:"),
                f"{tag}: original and adaptation have the same identity")

        external = item["external_inputs"]
        require(set(external) == EXTERNAL, f"{tag}: incomplete external-input inventory")
        name = "tokenizer_config.json"
        config = strict_json_bytes(pinned_bytes(directory / name, external[name]))
        for path in sorted(EXTERNAL - {name}):
            pinned_bytes(directory / path, external[path])
        require(config["bos_token"] == "<bos>" and config["processor_class"] == item["processor_class"],
                f"{tag}: tokenizer or processor identity differs")
        tokenizer_hash = item["external_inputs"]["tokenizer.json"]["sha256"]
        if tokenizer_hash not in reference_tokenizers:
            reference_tokenizers[tokenizer_hash] = Tokenizer.from_file(str(directory / "tokenizer.json"))
        tokenizer = reference_tokenizers[tokenizer_hash]
        rendered = []
        failures = 0
        api = abi.Api(library, managed_root)
        native_api = abi.Api(library, None)
        try:
            checks = [(case, {}) for case in cases(config["bos_token"])]
            checks.extend(native_boundaries(config["bos_token"]))
            for case, options in checks:
                name = case[0]
                if isinstance(case[-1], tuple) or case[-1] == "ConflictWithGenerationTracking":
                    expected, spans = None, None
                else:
                    expected, spans = render_reference(original, "gemma4", case, **options)
                for arm, source, identity in (
                    ("official", original, origin["sha256"].removeprefix("sha256:")),
                    ("adapted", adaptation, adaptation_hash),
                ):
                    try:
                        observed = render_abi(abi, native_api, source, identity, case,
                                              "sha256:" + tokenizer_hash, expected, spans,
                                              policy=abi.NATIVE_ONLY, backend=1, **options)
                        render_abi(abi, api, source, identity, case, "sha256:" + tokenizer_hash,
                                   expected, spans, policy=abi.COMPARE, backend=3, **options)
                    except RuntimeError as exc:
                        raise RuntimeError(f"{tag}/{name}/{arm}: {exc}") from exc
                if case[-1] is not None:
                    failures += 1
                else:
                    if name == "default":
                        suffix = "<|turn>model\n"
                        if group == "standard":
                            suffix += "<|channel>thought\n<channel|>"
                        require(observed.endswith(suffix), f"{tag}: variant generation prefix differs")
                    for marker, count in OCCURRENCES.get(name, {}).items():
                        require(observed.count(marker) == count, f"{tag}/{name}: {marker} occurrence count")
                    rendered.append((name, observed))
            # The original template is known, but this role is outside the native input domain.
            fallback = ("out-of-domain", [msg("observer", "not a native role")], True,
                        {"bos_token": config["bos_token"]}, None)
            expected, spans = render_reference(original, "gemma4", fallback)
            render_abi(abi, api, original, origin["sha256"].removeprefix("sha256:"), fallback,
                       "sha256:" + tokenizer_hash, expected, spans, policy=abi.ALLOW_PYTHON, backend=2)
        finally:
            native_api.release()
            api.release()

        texts = [text for _, text in rendered] + list(MARKERS)
        expected_ids = [tokenizer.encode(text, add_special_tokens=False).ids for text in texts]
        require(all(len(seq) == 1 for seq in expected_ids[-len(MARKERS):]),
                f"{tag}: a reviewed special token is not atomic")
        result = subprocess.run([probe, directory], input=json.dumps(texts), check=True,
                                capture_output=True, text=True, timeout=45)
        names = [name for name, _ in rendered] + list(MARKERS)
        for name, actual, expected in zip(names, json.loads(result.stdout), expected_ids, strict=True):
            require(actual == expected, f"{tag}/{name}: final Vulformer token IDs differ from reference")
        require((len(rendered), failures, len(expected_ids)) == (29, 6, 46),
                f"{tag}: Gemma 4 qualification inventory differs")
        print(f"{tag}: {len(rendered)} byte comparisons, {failures} errors, {len(expected_ids)} host token sequences",
              flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference-inputs", "host-tokenizer-probe", "library", "managed-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    verify(*(path.resolve(strict=True) for path in
             (args.reference_inputs, args.host_tokenizer_probe, args.library, args.managed_root)))
