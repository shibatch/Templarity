#include "request.h"

#include "checked_arithmetic.h"
#include "sha256.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <limits>
#include <new>
#include <string_view>
#include <unordered_set>

namespace templarity::core {
namespace {

using json::Type;
using json::Value;

constexpr Status kSchema{TEMPLARITY_STATUS_INVALID_REQUEST, TEMPLARITY_DETAIL_REQUEST_SCHEMA};
constexpr Status kSemantic{TEMPLARITY_STATUS_INVALID_REQUEST, TEMPLARITY_DETAIL_REQUEST_SEMANTIC};
constexpr Status kUnsupportedProfile{TEMPLARITY_STATUS_UNSUPPORTED_PROFILE,
                                     TEMPLARITY_DETAIL_UNSUPPORTED_PROFILE};
constexpr Status kUnsupportedNormalizer{TEMPLARITY_STATUS_UNSUPPORTED_NORMALIZER,
                                        TEMPLARITY_DETAIL_UNSUPPORTED_NORMALIZER};
constexpr Status kMissingDefault{TEMPLARITY_STATUS_MISSING_TEMPLATE,
                                 TEMPLARITY_DETAIL_TEMPLATE_MISSING_DEFAULT};
constexpr Status kMissingNamed{TEMPLARITY_STATUS_MISSING_TEMPLATE,
                               TEMPLARITY_DETAIL_TEMPLATE_MISSING_NAMED};

constexpr std::string_view kProfile = "hf-transformers-b3a36037-cpython314-jinja316-v1";
constexpr std::string_view kNoneNormalizer =
    "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:"
    "cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f";
constexpr std::string_view kMediaNormalizer =
    "urn:templarity:normalizer:hft-b3a36037:processor-openai-image-url:v1:sha256:"
    "c1f415d46ee0a5f913e246a15b61888f53185a2882cd731140d60a0434538a9f";

std::uint64_t effective(std::uint64_t configured, std::uint64_t fallback) noexcept {
  return configured == 0 ? fallback : configured;
}

Status limited(bool condition, templarity_detail_code detail) noexcept {
  return condition ? kOk : Status{TEMPLARITY_STATUS_RESOURCE_LIMIT, detail};
}

bool no_nul(std::string_view value) noexcept { return value.find('\0') == std::string_view::npos; }

bool one_of(std::string_view value, std::initializer_list<std::string_view> allowed) noexcept {
  return std::find(allowed.begin(), allowed.end(), value) != allowed.end();
}

bool object_shape(const Value &value, std::initializer_list<std::string_view> required,
                  std::initializer_list<std::string_view> optional = {}) noexcept {
  if (value.type != Type::kObject) {
    return false;
  }
  for (const auto &member : value.object) {
    if (!one_of(member.first, required) && !one_of(member.first, optional)) {
      return false;
    }
  }
  for (const auto name : required) {
    if (value.find(name) == nullptr) {
      return false;
    }
  }
  return true;
}

bool string_is(const Value *value, std::string_view expected) noexcept {
  return value != nullptr && value->type == Type::kString && value->string == expected;
}

bool boolean_or_null(const Value &value) noexcept {
  return value.type == Type::kBoolean || value.type == Type::kNull;
}

bool lowercase_hex(std::string_view value) noexcept {
  return std::all_of(value.begin(), value.end(), [](char item) {
    return (item >= '0' && item <= '9') || (item >= 'a' && item <= 'f');
  });
}

bool simple_identity(std::string_view value, std::string_view category) noexcept {
  const std::string_view prefix = category == "processor" ? "urn:templarity:processor:sha256:"
                                                          : "urn:templarity:tokenizer:sha256:";
  return value.size() == prefix.size() + 64 && value.substr(0, prefix.size()) == prefix &&
         lowercase_hex(value.substr(prefix.size()));
}

bool authenticated_identity(std::string_view value) noexcept {
  constexpr std::string_view prefix = "urn:templarity:";
  constexpr std::string_view separator = ":sha256:";
  if (value.size() > 512 || value.substr(0, prefix.size()) != prefix) {
    return false;
  }
  const std::size_t position = value.find(separator, prefix.size());
  if (position == std::string_view::npos || position == prefix.size() ||
      value.size() != position + separator.size() + 64) {
    return false;
  }
  const auto category = value.substr(prefix.size(), position - prefix.size());
  if (!std::isalnum(static_cast<unsigned char>(category.front())) ||
      !std::all_of(category.begin(), category.end(), [](char item) {
        return (item >= 'a' && item <= 'z') || (item >= '0' && item <= '9') || item == '.' ||
               item == '_' || item == '-';
      })) {
    return false;
  }
  return lowercase_hex(value.substr(position + separator.size()));
}

bool normalizer_identity(std::string_view value) noexcept {
  constexpr std::string_view prefix = "urn:templarity:normalizer:";
  constexpr std::string_view suffix = ":v1:sha256:";
  if (value.size() > 512 || value.substr(0, prefix.size()) != prefix) {
    return false;
  }
  const std::size_t suffix_at = value.rfind(suffix);
  if (suffix_at == std::string_view::npos || value.size() != suffix_at + suffix.size() + 64 ||
      !lowercase_hex(value.substr(suffix_at + suffix.size()))) {
    return false;
  }
  const auto middle = value.substr(prefix.size(), suffix_at - prefix.size());
  const std::size_t split = middle.find(':');
  if (split == std::string_view::npos || split == 0 || split + 1 == middle.size()) {
    return false;
  }
  const auto lexical = [](std::string_view part) {
    return std::isalnum(static_cast<unsigned char>(part.front())) &&
           std::all_of(part.begin(), part.end(), [](char item) {
             return (item >= 'a' && item <= 'z') || (item >= '0' && item <= '9') || item == '.' ||
                    item == '_' || item == '-';
           });
  };
  return lexical(middle.substr(0, split)) && lexical(middle.substr(split + 1));
}

bool profile_lexical(std::string_view value) noexcept {
  return !value.empty() && value.size() <= 512 &&
         std::isalnum(static_cast<unsigned char>(value.front())) &&
         std::all_of(value.begin(), value.end(), [](char item) {
           return (item >= 'a' && item <= 'z') || (item >= '0' && item <= '9') || item == '.' ||
                  item == '_' || item == '-';
         });
}

struct Counters {
  std::uint64_t template_sources = 0;
  std::uint64_t content_blocks = 0;
  std::uint64_t text_values = 0;
  std::uint64_t reasoning_values = 0;
  std::uint64_t tool_calls = 0;
  std::uint64_t tool_results = 0;
  std::uint64_t tool_raw = 0;
  std::uint64_t media_blocks = 0;
  std::uint64_t media_metadata_raw = 0;
  std::uint64_t special_values = 0;
};

bool add(std::uint64_t value, std::uint64_t &target) noexcept {
  return checked_add(target, value, target);
}

class Validator {
public:
  Validator(const templarity_limits_v1 &limits, std::string_view profile)
      : limits_(limits), profile_(profile) {}

