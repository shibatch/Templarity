import hashlib
import importlib.metadata
import json
import locale
import os
import platform
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import jinja2
import markupsafe
import transformers
from jinja2.exceptions import SecurityError, TemplateError, UndefinedError
from transformers.processing_utils import ProcessorMixin
from transformers.tokenization_utils_base import PreTrainedTokenizerBase
from transformers.utils import chat_template_utils as ctu


EXPECTED_FILES = {
    "utils/chat_template_utils.py": "3125114cf05646e7bc526ec30a6838da15bc9aa4591e42527e1012eaca3d276d",
    "tokenization_utils_base.py": "97341112deb0fddb89aeba99289f30f75bdc126530e43e2544a673d0df826df3",
    "processing_utils.py": "77386cb128481c3bc5bd330f6a6687d69822e9eacb8072d2f3c3fc930f426483",
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exception_name(call):
    try:
        call()
    except Exception as error:
        return type(error).__name__
    return None


class TokenizerHarness:
    get_chat_template = PreTrainedTokenizerBase.get_chat_template
    apply_chat_template = PreTrainedTokenizerBase.apply_chat_template

    def __init__(self, chat_template):
        self.chat_template = chat_template
        self.special_tokens_map = {}


class ProcessorHarness:
    apply_chat_template = ProcessorMixin.apply_chat_template
    valid_processor_kwargs = SimpleNamespace(_defaults={"audio_kwargs": {}})

    def __init__(self, chat_template):
        self.chat_template = chat_template
        self.tokenizer = SimpleNamespace(special_tokens_map={}, bos_token=None)


def probe():
    compiled = ctu._compile_jinja_template("{{ value }}")
    environment = compiled.environment

    installed_files = {}
    root = Path(transformers.__file__).parent
    for relative, expected_hash in EXPECTED_FILES.items():
        path = root / relative
        actual_hash = sha256(path)
        assert actual_hash == expected_hash
        installed_files[relative] = {"bytes": path.stat().st_size, "sha256": actual_hash}

    undefined_empty = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        chat_template="{{ missing }}",
    )[0][0]
    undefined_falsey = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        chat_template="{% if missing %}true{% else %}false{% endif %}",
    )[0][0]
    undefined_arithmetic = exception_name(
        lambda: ctu.render_jinja_template(
            conversations=[[{"role": "user", "content": "x"}]],
            chat_template="{{ missing + 1 }}",
        )
    )

    whitespace = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        chat_template="A\n{% if true %}\nB\n{% endif %}\nC",
    )[0][0]
    unicode_json = environment.filters["tojson"]({"z": "雪", "a": 1})
    sorted_compact_json = environment.filters["tojson"](
        {"z": "雪", "a": 1}, separators=(",", ":"), sort_keys=True
    )
    ordered_items = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        chat_template="{% for key, value in data.items() %}{{ key }}={{ value }};{% endfor %}",
        data={"z": 1, "a": 2},
    )[0][0]
    method_output = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        chat_template=(
            "{{ ' x '.strip() }}|{{ 'a,b'.split(',')|join(':') }}|"
            "{{ 'abc'.startswith('a') }}|{{ {'a': 1}.items()|list|length }}"
        ),
    )[0][0]
    mutation_error = exception_name(
        lambda: ctu.render_jinja_template(
            conversations=[[{"role": "user", "content": "x"}]],
            chat_template="{{ values.append(2) }}",
            values=[1],
        )
    )
    explicit_exception = exception_name(
        lambda: ctu.render_jinja_template(
            conversations=[[{"role": "user", "content": "x"}]],
            chat_template="{{ raise_exception('stop') }}",
        )
    )
    generated, indices = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        chat_template="pre{% generation %}雪x{% endgeneration %}post",
        return_assistant_tokens_mask=True,
    )

    tokenizer_templates = {"default": "DEFAULT", "tool_use": "TOOLS", "other": "OTHER"}
    tokenizer = TokenizerHarness(tokenizer_templates)
    tokenizer_selection = {
        "implicit_without_tools": tokenizer.get_chat_template(None, None),
        "implicit_with_empty_tools": tokenizer.get_chat_template(None, []),
        "explicit_name": tokenizer.get_chat_template("other", None),
        "explicit_non_name_is_source": tokenizer.get_chat_template("LITERAL", None),
        "no_default_error": exception_name(
            lambda: TokenizerHarness({"a": "A", "b": "B"}).get_chat_template(None, None)
        ),
        "missing_single_error": exception_name(lambda: TokenizerHarness(None).get_chat_template(None, None)),
    }

    processor_selection = {
        "implicit_with_default": ProcessorHarness(tokenizer_templates).apply_chat_template(
            [{"role": "user", "content": "x"}], tokenize=False
        ),
        "explicit_name": ProcessorHarness(tokenizer_templates).apply_chat_template(
            [{"role": "user", "content": "x"}], chat_template="other", tokenize=False
        ),
        "no_default_error": exception_name(
            lambda: ProcessorHarness({"a": "A", "b": "B"}).apply_chat_template(
                [{"role": "user", "content": "x"}], tokenize=False
            )
        ),
    }

    normalized_conversation = [
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "opaque:image-0"}},
                {"type": "text", "text": "hello"},
            ],
        }
    ]
    normalized_render = ProcessorHarness(
        "{% for block in messages[0].content %}{{ block.type }}"
        "{% if block.url is defined %}={{ block.url }}{% endif %};{% endfor %}"
    ).apply_chat_template(normalized_conversation, tokenize=False)

    generation_prompt = TokenizerHarness(
        "{{ messages[0].content }}{% if add_generation_prompt %}|GEN{% endif %}"
    ).apply_chat_template(
        [{"role": "user", "content": "hello"}], add_generation_prompt=True, tokenize=False
    )
    continued = TokenizerHarness("{{ messages[-1].content }}").apply_chat_template(
        [{"role": "assistant", "content": "prefix  "}], continue_final_message=True, tokenize=False
    )
    option_conflict = exception_name(
        lambda: TokenizerHarness("{{ messages[-1].content }}").apply_chat_template(
            [{"role": "assistant", "content": "prefix"}],
            continue_final_message=True,
            add_generation_prompt=True,
            tokenize=False,
        )
    )
    continue_missing_field = exception_name(
        lambda: TokenizerHarness("{{ messages[-1].content }}").apply_chat_template(
            [{"role": "assistant", "content": "prefix"}],
            continue_final_message="reasoning_content",
            tokenize=False,
        )
    )
    continue_list = TokenizerHarness(
        "{% for block in messages[-1].content %}{{ block.text }}{% endfor %}"
    ).apply_chat_template(
        [{"role": "assistant", "content": [{"type": "text", "text": "one"}, {"type": "text", "text": "two  "}]}],
        continue_final_message=True,
        tokenize=False,
    )

    def lookup(q: str, limit: int = 1):
        """Look up a value.

        Args:
            q: Query text.
            limit: Maximum results.
        """

    callable_schema = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "x"}]],
        tools=[lookup],
        chat_template="{{ tools|tojson(sort_keys=True) }}",
    )[0][0]
    invalid_tool = exception_name(
        lambda: ctu.render_jinja_template(
            conversations=[[{"role": "user", "content": "x"}]], tools=[object()], chat_template="x"
        )
    )
    invalid_document = exception_name(
        lambda: ctu.render_jinja_template(
            conversations=[[{"role": "user", "content": "x"}]], documents=["bad"], chat_template="x"
        )
    )

    distributions = {
        dist.metadata["Name"]: dist.version
        for dist in importlib.metadata.distributions()
        if dist.metadata.get("Name") is not None
    }

    result = {
        "schema": "templarity.t0.1-probe-result.v1",
        "python": {
            "implementation": platform.python_implementation(),
            "version": platform.python_version(),
            "cache_tag": sys.implementation.cache_tag,
        },
        "platform": {
            "system": platform.system(),
            "machine": platform.machine(),
            "libc": list(platform.libc_ver()),
        },
        "environment": {
            "locale": locale.setlocale(locale.LC_ALL, None),
            "timezone": os.environ.get("TZ"),
            "hash_seed": "explicit-but-excluded-from-identity",
            "distributions": dict(sorted(distributions.items(), key=lambda item: item[0].lower())),
            "optional_presence": {
                "PIL": ctu.is_vision_available(),
                "torch": ctu.is_torch_available(),
            },
        },
        "transformers": {
            "version": transformers.__version__,
            "installed_source_files": installed_files,
        },
        "jinja": {
            "version": importlib.metadata.version("Jinja2"),
            "markupsafe_version": importlib.metadata.version("MarkupSafe"),
            "environment_class": f"{type(environment).__module__}.{type(environment).__name__}",
            "undefined_class": f"{environment.undefined.__module__}.{environment.undefined.__name__}",
            "trim_blocks": environment.trim_blocks,
            "lstrip_blocks": environment.lstrip_blocks,
            "extensions": sorted(environment.extensions),
            "globals": sorted(environment.globals),
            "filters": sorted(environment.filters),
            "tests": sorted(environment.tests),
            "undefined_empty": undefined_empty,
            "undefined_falsey": undefined_falsey,
            "undefined_arithmetic_error": undefined_arithmetic,
            "whitespace_output": whitespace,
            "unicode_json": unicode_json,
            "sorted_compact_json": sorted_compact_json,
            "ordered_items": ordered_items,
            "public_method_output": method_output,
            "known_mutable_method_error": mutation_error,
            "raise_exception_error": explicit_exception,
            "strftime_now_uses_runtime_date": bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", environment.globals["strftime_now"]("%Y-%m-%d"))),
            "generation_output": generated[0],
            "generation_indices": indices[0],
        },
        "wrapper": {
            "tokenizer_selection": tokenizer_selection,
            "processor_selection": processor_selection,
            "processor_normalized_render": normalized_render,
            "processor_normalized_conversation": normalized_conversation,
            "generation_prompt": generation_prompt,
            "continued_string": continued,
            "continued_list": continue_list,
            "mutually_exclusive_options_error": option_conflict,
            "continue_missing_field_error": continue_missing_field,
            "callable_tool_schema": json.loads(callable_schema),
            "invalid_tool_error": invalid_tool,
            "invalid_document_error": invalid_document,
        },
    }
    return result


print(json.dumps(probe(), ensure_ascii=False, sort_keys=True, indent=2))
