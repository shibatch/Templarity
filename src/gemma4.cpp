// SPDX-License-Identifier: Apache-2.0
// Native adaptation of the admitted Google Gemma 4 templates.
// Copyright and source revisions are recorded in fixtures/t6/gemma4/THIRD_PARTY.md.

#include "native_formatter.h"

#include <algorithm>
#include <array>
#include <charconv>
#include <stdexcept>

namespace templarity::native {
namespace {
using core::json::Type;
using core::json::Value;
using Member = std::pair<std::string, Value>;
using Values = std::vector<Value>;
using namespace std::literals;

struct Identity {
  std::size_t size;
  std::string_view sha256;
  Gemma4 variant;
};
constexpr Identity identities[]{
    {18683, "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4", Gemma4::kStandard},
    {18569, "0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5", Gemma4::kEdge},
    {18024, "cb42c167ccc2039c46fd8b2c1cafe906ab84ed2acefbcd7df2e95b74af70dcdc", Gemma4::kStandard},
    {17910, "472791ebcfde2384b8550de09ee5a6286fceb90b30b42bb4fdebf65c1f4fe3a6", Gemma4::kEdge},
};

bool is(const Value *value, Type type) { return value && value->type == type; }
bool absent(const Value *value) { return !value || is(value, Type::kNull); }
const Value *get(const Value *object, std::string_view key) {
  return is(object, Type::kObject) ? object->find(key) : nullptr;
}
std::string_view string(const Value *value) {
  return is(value, Type::kString) ? std::string_view(value->string) : std::string_view{};
}
const Values &array(const Value *value) {
  static const Values empty;
  return is(value, Type::kArray) ? value->array : empty;
}
bool truth(const Value *value) {
  if (absent(value))
    return false;
  switch (value->type) {
  case Type::kBoolean:
    return value->boolean;
  case Type::kInteger:
    return value->integer != 0;
  case Type::kFloat:
    return value->floating != 0.0;
  case Type::kString:
    return !value->string.empty();
  case Type::kArray:
    return !value->array.empty();
  case Type::kObject:
    return !value->object.empty();
  default:
    return false;
  }
}
bool optional(const Value *value, Type type) { return absent(value) || is(value, type); }
bool ascii(std::string_view value) {
  return std::all_of(value.begin(), value.end(),
                     [](char c) { return static_cast<unsigned char>(c) < 0x80; });
}
char fold(char c) { return c >= 'A' && c <= 'Z' ? static_cast<char>(c + ('a' - 'A')) : c; }
std::string upper(std::string_view text) {
  std::string result(text);
  for (char &c : result)
    if (c >= 'a' && c <= 'z')
      c = static_cast<char>(c - ('a' - 'A'));
  return result;
}
std::vector<const Member *> sorted(const Value &value) {
  std::vector<const Member *> result;
  result.reserve(value.object.size());
  for (const auto &member : value.object)
    result.push_back(&member);
  std::stable_sort(result.begin(), result.end(), [](const Member *left, const Member *right) {
    return std::lexicographical_compare(left->first.begin(), left->first.end(),
                                        right->first.begin(), right->first.end(),
                                        [](char a, char b) { return fold(a) < fold(b); });
  });
  return result;
}

bool parameter_metadata(std::string_view name) {
  return name == "description" || name == "type" || name == "properties" || name == "required" ||
         name == "nullable";
}
bool data_domain(const Value &value, const Stop &stop) {
  stop.check();
  for (const auto &item : value.array)
    if (!data_domain(item, stop))
      return false;
  for (const auto &item : value.object)
    if (!ascii(item.first) || !data_domain(item.second, stop))
      return false;
  return true;
}
bool strings(const Value *value, const Stop &stop, bool ascii_only = false) {
  if (!optional(value, Type::kArray))
    return false;
  for (const auto &item : array(value)) {
    stop.check();
    if (!is(&item, Type::kString) || (ascii_only && !ascii(item.string)))
      return false;
  }
  return true;
}
bool properties_domain(const Value *value, bool skip_metadata, const Stop &stop);

bool property_domain(const Value &value, const Stop &stop) {
  const auto *type = get(&value, "type");
  if (!is(type, Type::kString) || !ascii(type->string) ||
      !optional(get(&value, "description"), Type::kString) ||
      !optional(get(&value, "nullable"), Type::kBoolean))
    return false;
  const auto kind = upper(type->string);
  if (kind == "STRING") {
    const auto *choices = get(&value, "enum");
    return !choices || data_domain(*choices, stop);
  }
  if (kind == "ARRAY") {
    const auto *items = get(&value, "items");
    if (!is(items, Type::kObject))
      return true;
    for (const auto &[name, item] : items->object) {
      stop.check();
      if (item.type == Type::kNull)
        continue;
      if (!ascii(name))
        return false;
      if (name == "properties") {
        if (is(&item, Type::kObject) && !properties_domain(&item, false, stop))
          return false;
      } else if (name == "required") {
        if (!strings(&item, stop))
          return false;
      } else if (name == "type") {
        if (is(&item, Type::kString) ? !ascii(item.string) : !strings(&item, stop, true))
          return false;
      } else if (!data_domain(item, stop)) {
        return false;
      }
    }
  }
  if (kind == "OBJECT") {
    const auto *properties = get(&value, "properties");
    return strings(get(&value, "required"), stop) &&
           (is(properties, Type::kObject) ? properties_domain(properties, false, stop)
                                          : properties_domain(&value, true, stop));
  }
  return true;
}

bool properties_domain(const Value *value, bool skip_metadata, const Stop &stop) {
  if (!optional(value, Type::kObject))
    return false;
  if (absent(value))
    return true;
  for (const auto &[name, schema] : value->object) {
    stop.check();
    if (!ascii(name) ||
        ((!skip_metadata || !parameter_metadata(name)) && !property_domain(schema, stop)))
      return false;
  }
  return true;
}

bool tool_domain(const Value &tool, const Stop &stop) {
  const auto *function = get(&tool, "function");
  const auto *params = get(function, "parameters");
  const auto *response = get(function, "response");
  if (!is(get(function, "name"), Type::kString) ||
      !optional(get(function, "description"), Type::kString) || !optional(params, Type::kObject) ||
      !optional(response, Type::kObject))
    return false;
  const auto *kind = get(params, "type");
  if (truth(params) && (!is(kind, Type::kString) || kind->string.empty() || !ascii(kind->string) ||
                        !properties_domain(get(params, "properties"), false, stop) ||
                        !strings(get(params, "required"), stop)))
    return false;
  const auto *response_type = get(response, "type");
  return optional(get(response, "description"), Type::kString) &&
         optional(response_type, Type::kString) && ascii(string(response_type));
}

bool content_domain(const Value *value, bool header, bool tool, const Stop &stop) {
  if (!is(value, Type::kArray))
    return tool ? !value || data_domain(*value, stop) : optional(value, Type::kString);
  for (const auto &part : value->array) {
    stop.check();
    if (!is(&part, Type::kObject))
      return false;
    const auto *kind = get(&part, "type");
    if (!optional(kind, Type::kString))
      return false;
    if (header || string(kind) == "text") {
      const auto *text = get(&part, "text");
      if (!is(text, Type::kString) && !(tool && !text))
        return false;
    }
  }
  return true;
}

bool message_domain(const Value &message, bool first, const Stop &stop) {
  const auto role = string(get(&message, "role"));
  if (role != "user" && role != "assistant" && role != "system" && role != "developer" &&
      role != "tool")
    return false;
  const auto *calls = get(&message, "tool_calls");
  const auto *responses = get(&message, "tool_responses");
  if (!optional(calls, Type::kArray) || !optional(responses, Type::kArray) ||
      !optional(get(&message, "reasoning"), Type::kString) ||
      !optional(get(&message, "reasoning_content"), Type::kString) ||
      !optional(get(&message, "name"), Type::kString) ||
      !optional(get(&message, "tool_call_id"), Type::kString) ||
      !content_domain(get(&message, "content"), first && (role == "system" || role == "developer"),
                      role == "tool", stop))
    return false;
  for (const auto &call : array(calls)) {
    stop.check();
    const auto *fn = get(&call, "function");
    const auto *args = get(fn, "arguments");
    // Non-mapping arguments deliberately reach the template-controlled error.
    if (!is(get(fn, "name"), Type::kString) || !optional(get(&call, "id"), Type::kString) ||
        (is(args, Type::kObject) && !data_domain(*args, stop)))
      return false;
  }
  for (const auto &response : array(responses)) {
    stop.check();
    const auto *body = get(&response, "response");
    if (!is(&response, Type::kObject) || !optional(get(&response, "name"), Type::kString) ||
        !body || !data_domain(*body, stop))
      return false;
  }
  return true;
}

// Python str.strip() whitespace on already validated UTF-8 bytes.
std::size_t whitespace(std::string_view text) {
  if (text.empty())
    return 0;
  const auto b = static_cast<unsigned char>(text.front());
  if (b < 0x80)
    return b == ' ' || (b >= 9 && b <= 13) || (b >= 28 && b <= 31);
  const auto unit = [&text](std::size_t i) { return static_cast<unsigned char>(text[i]) & 63U; };
  if (b < 0xe0U) {
    const unsigned cp = ((b & 31U) << 6U) | unit(1);
    return cp == 0x85U || cp == 0xa0U ? 2U : 0U;
  }
  if (b < 0xf0U) {
    const unsigned cp = ((b & 15U) << 12U) | (unit(1) << 6U) | unit(2);
    return cp == 0x1680U || (cp >= 0x2000U && cp <= 0x200aU) || cp == 0x2028U || cp == 0x2029U ||
                   cp == 0x202fU || cp == 0x205fU || cp == 0x3000U
               ? 3U
               : 0U;
  }
  return 0;
}
std::string_view rtrim(std::string_view text) {
  while (!text.empty()) {
    auto start = text.size() - 1;
    while ((static_cast<unsigned char>(text[start]) & 0xc0U) == 0x80U)
      --start;
    if (whitespace(text.substr(start)) == 0)
      break;
    text = text.substr(0, start);
  }
  return text;
}
std::string_view trim(std::string_view text) {
  while (const auto n = whitespace(text))
    text.remove_prefix(n);
  return rtrim(text);
}

// Use the shortest scientific representation, then apply Python's fixed/exp cutoff.
std::string float_text(double value) {
  std::array<char, 64> data{};
  const auto written =
      std::to_chars(data.data(), data.data() + data.size(), value, std::chars_format::scientific);
  if (written.ec != std::errc{})
    throw std::logic_error("finite Gemma argument formatting");
  const std::string_view scientific(data.data(),
                                    static_cast<std::size_t>(written.ptr - data.data()));
  const auto e = scientific.find('e');
  if (e == std::string_view::npos)
    throw std::logic_error("finite Gemma argument exponent");
  auto exponent = scientific.substr(e + 1);
  if (exponent.front() == '+')
    exponent.remove_prefix(1);
  int power = 0;
  const auto converted = std::from_chars(exponent.data(), exponent.data() + exponent.size(), power);
  if (converted.ec != std::errc{})
    throw std::logic_error("finite Gemma argument exponent");
  if (power < -4 || power >= 16)
    return std::string(scientific);
  auto mantissa = scientific.substr(0, e);
  std::string result;
  if (mantissa.front() == '-') {
    result = "-";
    mantissa.remove_prefix(1);
  }
  std::string digits(mantissa);
  if (digits.size() > 1)
    digits.erase(1, 1);
  const int point = 1 + power;
  if (point <= 0) {
    result += "0.";
    result.append(static_cast<std::size_t>(-point), '0');
    result += digits;
  } else if (static_cast<std::size_t>(point) >= digits.size()) {
    result += digits;
    result.append(static_cast<std::size_t>(point) - digits.size(), '0');
    result += ".0";
  } else {
    digits.insert(static_cast<std::size_t>(point), 1, '.');
    result += digits;
  }
  return result;
}

class Render {
public:
  Render(Gemma4 variant, const Input &input, const Stop &stop)
      : variant_(variant), input_(input), stop_(stop),
        messages_(array(get(&input.context, "messages"))) {}
  std::string run();

private:
  enum class TurnEnd { kOrdinary, kPendingCall, kToolResponse };
  static constexpr std::string_view marker = "CONTINUE_FINAL_MESSAGE_TAG ";
  static constexpr std::string_view quote = "<|\"|>";