  Status run(const Value &root, ValidatedRequest &output) {
    if (!profile_lexical(profile_)) {
      return kSchema;
    }
    if (profile_.size() > effective(limits_.profile_or_authenticated_identity, 512)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT,
              TEMPLARITY_DETAIL_LIMIT_PROFILE_OR_AUTHENTICATED_IDENTITY};
    }
    if (profile_ != kProfile) {
      return kUnsupportedProfile;
    }
    if (!object_shape(root,
                      {"schema", "template", "render_input_normalizer_identity",
                       "processor_identity", "messages", "special_tokens", "tokenizer_identity",
                       "options"},
                      {"response_contract_identity", "tools", "documents"}) ||
        !string_is(root.find("schema"), "templarity.render-request.v1")) {
      return kSchema;
    }
    Status status = template_request(*root.find("template"), root.find("tools") != nullptr,
                                     output.selected_template);
    if (!status.ok()) {
      return status;
    }
    status = identities(root, output);
    if (!status.ok()) {
      return status;
    }
    status = messages(*root.find("messages"));
    if (!status.ok()) {
      return status;
    }
    status = tools(root.find("tools"));
    if (!status.ok()) {
      return status;
    }
    status = documents(root.find("documents"));
    if (!status.ok()) {
      return status;
    }
    status = special_tokens(*root.find("special_tokens"), output);
    if (!status.ok()) {
      return status;
    }
    status = options(*root.find("options"));
    if (!status.ok()) {
      return status;
    }
    status = semantics(root);
    if (!status.ok()) {
      return status;
    }
    output.requirements.compatibility_profile = profile_;
    output.requirements.required_capability_bits = capabilities_;
    output.selected_template.raw_hash = sha256_identity(output.selected_template.source);
    return kOk;
  }

private:
  Status string_limit(const Value &value, std::uint64_t maximum, templarity_detail_code detail,
                      bool empty = true) const noexcept {
    if (value.type != Type::kString || !no_nul(value.string) || (!empty && value.string.empty())) {
      return kSchema;
    }
    return limited(value.string.size() <= maximum, detail);
  }

  Status bounded_name(const Value &value) const noexcept {
    return string_limit(value, effective(limits_.template_name, 256),
                        TEMPLARITY_DETAIL_LIMIT_TEMPLATE_NAME, false);
  }

  Status tool_name(const Value &value) const noexcept {
    return string_limit(value, effective(limits_.tool_or_function_name, 256),
                        TEMPLARITY_DETAIL_LIMIT_TOOL_OR_FUNCTION_NAME, false);
  }

  Status identity(const Value &value, bool (*lexical)(std::string_view)) const noexcept {
    if (value.type != Type::kString || !lexical(value.string)) {
      return kSchema;
    }
    return limited(value.string.size() <= effective(limits_.profile_or_authenticated_identity, 512),
                   TEMPLARITY_DETAIL_LIMIT_PROFILE_OR_AUTHENTICATED_IDENTITY);
  }

  Status template_source(const Value &value) {
    Status status = string_limit(value, effective(limits_.template_source, 4194304),
                                 TEMPLARITY_DETAIL_LIMIT_TEMPLATE_SOURCE);
    if (!status.ok()) {
      return status;
    }
    if (!add(value.string.size(), counters_.template_sources) ||
        counters_.template_sources > effective(limits_.template_sources_total, 8388608)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TEMPLATE_SOURCES_TOTAL};
    }
    return kOk;
  }