  void iterations(std::size_t n = 1) {
    stop_.check();
    if (n > fuel_)
      throw Error{TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_LOOP_ITERATIONS};
    fuel_ -= n;
  }
  static void continuation_error(templarity_v0_2_logical_detail detail) {
    throw Error{TEMPLARITY_V0_2_CATEGORY_CONTINUATION_FAILURE, detail};
  }
  void continuation();
  void finalize();
  std::string_view text(const Value *value) const {
    return value && value == continued_ ? with_marker_ : string(value);
  }
  void put(std::string_view value) { output_.append(value); }
  void quoted(std::string_view value) {
    put(quote);
    put(value);
    put(quote);
  }
  void argument(const Value *value, bool quote_keys);
  void named(const Value &value, bool quote_keys);
  void quoted_list(const Value *items);
  void parameters(const Value &value, bool skip_metadata);
  void schema(const Value &value);
  void declare(const Value &tool);
  void response(std::string_view name, const Value *body);
  void structured_response(std::string_view name, const Values &parts);
  void calls(const Values &calls);
  void following_responses(std::size_t index, const Values &calls, std::size_t next, TurnEnd &end);
  void media(std::string_view type);
  void content(const Value *value, bool assistant);
  void public_text(std::string_view value, bool assistant);

  Gemma4 variant_;
  const Input &input_;
  const Stop &stop_;
  const Values &messages_;
  const Value *continued_ = nullptr;
  std::string with_marker_;
  RenderBuffer output_;
  std::size_t fuel_ = 100000;
};

void Render::continuation() {
  if (!input_.continuation)
    return;
  if (input_.generation_prompt)
    continuation_error(TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_PROMPT);
  if (input_.track_generation)
    continuation_error(TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_TRACKING);
  if (messages_.empty())
    continuation_error(TEMPLARITY_V0_2_DETAIL_FINAL_MESSAGE_MISSING);
  const auto *selected = get(&messages_.back(), "content");
  if (is(selected, Type::kArray)) {
    for (auto it = selected->array.rbegin(); it != selected->array.rend(); ++it) {
      stop_.check();
      if (is(get(&*it, "text"), Type::kString)) {
        continued_ = get(&*it, "text");
        break;
      }
    }
    if (!continued_)
      continuation_error(TEMPLARITY_V0_2_DETAIL_STRUCTURED_TEXT_MISSING);
  } else if (is(selected, Type::kString)) {
    continued_ = selected;
  } else {
    continuation_error(TEMPLARITY_V0_2_DETAIL_SELECTED_FIELD_MISSING);
  }
  with_marker_ = continued_->string;
  with_marker_.append(marker);
}

void Render::finalize() {
  if (!continued_)
    return;
  const std::string_view rendered = output_.text();
  const auto position = rendered.rfind(marker.substr(0, marker.size() - 1));
  if (position == std::string_view::npos ||
      rendered.find(trim(continued_->string)) == rendered.npos)
    continuation_error(TEMPLARITY_V0_2_DETAIL_FINAL_VALUE_NOT_RENDERED);
  output_.truncate(rendered.substr(position, marker.size()) == marker
                       ? position
                       : rtrim(rendered.substr(0, position)).size());
}

void Render::argument(const Value *value, bool quote_keys) {
  if (absent(value)) {
    put("null");
    return;
  }
  switch (value->type) {
  case Type::kString:
    quoted(text(value));
    break;
  case Type::kBoolean:
    put(value->boolean ? "true" : "false");
    break;
  case Type::kInteger:
    put(std::to_string(value->integer));
    break;
  case Type::kFloat:
    put(float_text(value->floating));
    break;
  case Type::kObject:
    put("{");
    named(*value, quote_keys);
    put("}");
    break;
  case Type::kArray: {
    put("[");
    bool first = true;
    for (const auto &item : value->array) {
      iterations();
      if (!first)
        put(",");
      first = false;
      argument(&item, quote_keys);
    }
    put("]");
    break;
  }
  default:
    throw std::logic_error("Gemma argument domain");
  }
}

void Render::named(const Value &value, bool quote_keys) {
  const auto members = sorted(value);
  bool first = true;
  for (const auto *member : members) {
    iterations();
    if (!first)
      put(",");
    first = false;
    if (quote_keys)
      quoted(member->first);
    else
      put(member->first);
    put(":");
    argument(&member->second, quote_keys);
  }
}

void Render::quoted_list(const Value *items) {
  put("[");
  bool first = true;
  for (const auto &item : array(items)) {
    iterations();
    if (!first)
      put(",");
    first = false;
    quoted(text(&item));
  }
  put("]");
}

void Render::parameters(const Value &value, bool skip_metadata) {
  bool first = true;
  for (const auto *member : sorted(value)) {
    iterations();
    if (skip_metadata && parameter_metadata(member->first))
      continue;
    if (!first)
      put(",");
    first = false;
    put(member->first);
    put(":{");
    schema(member->second);
    put("}");
  }
}

void Render::schema(const Value &value) {
  const auto kind = upper(string(get(&value, "type")));
  bool first = true;
  const auto field = [&](std::string_view key) {
    if (!first)
      put(",");
    first = false;
    put(key);
  };
  const auto *description = get(&value, "description");
  if (truth(description)) {
    field("description:");
    quoted(text(description));
  }
  const auto *choices = get(&value, "enum");
  if (kind == "STRING" && truth(choices)) {
    field("enum:");
    argument(choices, true);
  }
  const auto *items = get(&value, "items");
  if (kind == "ARRAY" && is(items, Type::kObject) && truth(items)) {
    field("items:{");
    bool first_item = true;
    for (const auto *member : sorted(*items)) {
      iterations();
      const auto &item = member->second;
      if (item.type == Type::kNull)
        continue;
      if (!first_item)
        put(",");
      first_item = false;
      put(member->first);
      put(":");
      if (member->first == "properties") {
        put("{");
        if (item.type == Type::kObject)
          parameters(item, false);
        put("}");
      } else if (member->first == "required") {
        quoted_list(&item);
      } else if (member->first == "type") {
        if (item.type == Type::kString) {
          quoted(upper(text(&item)));
        } else {
          put("[");
          bool first_type = true;
          for (const auto &alternative : item.array) {
            // The source uses a map filter, not an instrumented Jinja for-loop.
            stop_.check();
            if (!first_type)
              put(",");
            first_type = false;
            quoted(upper(text(&alternative)));
          }
          put("]");
        }
      } else {
        argument(&item, true);
      }
    }
    put("}");
  }
  if (truth(get(&value, "nullable")))
    field("nullable:true");
  if (kind == "OBJECT") {
    field("properties:{");
    const auto *props = get(&value, "properties");
    if (is(props, Type::kObject))
      parameters(*props, false);
    else
      parameters(value, true);
    put("}");
    const auto *required = get(&value, "required");
    if (truth(required)) {
      field("required:");
      quoted_list(required);
    }
  }
  field("type:");
  quoted(kind);
}

void Render::declare(const Value &tool) {
  const auto *function = get(&tool, "function");
  put("<|tool>declaration:");
  put(text(get(function, "name")));
  put("{description:");
  const auto *description = get(function, "description");
  quoted(is(description, Type::kNull) ? "None"sv : text(description));
  const auto *params = get(function, "parameters");
  if (truth(params)) {
    put(",parameters:{");
    if (const auto *props = get(params, "properties"); truth(props)) {
      put("properties:{");
      parameters(*props, false);
      put("},");
    }
    if (const auto *required = get(params, "required"); truth(required)) {
      put("required:");
      quoted_list(required);
      put(",");
    }
    put("type:");
    quoted(upper(text(get(params, "type"))));
    put("}");
  }
  if (const auto *result = get(function, "response")) {
    put(",response:{");
    if (const auto *desc = get(result, "description"); truth(desc)) {
      put("description:");
      quoted(text(desc));
      put(",");
    }
    if (upper(text(get(result, "type"))) == "OBJECT") {
      put("type:");
      quoted("OBJECT");
      put("}");
    }
  }
  put("}<tool|>");
}

void Render::media(std::string_view type) {
  if (type == "image" || type == "image_url")
    put("<|image|>");
  else if (type == "audio" || type == "input_audio")
    put("<|audio|>");
  else if (type == "video")
    put("<|video|>");
}

void Render::public_text(std::string_view value, bool assistant) {
  if (!assistant) {
    put(trim(value));
    return;
  }
  constexpr auto close = "<channel|>"sv;
  constexpr auto open = "<|channel>"sv;
  if (value.find(close) == value.npos) {
    iterations();
    put(trim(value.substr(0, value.find(open))));
    return;
  }
  std::string visible;
  for (;;) {
    iterations();
    const auto separator = value.find(close);
    const auto section = value.substr(0, separator);
    visible.append(section.substr(0, section.find(open)));
    if (separator == value.npos)
      break;
    value.remove_prefix(separator + close.size());
  }
  put(trim(visible));
}

void Render::content(const Value *value, bool assistant) {
  if (is(value, Type::kString))
    public_text(text(value), assistant);
  for (const auto &part : array(value)) {
    iterations();
    const auto kind = string(get(&part, "type"));
    if (kind == "text")
      public_text(text(get(&part, "text")), assistant);
    else
      media(kind);
  }
}

void Render::response(std::string_view name, const Value *body) {
  put("<|tool_response>response:");
  put(name);
  put("{");
  if (is(body, Type::kObject))
    named(*body, false);
  else {
    put("value:");
    argument(body, false);
  }
  put("}<tool_response|>");
}

void Render::structured_response(std::string_view name, const Values &parts) {
  put("<|tool_response>response:");
  put(name);
  put("{value:");
  put(quote);
  for (const auto &part : parts) {
    iterations();
    if (string(get(&part, "type")) == "text")
      put(text(get(&part, "text")));
  }
  put(quote);
  put("}<tool_response|>");
  for (const auto &part : parts) {
    iterations();
    media(string(get(&part, "type")));
  }
}

void Render::calls(const Values &calls) {
  for (const auto &call : calls) {
    iterations();
    const auto *fn = get(&call, "function");
    const auto *args = get(fn, "arguments");
    put("<|tool_call>call:");
    put(text(get(fn, "name")));
    put("{");
    if (is(args, Type::kObject))
      named(*args, false);
    else if (!is(args, Type::kNull))
      throw Error{TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED,
                  TEMPLARITY_V0_2_DETAIL_RAISED_BY_TEMPLATE};
    put("}<tool_call|>");
  }
}

void Render::following_responses(std::size_t index, const Values &calls, std::size_t next,
                                 TurnEnd &end) {
  for (auto i = index + 1; i < next; ++i) {
    iterations();
    const auto &message = messages_[i];
    auto name = text(get(&message, "name"));
    if (name.empty())
      name = "unknown";
    const auto *id = get(&message, "tool_call_id");
    for (const auto &call : calls) {
      iterations();
      const auto *call_id = get(&call, "id");
      if ((absent(id) && absent(call_id)) ||
          (is(id, Type::kString) && is(call_id, Type::kString) && id->string == call_id->string))
        name = text(get(get(&call, "function"), "name"));
    }
    const auto *body = get(&message, "content");
    if (is(body, Type::kArray))
      structured_response(name, body->array);
    else
      response(name, body);
    end = TurnEnd::kToolResponse;
  }
  // The source iterates the rest of the range even after it has found a non-tool turn.
  iterations(messages_.size() - next);
}

std::string Render::run() {
  stop_.check();
  continuation();
  const bool thinking = truth(get(&input_.context, "enable_thinking"));
  const bool preserve = truth(get(&input_.context, "preserve_thinking"));
  const auto &tools = array(get(&input_.context, "tools"));
  const auto *bos = get(&input_.context, "bos_token");
  put(is(bos, Type::kNull) ? "None"sv : text(bos));

  std::size_t begin = 0;
  const auto first_role = messages_.empty() ? ""sv : string(get(&messages_.front(), "role"));
  const bool header = first_role == "system" || first_role == "developer";
  if (thinking || !tools.empty() || header) {
    put("<|turn>system\n");
    if (thinking)
      put("<|think|>\n");
    if (header) {
      const auto *body = get(&messages_.front(), "content");
      if (is(body, Type::kString))
        put(trim(text(body)));
      for (const auto &part : array(body)) {
        iterations();
        put(trim(text(get(&part, "text"))));
        put(" ");
      }
      begin = 1;
    }
    for (const auto &tool : tools) {
      iterations();
      declare(tool);
    }
    put("<turn|>\n");
  }

  // Linear lookahead while accounting for the exact source's logical loop work.
  const std::size_t size = messages_.size();
  std::size_t last_user = size;
  iterations(size - begin);
  std::vector<std::size_t> next_non_tool(size);
  auto next = size;
  for (auto i = size; i > begin;) {
    stop_.check();
    --i;
    const auto role = string(get(&messages_[i], "role"));
    next_non_tool[i] = next;
    if (role != "tool")
      next = i;
    if (role == "user" && last_user == size)
      last_user = i;
  }
  TurnEnd end = TurnEnd::kOrdinary;
  bool previous_assistant = false;
  for (auto i = begin; i < size; ++i) {
    iterations();
    const auto &message = messages_[i];
    const auto role = string(get(&message, "role"));
    if (role == "tool")
      continue;
    end = TurnEnd::kOrdinary;
    const bool assistant = role == "assistant";
    if (!(assistant && previous_assistant)) {
      put("<|turn>");
      put(assistant ? "model"sv : role);
      put("\n");
    }
    const auto &pending_calls = array(get(&message, "tool_calls"));
    auto reasoning = text(get(&message, "reasoning"));
    if (reasoning.empty())
      reasoning = text(get(&message, "reasoning_content"));
    if (!reasoning.empty() &&
        (last_user == size || i > last_user || (preserve && !pending_calls.empty()))) {
      put("<|channel>thought\n");
      put(reasoning);
      put("\n<channel|>");
    }
    if (!pending_calls.empty()) {
      calls(pending_calls);
      end = TurnEnd::kPendingCall;
    }
    const auto &legacy_results = array(get(&message, "tool_responses"));
    if (!legacy_results.empty()) {
      for (const auto &result : legacy_results) {
        iterations();
        const auto name = text(get(&result, "name"));
        response(name.empty() ? "unknown"sv : name, get(&result, "response"));
      }
      end = TurnEnd::kToolResponse;
    } else if (!pending_calls.empty()) {
      following_responses(i, pending_calls, next_non_tool[i], end);
    }
    const auto prior_size = output_.size();
    content(get(&message, "content"), assistant);
    const bool has_content = output_.size() != prior_size;
    iterations(size - i - 1);
    const auto following = next_non_tool[i];
    const bool same_turn = assistant && following != size &&
                           string(get(&messages_[following], "role")) == "assistant" &&
                           end != TurnEnd::kPendingCall;
    if (end == TurnEnd::kPendingCall)
      put("<|tool_response>");
    else if (!same_turn && !(end == TurnEnd::kToolResponse && !has_content && following == size))
      put("<turn|>\n");
    previous_assistant = assistant;
  }
  if (input_.generation_prompt) {
    if (end == TurnEnd::kOrdinary) {
      put("<|turn>model\n");
      if (variant_ == Gemma4::kStandard && !thinking)
        put("<|channel>thought\n<channel|>");
    } else if (end == TurnEnd::kToolResponse && thinking) {
      put("<|channel>thought\n");
    }
  }
  finalize();
  stop_.check();
  return std::move(output_).finish();
}
} // namespace

bool gemma4_candidate_size(std::size_t bytes) noexcept {
  for (const auto &identity : identities)
    if (identity.size == bytes)
      return true;
  return false;
}

std::optional<Gemma4> gemma4_identity(std::size_t bytes,
                                      const templarity_v0_2_sha256 &digest) noexcept {
  constexpr char hex[] = "0123456789abcdef";
  for (const auto &identity : identities) {
    if (identity.size != bytes)
      continue;
    bool matches = true;
    for (std::size_t i = 0; i < 32; ++i) {
      if (identity.sha256[2 * i] != hex[digest.bytes[i] >> 4U] ||
          identity.sha256[2 * i + 1] != hex[digest.bytes[i] & 15U]) {
        matches = false;
        break;
      }
    }
    if (matches)
      return identity.variant;
  }
  return std::nullopt;
}

bool gemma4_eligible(const Input &input, const Stop &stop) {
  const auto *messages = get(&input.context, "messages");
  const auto *tools = get(&input.context, "tools");
  if (!optional(get(&input.context, "bos_token"), Type::kString) ||
      !optional(get(&input.context, "enable_thinking"), Type::kBoolean) ||
      !optional(get(&input.context, "preserve_thinking"), Type::kBoolean) ||
      (messages && !is(messages, Type::kArray)) || !optional(tools, Type::kArray) ||
      (input.continuation && !input.continuation_field.empty() &&
       input.continuation_field != "content"))
    return false;
  for (const auto &tool : array(tools)) {
    stop.check();
    if (!tool_domain(tool, stop))
      return false;
  }
  bool first = true;
  for (const auto &message : array(messages)) {
    stop.check();
    if (!message_domain(message, first, stop))
      return false;
    first = false;
  }
  return true;
}

Output render_gemma4(Gemma4 variant, const Input &input, const Stop &stop) {
  try {
    // These exact templates contain no generation blocks.
    return {Render(variant, input, stop).run(), {}, std::nullopt};
  } catch (const Error &error) {
    return {{}, {}, error};
  }
}
} // namespace templarity::native