  Status template_request(const Value &value, bool tools_present, SelectedTemplateFacts &selected) {
    if (!object_shape(value, {"owner", "bundle", "selection"})) {
      return kSchema;
    }
    const Value *owner = value.find("owner");
    const Value *bundle = value.find("bundle");
    const Value *selection = value.find("selection");
    if (owner->type != Type::kString || !one_of(owner->string, {"tokenizer", "processor"}) ||
        bundle->type != Type::kObject || selection->type != Type::kObject) {
      return kSchema;
    }
    const Value *kind = bundle->find("kind");
    if (string_is(kind, "single")) {
      if (!object_shape(*bundle, {"kind", "source"})) {
        return kSchema;
      }
      Status status = template_source(*bundle->find("source"));
      if (!status.ok()) {
        return status;
      }
      if (1 > effective(limits_.templates, 64)) {
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TEMPLATES};
      }
      if (string_is(selection->find("mode"), "profile_default") &&
          object_shape(*selection, {"mode"})) {
        selected.source = bundle->find("source")->string;
      } else if (string_is(selection->find("mode"), "inline_source") &&
                 object_shape(*selection, {"mode", "source"})) {
        status = template_source(*selection->find("source"));
        if (!status.ok()) {
          return status;
        }
        selected.source = selection->find("source")->string;
      } else {
        return kSchema;
      }
    } else if (string_is(kind, "named")) {
      if (!object_shape(*bundle, {"kind", "candidates"}) ||
          bundle->find("candidates")->type != Type::kArray ||
          bundle->find("candidates")->array.empty()) {
        return kSchema;
      }
      const auto &candidates = bundle->find("candidates")->array;
      if (candidates.size() > effective(limits_.templates, 64)) {
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TEMPLATES};
      }
      std::unordered_set<std::string> names;
      for (const auto &candidate : candidates) {
        if (!object_shape(candidate, {"name", "source"})) {
          return kSchema;
        }
        Status status = bounded_name(*candidate.find("name"));
        if (!status.ok()) {
          return status;
        }
        status = template_source(*candidate.find("source"));
        if (!status.ok()) {
          return status;
        }
        if (!names.insert(candidate.find("name")->string).second) {
          return kSemantic;
        }
      }
      std::string wanted;
      if (string_is(selection->find("mode"), "inline_source") &&
          object_shape(*selection, {"mode", "source"})) {
        Status status = template_source(*selection->find("source"));
        if (!status.ok()) {
          return status;
        }
        selected.source = selection->find("source")->string;
      } else {
        if (string_is(selection->find("mode"), "named") &&
            object_shape(*selection, {"mode", "name"})) {
          Status status = bounded_name(*selection->find("name"));
          if (!status.ok()) {
            return status;
          }
          wanted = selection->find("name")->string;
        } else if (string_is(selection->find("mode"), "profile_default") &&
                   object_shape(*selection, {"mode"})) {
          if (owner->string == "processor") {
            wanted = "default";
          } else {
            const bool has_tool_use =
                std::any_of(candidates.begin(), candidates.end(), [](const Value &candidate) {
                  return candidate.find("name")->string == "tool_use";
                });
            wanted = tools_present && has_tool_use ? "tool_use" : "default";
          }
        } else {
          return kSchema;
        }
        for (const auto &candidate : candidates) {
          if (candidate.find("name")->string == wanted) {
            selected.name = wanted;
            selected.source = candidate.find("source")->string;
            break;
          }
        }
        if (selected.source.empty() && names.find(wanted) == names.end()) {
          return selection->find("mode")->string == "named" ? kMissingNamed : kMissingDefault;
        }
      }
    } else {
      return kSchema;
    }
    return kOk;
  }

  Status identities(const Value &root, ValidatedRequest &output) {
    const Value &normalizer = *root.find("render_input_normalizer_identity");
    Status status = identity(normalizer, normalizer_identity);
    if (!status.ok()) {
      return status;
    }
    if (normalizer.string != kNoneNormalizer && normalizer.string != kMediaNormalizer) {
      return kUnsupportedNormalizer;
    }
    output.requirements.render_input_normalizer_identity = normalizer.string;
    const Value &processor = *root.find("processor_identity");
    if (processor.type == Type::kNull) {
      output.requirements.processor_identity.reset();
    } else {
      status = identity(processor,
                        [](std::string_view value) { return simple_identity(value, "processor"); });
      if (!status.ok()) {
        return status;
      }
      output.requirements.processor_identity = processor.string;
    }
    const Value &tokenizer = *root.find("tokenizer_identity");
    status = identity(tokenizer,
                      [](std::string_view value) { return simple_identity(value, "tokenizer"); });
    if (!status.ok()) {
      return status;
    }
    output.tokenizer_identity = tokenizer.string;
    if (const Value *response = root.find("response_contract_identity")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_RESPONSE_CONTRACT;
      if (response->type == Type::kNull) {
        output.response_contract_identity.reset();
      } else {
        status = identity(*response, authenticated_identity);
        if (!status.ok()) {
          return status;
        }
        output.response_contract_identity = response->string;
      }
    }
    return kOk;
  }

  Status messages(const Value &value) {
    if (value.type != Type::kArray || value.array.empty()) {
      return kSchema;
    }
    if (value.array.size() > effective(limits_.messages, 4096)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_MESSAGES};
    }
    std::unordered_set<std::string> call_ids;
    for (const auto &message : value.array) {
      if (!object_shape(message, {"role"},
                        {"content", "reasoning", "tool_calls", "tool_call_id", "name"})) {
        return kSchema;
      }
      const Value &role = *message.find("role");
      Status status =
          string_limit(role, effective(limits_.role, 32), TEMPLARITY_DETAIL_LIMIT_ROLE, false);
      if (!status.ok()) {
        return status;
      }
      if (!one_of(role.string, {"system", "developer", "user", "assistant", "tool"})) {
        return kSchema;
      }
      if (role.string == "system")
        capabilities_ |= TEMPLARITY_CAPABILITY_SYSTEM;
      if (role.string == "developer")
        capabilities_ |= TEMPLARITY_CAPABILITY_DEVELOPER;
      if (role.string == "tool") {
        capabilities_ |= TEMPLARITY_CAPABILITY_TOOL_RESULTS;
        if (++counters_.tool_results > effective(limits_.tool_results, 4096)) {
          return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TOOL_RESULTS};
        }
      }
      if (const Value *content = message.find("content")) {
        status = content_value(*content);
        if (!status.ok())
          return status;
      }
      if (const Value *reasoning = message.find("reasoning")) {
        capabilities_ |= TEMPLARITY_CAPABILITY_THINKING_INPUT;
        status = reasoning_value(*reasoning);
        if (!status.ok())
          return status;
      }
      if (const Value *calls = message.find("tool_calls")) {
        capabilities_ |= TEMPLARITY_CAPABILITY_TOOL_CALLS;
        status = tool_calls(*calls, call_ids);
        if (!status.ok())
          return status;
      }
      if (const Value *call_id = message.find("tool_call_id")) {
        capabilities_ |= TEMPLARITY_CAPABILITY_TOOL_RESULTS;
        status = call_identifier(*call_id);
        if (!status.ok())
          return status;
      }
      if (const Value *name = message.find("name")) {
        capabilities_ |= TEMPLARITY_CAPABILITY_TOOL_RESULTS;
        status = bounded_name(*name);
        if (!status.ok())
          return status;
      }
    }
    return kOk;
  }

  Status content_value(const Value &value) {
    if (value.type == Type::kNull) {
      capabilities_ |= TEMPLARITY_CAPABILITY_NULL_CONTENT;
      return kOk;
    }
    if (value.type == Type::kString) {
      capabilities_ |= TEMPLARITY_CAPABILITY_STRING_CONTENT;
      Status status = string_limit(value, effective(limits_.text_or_reasoning_value, 4194304),
                                   TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE);
      if (!status.ok())
        return status;
      if (!add(value.string.size(), counters_.text_values) ||
          counters_.text_values > effective(limits_.text_values_total, 12582912)) {
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TEXT_VALUES_TOTAL};
      }
      return kOk;
    }
    if (value.type != Type::kArray)
      return kSchema;
    capabilities_ |= TEMPLARITY_CAPABILITY_STRUCTURED_CONTENT;
    if (value.array.size() > effective(limits_.content_blocks_per_message, 1024)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_CONTENT_BLOCKS_PER_MESSAGE};
    }
    if (!add(value.array.size(), counters_.content_blocks) ||
        counters_.content_blocks > effective(limits_.content_blocks_total, 16384)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_CONTENT_BLOCKS_TOTAL};
    }
    for (const auto &block : value.array) {
      if (string_is(block.find("type"), "text")) {
        if (!object_shape(block, {"type", "text"}))
          return kSchema;
        Status status =
            string_limit(*block.find("text"), effective(limits_.text_or_reasoning_value, 4194304),
                         TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE);
        if (!status.ok())
          return status;
        if (!add(block.find("text")->string.size(), counters_.text_values) ||
            counters_.text_values > effective(limits_.text_values_total, 12582912)) {
          return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TEXT_VALUES_TOTAL};
        }
      } else if (string_is(block.find("type"), "media")) {
        Status status = media_block(block);
        if (!status.ok())
          return status;
      } else {
        return kSchema;
      }
    }
    return kOk;
  }

  Status media_block(const Value &block) {
    if (!object_shape(block, {"type", "media_kind", "media_id", "source_shape"}, {"metadata"})) {
      return kSchema;
    }
    const Value &kind = *block.find("media_kind");
    if (kind.type != Type::kString || !one_of(kind.string, {"image", "video", "audio"})) {
      return kSchema;
    }
    capabilities_ |= kind.string == "image"   ? TEMPLARITY_CAPABILITY_IMAGE_PLACEHOLDER
                     : kind.string == "video" ? TEMPLARITY_CAPABILITY_VIDEO_PLACEHOLDER
                                              : TEMPLARITY_CAPABILITY_AUDIO_PLACEHOLDER;
    const Value &media_id = *block.find("media_id");
    Status status = string_limit(media_id, effective(limits_.media_id, 512),
                                 TEMPLARITY_DETAIL_LIMIT_MEDIA_ID, false);
    if (!status.ok() || media_id.string.substr(0, 4) != "mid:" || media_id.string.size() < 5 ||
        !std::all_of(media_id.string.begin() + 4, media_id.string.end(), [](char item) {
          return std::isalnum(static_cast<unsigned char>(item)) || item == '.' || item == '_' ||
                 item == '-';
        })) {
      return status.ok() ? kSchema : status;
    }
    const Value &shape = *block.find("source_shape");
    if (shape.type != Type::kString ||
        !one_of(shape.string, {"opaque", "image_url", "image", "video", "audio", "input_audio"})) {
      return kSchema;
    }
    if (++counters_.media_blocks > effective(limits_.media_blocks, 16384)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_MEDIA_BLOCKS};
    }
    if (const Value *metadata = block.find("metadata")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION;
      status = ordered_object(*metadata);
      if (!status.ok())
        return status;
      const std::size_t raw = metadata->source_end - metadata->source_begin;
      if (!add(raw, counters_.media_metadata_raw) ||
          counters_.media_metadata_raw > effective(limits_.media_metadata, 8388608)) {
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_MEDIA_METADATA};
      }
    }
    return kOk;
  }

  Status reasoning_value(const Value &value) {
    if (!object_shape(value, {"source", "state"}, {"content"}))
      return kSchema;
    const Value &source = *value.find("source");
    const Value &state = *value.find("state");
    if (source.type != Type::kString ||
        !one_of(source.string, {"reasoning", "reasoning_content", "tagged_assistant_content"}) ||
        state.type != Type::kString) {
      return kSchema;
    }
    if (state.string == "null")
      return value.find("content") == nullptr ? kOk : kSchema;
    if (state.string != "value" || value.find("content") == nullptr)
      return kSchema;
    Status status =
        string_limit(*value.find("content"), effective(limits_.text_or_reasoning_value, 4194304),
                     TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE);
    if (!status.ok())
      return status;
    if (!add(value.find("content")->string.size(), counters_.reasoning_values) ||
        counters_.reasoning_values > effective(limits_.reasoning_values_total, 8388608)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_REASONING_VALUES_TOTAL};
    }
    return kOk;
  }

  Status call_identifier(const Value &value) const noexcept {
    Status status = string_limit(value, effective(limits_.tool_call_id, 512),
                                 TEMPLARITY_DETAIL_LIMIT_TOOL_CALL_ID, false);
    if (!status.ok())
      return status;
    return std::all_of(value.string.begin(), value.string.end(),
                       [](char item) {
                         return std::isalnum(static_cast<unsigned char>(item)) || item == '.' ||
                                item == '_' || item == ':' || item == '-';
                       })
               ? kOk
               : kSchema;
  }

  Status tool_calls(const Value &value, std::unordered_set<std::string> &ids) {
    if (value.type != Type::kArray)
      return kSchema;
    if (!add(value.array.size(), counters_.tool_calls) ||
        counters_.tool_calls > effective(limits_.tool_calls, 4096)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TOOL_CALLS};
    }
    for (const auto &call : value.array) {
      if (!object_shape(call, {"id", "type", "function"}) ||
          !string_is(call.find("type"), "function"))
        return kSchema;
      Status status = call_identifier(*call.find("id"));
      if (!status.ok())
        return status;
      if (!ids.insert(call.find("id")->string).second)
        return kSemantic;
      const Value &function = *call.find("function");
      if (!object_shape(function, {"name", "arguments"}))
        return kSchema;
      status = tool_name(*function.find("name"));
      if (!status.ok())
        return status;
      const Value &arguments = *function.find("arguments");
      if (!object_shape(arguments, {"representation", "value"}))
        return kSchema;
      if (string_is(arguments.find("representation"), "object")) {
        capabilities_ |= TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION;
        status = ordered_object(*arguments.find("value"));
      } else if (string_is(arguments.find("representation"), "json_text")) {
        status = string_limit(*arguments.find("value"),
                              effective(limits_.tool_definitions_and_arguments, 8388608),
                              TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS_AND_ARGUMENTS);
        if (status.ok()) {
          Value nested;
          status = json::parse(arguments.find("value")->string,
                               {static_cast<std::size_t>(effective(limits_.json_nesting, 64)),
                                static_cast<std::size_t>(effective(limits_.json_nodes, 1000000))},
                               nested);
          if (!status.ok() && status.code != TEMPLARITY_STATUS_OUT_OF_MEMORY &&
              status.code != TEMPLARITY_STATUS_INTERNAL_FAILURE)
            status = kSemantic;
        }
      } else {
        return kSchema;
      }
      if (!status.ok())
        return status;
      const std::size_t raw = arguments.source_end - arguments.source_begin;
      if (!add(raw, counters_.tool_raw) ||
          counters_.tool_raw > effective(limits_.tool_definitions_and_arguments, 8388608)) {
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT,
                TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS_AND_ARGUMENTS};
      }
    }
    return kOk;
  }

  Status tools(const Value *value) {
    if (value == nullptr)
      return kOk;
    capabilities_ |= TEMPLARITY_CAPABILITY_TOOL_DEFINITIONS;
    if (value->type != Type::kArray)
      return kSchema;
    if (value->array.size() > effective(limits_.tool_definitions, 1024)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS};
    }
    const std::size_t raw = value->source_end - value->source_begin;
    if (!add(raw, counters_.tool_raw) ||
        counters_.tool_raw > effective(limits_.tool_definitions_and_arguments, 8388608)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT,
              TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS_AND_ARGUMENTS};
    }
    for (const auto &tool : value->array) {
      if (!object_shape(tool, {"type", "function"}) || !string_is(tool.find("type"), "function"))
        return kSchema;
      const Value &function = *tool.find("function");
      if (!object_shape(function, {"name", "parameters"}, {"description"}))
        return kSchema;
      Status status = tool_name(*function.find("name"));
      if (!status.ok())
        return status;
      if (const Value *description = function.find("description")) {
        if (description->type != Type::kNull) {
          status = string_limit(*description, effective(limits_.text_or_reasoning_value, 4194304),
                                TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE);
          if (!status.ok())
            return status;
        }
      }
      capabilities_ |= TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION;
      status = ordered_object(*function.find("parameters"));
      if (!status.ok())
        return status;
    }
    return kOk;
  }

  Status documents(const Value *value) {
    if (value == nullptr)
      return kOk;
    capabilities_ |= TEMPLARITY_CAPABILITY_DOCUMENTS;
    if (value->type != Type::kArray)
      return kSchema;
    if (value->array.size() > effective(limits_.documents, 1024)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_DOCUMENTS};
    }
    if (value->source_end - value->source_begin > effective(limits_.documents_raw_slice, 8388608)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_DOCUMENTS_RAW_SLICE};
    }
    for (const auto &document : value->array) {
      capabilities_ |= TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION;
      Status status = ordered_object(document);
      if (!status.ok())
        return status;
    }
    return kOk;
  }

  Status ordered_object(const Value &value) {
    if (!object_shape(value, {"kind", "members"}) || !string_is(value.find("kind"), "object") ||
        value.find("members")->type != Type::kArray)
      return kSchema;
    const auto &members = value.find("members")->array;
    if (members.size() > effective(limits_.ordered_object_members, 65536)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_MEMBERS};
    }
    std::unordered_set<std::string> names;
    for (const auto &member : members) {
      if (!object_shape(member, {"name", "value"}))
        return kSchema;
      Status status = string_limit(*member.find("name"), effective(limits_.ordered_object_key, 256),
                                   TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_KEY, false);
      if (!status.ok())
        return status;
      if (!names.insert(member.find("name")->string).second)
        return kSemantic;
      status = ordered_value(*member.find("value"));
      if (!status.ok())
        return status;
    }
    return kOk;
  }

  Status ordered_value(const Value &value) {
    switch (value.type) {
    case Type::kNull:
    case Type::kBoolean:
    case Type::kInteger:
      return kOk;
    case Type::kFloat:
      return kSchema;
    case Type::kString:
      return string_limit(value, effective(limits_.text_or_reasoning_value, 4194304),
                          TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE);
    case Type::kArray:
      if (value.array.size() > effective(limits_.ordered_object_members, 65536)) {
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_MEMBERS};
      }
      for (const auto &item : value.array) {
        Status status = ordered_value(item);
        if (!status.ok())
          return status;
      }
      return kOk;
    case Type::kObject:
      return ordered_object(value);
    }
    return kSchema;
  }

  Status special_tokens(const Value &value, ValidatedRequest &output) {
    if (value.type != Type::kArray)
      return kSchema;
    if (value.array.size() > effective(limits_.special_tokens, 1024)) {
      return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKENS};
    }
    std::unordered_set<std::string> names;
    for (const auto &token : value.array) {
      if (!object_shape(token, {"name", "value"}))
        return kSchema;
      Status status = string_limit(*token.find("name"), effective(limits_.special_token_name, 256),
                                   TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_NAME, false);
      if (!status.ok())
        return status;
      if (!names.insert(token.find("name")->string).second)
        return kSemantic;
      const Value &token_value = *token.find("value");
      std::optional<std::string> retained_value;
      if (token_value.type != Type::kNull) {
        status = string_limit(token_value, effective(limits_.special_token_value, 1048576),
                              TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_VALUE);
        if (!status.ok())
          return status;
        if (!add(token_value.string.size(), counters_.special_values) ||
            counters_.special_values > effective(limits_.special_token_values_total, 4194304)) {
          return {TEMPLARITY_STATUS_RESOURCE_LIMIT,
                  TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_VALUES_TOTAL};
        }
        retained_value = token_value.string;
      }
      output.special_tokens.emplace_back(token.find("name")->string, std::move(retained_value));
    }
    return kOk;
  }

  Status options(const Value &value) {
    if (!object_shape(value, {},
                      {"add_generation_prompt", "continue_final_message", "enable_thinking",
                       "preserve_thinking", "reasoning_effort", "model_identity", "current_date",
                       "builtin_tools"}))
      return kSchema;
    if (const Value *item = value.find("add_generation_prompt")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_GENERATION_PROMPT;
      if (!boolean_or_null(*item))
        return kSchema;
    }
    if (const Value *item = value.find("continue_final_message")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_CONTINUE_FINAL_MESSAGE;
      if (item->type != Type::kNull && (!object_shape(*item, {"enabled", "final_field"}) ||
                                        item->find("enabled")->type != Type::kBoolean ||
                                        item->find("final_field")->type != Type::kString ||
                                        !one_of(item->find("final_field")->string,
                                                {"content", "reasoning", "reasoning_content"})))
        return kSchema;
    }
    for (const auto name : {"enable_thinking", "preserve_thinking"}) {
      if (const Value *item = value.find(name)) {
        capabilities_ |= TEMPLARITY_CAPABILITY_THINKING_OPTION;
        if (!boolean_or_null(*item))
          return kSchema;
      }
    }
    if (const Value *item = value.find("reasoning_effort")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_REASONING_EFFORT;
      if (item->type != Type::kNull &&
          (item->type != Type::kString || !one_of(item->string, {"low", "medium", "high"})))
        return kSchema;
    }
    if (const Value *item = value.find("model_identity")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_MODEL_IDENTITY;
      if (item->type != Type::kNull) {
        Status status = identity(*item, authenticated_identity);
        if (!status.ok())
          return status;
      }
    }
    if (const Value *item = value.find("current_date")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_ENVIRONMENT_DATE;
      if (item->type != Type::kNull && !date(item->string))
        return kSchema;
    }
    if (const Value *item = value.find("builtin_tools")) {
      capabilities_ |= TEMPLARITY_CAPABILITY_BUILT_IN_TOOLS;
      if (item->type != Type::kNull) {
        if (item->type != Type::kArray)
          return kSchema;
        if (item->array.size() > effective(limits_.built_in_tools, 256)) {
          return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_BUILT_IN_TOOLS};
        }
        for (const auto &tool : item->array) {
          if (!object_shape(tool, {"name"}, {"configuration"}))
            return kSchema;
          Status status = tool_name(*tool.find("name"));
          if (!status.ok())
            return status;
          if (const Value *configuration = tool.find("configuration")) {
            capabilities_ |= TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION;
            status = ordered_object(*configuration);
            if (!status.ok())
              return status;
          }
        }
      }
    }
    return kOk;
  }

  static bool date(std::string_view value) noexcept {
    if (value.size() != 10 || value[4] != '-' || value[7] != '-')
      return false;
    for (std::size_t index : {0U, 1U, 2U, 3U, 5U, 6U, 8U, 9U})
      if (!std::isdigit(static_cast<unsigned char>(value[index])))
        return false;
    const auto digits = [&value](std::size_t offset, std::size_t count) noexcept {
      int result = 0;
      for (std::size_t index = 0; index < count; ++index)
        result = result * 10 + (value[offset + index] - '0');
      return result;
    };
    const int year = digits(0, 4);
    const int month = digits(5, 2);
    const int day = digits(8, 2);
    if (month < 1 || month > 12 || day < 1)
      return false;
    const bool leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    constexpr std::array<int, 12> days = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    return day <= days[static_cast<std::size_t>(month - 1)] + (month == 2 && leap ? 1 : 0);
  }

  Status semantics(const Value &root) {
    const bool has_media = counters_.media_blocks != 0;
    const bool has_processor = root.find("processor_identity")->type == Type::kString;
    if (has_media != has_processor)
      return kSemantic;
    if (has_media && root.find("render_input_normalizer_identity")->string != kMediaNormalizer)
      return kUnsupportedNormalizer;
    if (!has_media && root.find("render_input_normalizer_identity")->string != kNoneNormalizer)
      return kUnsupportedNormalizer;
    const Value &options_value = *root.find("options");
    const Value *generation = options_value.find("add_generation_prompt");
    const Value *continuation = options_value.find("continue_final_message");
    if (generation && generation->type == Type::kBoolean && generation->boolean && continuation &&
        continuation->type == Type::kObject && continuation->find("enabled")->boolean)
      return kSemantic;
    return kOk;
  }

  const templarity_limits_v1 &limits_;
  std::string profile_;
  Counters counters_;
  std::uint64_t capabilities_ = 0;
};

} // namespace

Status validate_render_request(std::string_view request_json,
                               std::string_view compatibility_profile,
                               const templarity_limits_v1 &limits,
                               ValidatedRequest &output) noexcept {
  output = ValidatedRequest{};
  const std::uint64_t raw_limit = effective(limits.request_json, 16777216);
  if (request_json.size() > raw_limit) {
    return {TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_REQUEST_JSON};
  }
  try {
    output.request_json.assign(request_json);
    Status status = json::parse(output.request_json,
                                {static_cast<std::size_t>(effective(limits.json_nesting, 64)),
                                 static_cast<std::size_t>(effective(limits.json_nodes, 1000000))},
                                output.root);
    if (!status.ok())
      return status;
    return Validator(limits, compatibility_profile).run(output.root, output);
  } catch (const std::bad_alloc &) {
    return kOutOfMemory;
  } catch (...) {
    return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
  }
}

} // namespace templarity::core
