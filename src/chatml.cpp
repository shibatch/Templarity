// SPDX-License-Identifier: Apache-2.0
// Adapted from the admitted HuggingFaceTB SmolLM3 and Alibaba Cloud Qwen sources.
// See LICENSES/ChatML-NOTICE.txt for exact origin and attribution.

#include "native_text.h"
#include "smollm3_preambles.h"

#include <ctime>
#include <stdexcept>

namespace templarity::native {
namespace {
using namespace std::string_view_literals;
constexpr auto turn_start = "<|im_start|>"sv;
constexpr auto turn_end = "<|im_end|>\n"sv;
constexpr auto assistant_start = "<|im_start|>assistant\n"sv;
constexpr auto thought = "<think>\n\n</think>\n"sv;
constexpr auto qwen_system =
    "You are Qwen, created by Alibaba Cloud. You are a helpful assistant."sv;
constexpr auto tool_instructions = R"qwen(</tools>

For each function call, return a json object with function name and arguments within <tool_call></tool_call> XML tags:
<tool_call>
{"name": <function-name>, "arguments": <args-json-object>}
</tool_call>)qwen"sv;

bool truth(const Value *value) {
  if (!value)
    return false;
  switch (value->type) {
  case Type::kBoolean:
    return value->boolean;
  case Type::kInteger:
    return value->integer != 0;
  case Type::kFloat:
    return value->floating != 0;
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
bool nullable(const Value *value, Type type) {
  return !value || is(value, Type::kNull) || is(value, type);
}
[[noreturn]] void undefined() {
  throw Error{TEMPLARITY_V0_2_CATEGORY_UNDEFINED_USE, TEMPLARITY_V0_2_DETAIL_UNDEFINED_OPERATION};
}
[[noreturn]] void invalid() {
  throw Error{TEMPLARITY_V0_2_CATEGORY_TEMPLATE_EVALUATION,
              TEMPLARITY_V0_2_DETAIL_INVALID_OPERATION};
}

// Python repr of nested strings depends on Unicode printability. Admit just
// ASCII and Latin-1 there; direct interpolation and JSON retain all UTF-8.
bool latin1(std::string_view value) {
  for (std::size_t i = 0; i < value.size(); ++i) {
    const auto byte = static_cast<unsigned char>(value[i]);
    if (byte < 0x80U)
      continue;
    if (byte != 0xc2U && byte != 0xc3U)
      return false;
    ++i;
  }
  return true;
}
bool repr_domain(const Value *value, bool nested, const Stop &stop) {
  if (!value)
    return true;
  if (nested && is(value, Type::kString) && !latin1(value->string))
    return false;
  for (const auto &child : value->array) {
    stop.check();
    if (!repr_domain(&child, true, stop))
      return false;
  }
  for (const auto &[key, child] : value->object) {
    stop.check();
    if (!latin1(key) || !repr_domain(&child, true, stop))
      return false;
  }
  return true;
}

enum class StringForm { kJson, kRepr, kInterpolation };
void quote(RenderBuffer &out, std::string_view value, bool json) {
  const char delimiter = json || value.find('\'') == value.npos || value.find('"') != value.npos
                             ? (json ? '"' : '\'')
                             : '"';
  out.append({&delimiter, 1});
  constexpr char hex[] = "0123456789abcdef";
  std::size_t start = 0;
  for (std::size_t i = 0; i < value.size(); ++i) {
    auto byte = static_cast<unsigned char>(value[i]);
    std::size_t width = 1;
    if (!json && byte >= 0x80U) {
      byte = static_cast<unsigned char>(((byte & 31U) << 6U) |
                                        (static_cast<unsigned char>(value[i + 1]) & 63U));
      width = 2;
    }
    char escaped[] = {'\\', 0, 0, 0, 0, 0};
    std::size_t length = 2;
    if (byte == '\\' || byte == static_cast<unsigned char>(delimiter))
      escaped[1] = static_cast<char>(byte);
    else if (byte == '\n')
      escaped[1] = 'n';
    else if (byte == '\r')
      escaped[1] = 'r';
    else if (byte == '\t')
      escaped[1] = 't';
    else if (json && byte == '\b')
      escaped[1] = 'b';
    else if (json && byte == '\f')
      escaped[1] = 'f';
    else if (byte < 32U || (!json && ((byte >= 127U && byte <= 160U) || byte == 173U))) {
      escaped[1] = json ? 'u' : 'x';
      length = json ? 6U : 4U;
      if (json)
        escaped[2] = escaped[3] = '0';
      escaped[length - 2] = hex[byte >> 4U];
      escaped[length - 1] = hex[byte & 15U];
    } else {
      i += width - 1;
      continue;
    }
    out.append(value.substr(start, i - start));
    out.append({escaped, length});
    start = i + width;
    i += width - 1;
  }
  out.append(value.substr(start));
  out.append({&delimiter, 1});
}

void display(RenderBuffer &output, const Value *value, const Continuation &overlay, StringForm form,
             const Stop &stop) {
  if (!value) {
    if (form == StringForm::kJson)
      invalid();
    return;
  }
  const bool json = form == StringForm::kJson;
  const auto children = json ? StringForm::kJson : StringForm::kRepr;
  switch (value->type) {
  case Type::kNull:
    output.append(json ? "null" : "None");
    break;
  case Type::kBoolean:
    output.append(value->boolean ? (json ? "true" : "True") : (json ? "false" : "False"));
    break;
  case Type::kInteger:
    output.append(std::to_string(value->integer));
    break;
  case Type::kFloat:
    output.append(float_text(value->floating));
    break;
  case Type::kString:
    if (form == StringForm::kInterpolation)
      output.append(overlay.text(value));
    else
      quote(output, overlay.text(value), json);
    break;
  case Type::kArray: {
    output.append("[");
    bool first = true;
    for (const auto &item : value->array) {
      stop.check();
      if (!first)
        output.append(", ");
      first = false;
      display(output, &item, overlay, children, stop);
    }
    output.append("]");
    break;
  }
  case Type::kObject: {
    output.append("{");
    bool first = true;
    for (const auto &[key, item] : value->object) {
      stop.check();
      if (!first)
        output.append(", ");
      first = false;
      quote(output, key, json);
      output.append(": ");
      display(output, &item, overlay, children, stop);
    }
    output.append("}");
    break;
  }
  }
}

std::string_view concatenate(const Value *value, const Continuation &overlay) {
  if (!value)
    undefined();
  if (!is(value, Type::kString))
    invalid();
  return overlay.text(value);
}
void turn(RenderBuffer &output, std::string_view role, std::string_view body) {
  output.append(turn_start);
  output.append(role);
  output.append("\n");
  output.append(body);
  output.append(turn_end);
}

void erase_all(std::string &text, std::string_view needle) {
  // Replace over the original sequence, not across newly joined boundaries.
  std::size_t read = 0;
  std::size_t write = 0;
  for (auto pos = text.find(needle); pos != text.npos; pos = text.find(needle, read)) {
    const auto n = pos - read;
    std::char_traits<char>::move(text.data() + write, text.data() + read, n);
    write += n;
    read = pos + needle.size();
  }
  const auto remaining = text.size() - read;
  std::char_traits<char>::move(text.data() + write, text.data() + read, remaining);
  text.resize(write + remaining);
}

std::string local_date() {
  // The managed worker starts with the C LC_TIME locale. Avoid consulting or
  // changing the host application's locale; use the same local calendar.
  const auto now = std::time(nullptr);
  std::tm local{};
#if defined(_WIN32)
  const bool ok = ::localtime_s(&local, &now) == 0;
#else
  const bool ok = ::localtime_r(&now, &local) != nullptr;
#endif
  if (!ok || local.tm_mon < 0 || local.tm_mon > 11)
    invalid();
  constexpr std::string_view months[]{"January",   "February", "March",    "April",
                                      "May",       "June",     "July",     "August",
                                      "September", "October",  "November", "December"};
  return (local.tm_mday < 10 ? std::string("0") : std::string()) + std::to_string(local.tm_mday) +
         " " + std::string(months[local.tm_mon]) + " " + std::to_string(local.tm_year + 1900);
}

void smol_system(RenderBuffer &output, const Value &root, const Value &first, bool original,
                 bool &thinking, const Continuation &overlay, LoopBudget &loops, const Stop &stop) {
  const bool leading_system = string(get(&first, "role")) == "system";
  const auto source = leading_system ? concatenate(get(&first, "content"), overlay) : ""sv;
  const auto *option = get(&root, "enable_thinking");
  thinking = !option || truth(option);
  if (source.find("/no_think") != source.npos)
    thinking = false;
  else if (source.find("/think") != source.npos)
    thinking = true;
  std::string instructions(source);
  erase_all(instructions, "/no_think");
  erase_all(instructions, "/think");
  instructions.resize(rtrim(instructions).size());
  output.append("<|im_start|>system\n");
  if (source.find("/system_override") != source.npos) {
    erase_all(instructions, "/system_override");
    output.append(rtrim(instructions));
    output.append(turn_end);
    return;
  }
  output.append("## Metadata\n\nKnowledge Cutoff Date: June 2025\nToday Date: ");
  output.append(local_date());
  output.append(thinking ? "\nReasoning Mode: /think\n\n" : "\nReasoning Mode: /no_think\n\n");
  output.append("## Custom Instructions\n\n");
  // Only the original leaves this variable bound to the context when there
  // is no leading system turn. It concatenates it without trimming.
  const auto *custom = original && !leading_system ? get(&root, "custom_instructions") : nullptr;
  const auto visible =
      truth(custom) ? concatenate(custom, overlay) : std::string_view(instructions);
  output.append(visible.empty()
                    ? (thinking ? smollm3::kThinkingInstructions : smollm3::kShortInstructions)
                    : visible);
  output.append("\n\n");
  const auto *tools = get(&root, "tools");
  const auto &xml = array(truth(tools) ? tools : get(&root, "xml_tools"));
  const auto &python = array(get(&root, "python_tools"));
  if (xml.empty() && python.empty())
    return;
  output.append("### Tools\n\n");
  const auto tool_block = [&](const Values &values, std::string_view prefix,
                              std::string_view suffix) {
    if (values.empty())
      return;
    output.append(prefix);
    for (const auto &signature : values) {
      loops.count();
      display(output, &signature, overlay, StringForm::kInterpolation, stop);
      output.append("\n");
    }
    output.append(suffix);
  };
  tool_block(xml, smollm3::kXmlPrelude, smollm3::kXmlInstructions);
  tool_block(python, smollm3::kPythonPrelude, smollm3::kPythonInstructions);
  output.append("\n\n");
  output.append(turn_end);
}

Output render_smol(bool original, const Input &input, const Values &messages,
                   const Continuation &overlay, LoopBudget &loops, const Stop &stop) {
  RenderBuffer output;
  bool thinking = true;
  smol_system(output, input.context, messages.front(), original, thinking, overlay, loops, stop);
  const auto start_assistant = [&] {
    output.append(assistant_start);
    if (!thinking)
      output.append(thought);
  };
  std::vector<templarity_v0_2_generation_span> spans;
  std::size_t regions = 0;
  for (const auto &message : messages) {
    loops.count();
    const auto role = string(get(&message, "role"));
    auto body = overlay.text(get(&message, "content"));
    if (role == "assistant") {
      if (++regions > 8192)
        throw Error{TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                    TEMPLARITY_V0_2_DETAIL_GENERATION_REGIONS};
      const auto start = output.size();
      start_assistant();
      while (!body.empty() && body.front() == '\n')
        body.remove_prefix(1);
      output.append(body);
      output.append(turn_end);
      if (input.track_generation)
        spans.push_back({start, output.size()});
    } else if (role == "user" || role == "tool") {
      turn(output, "user", body);
    }
  }
  if (input.generation_prompt)
    start_assistant();
  overlay.finish(output);
  stop.check();
  return {std::move(output).finish(), std::move(spans), std::nullopt};
}

void qwen_tools(RenderBuffer &output, const Values &tools, const Continuation &overlay,
                LoopBudget &loops, const Stop &stop) {
  output.append(
      "# Tools\n\nYou may call one or more functions to assist with the user query.\n\n"
      "You are provided with function signatures within <tools></tools> XML tags:\n<tools>");
  for (const auto &tool : tools) {
    loops.count();
    output.append("\n");
    display(output, &tool, overlay, StringForm::kJson, stop);
  }
  output.append("\n");
  output.append(tool_instructions);
  output.append(turn_end);
}

void qwen_call(RenderBuffer &output, const Value &call, bool qwen3, const Continuation &overlay,
               const Stop &stop) {
  const auto *function = get(&call, "function");
  if (!function || (qwen3 && !truth(function)))
    function = &call;
  output.append("<tool_call>\n{\"name\": \"");
  display(output, get(function, "name"), overlay, StringForm::kInterpolation, stop);
  output.append("\", \"arguments\": ");
  const auto *args = get(function, "arguments");
  if (qwen3 && is(args, Type::kString))
    output.append(overlay.text(args));
  else
    display(output, args, overlay, StringForm::kJson, stop);
  output.append("}\n</tool_call>");
}

void begin_tool_reply(RenderBuffer &output, const Values &messages, std::size_t i) {
  if (i == 0 || string(get(&messages[i - 1], "role")) != "tool")
    output.append("<|im_start|>user");
  output.append("\n<tool_response>\n");
}
void end_tool_reply(RenderBuffer &output, const Values &messages, std::size_t i) {
  output.append("\n</tool_response>");
  if (i + 1 == messages.size() || string(get(&messages[i + 1], "role")) != "tool")
    output.append(turn_end);
}

Output render_qwen25(const Input &input, const Values &messages, const Continuation &overlay,
                     LoopBudget &loops, const Stop &stop) {
  RenderBuffer output;
  const bool first_system = string(get(&messages.front(), "role")) == "system";
  const auto *system_content = get(&messages.front(), "content");
  const auto &tools = array(get(&input.context, "tools"));
  if (tools.empty()) {
    turn(output, "system", first_system ? concatenate(system_content, overlay) : qwen_system);
  } else {
    output.append("<|im_start|>system\n");
    if (first_system)
      display(output, system_content, overlay, StringForm::kInterpolation, stop);
    else
      output.append(qwen_system);
    output.append("\n\n");
    qwen_tools(output, tools, overlay, loops, stop);
  }
  for (std::size_t i = 0; i < messages.size(); ++i) {
    loops.count();
    const auto &message = messages[i];
    const auto role = string(get(&message, "role"));
    const auto *content = get(&message, "content");
    const auto &calls = array(get(&message, "tool_calls"));
    if (role == "assistant" && !calls.empty()) {
      output.append("<|im_start|>assistant");
      if (truth(content) || !overlay.text(content).empty()) {
        output.append("\n");
        output.append(concatenate(content, overlay));
      }
      for (const auto &call : calls) {
        loops.count();
        output.append("\n");
        qwen_call(output, call, false, overlay, stop);
      }
      output.append(turn_end);
    } else if (role == "tool") {
      begin_tool_reply(output, messages, i);
      display(output, content, overlay, StringForm::kInterpolation, stop);
      end_tool_reply(output, messages, i);
    } else if (role == "user" || role == "assistant" || (role == "system" && i != 0)) {
      output.append(turn_start);
      output.append(role);
      output.append("\n");
      output.append(concatenate(content, overlay));
      output.append(turn_end);
    }
  }
  if (input.generation_prompt)
    output.append(assistant_start);
  overlay.finish(output);
  stop.check();
  return {std::move(output).finish(), {}, std::nullopt};
}

std::string_view lstrip_lines(std::string_view value) {
  while (!value.empty() && value.front() == '\n')
    value.remove_prefix(1);
  return value;
}
std::string_view rstrip_lines(std::string_view value) {
  while (!value.empty() && value.back() == '\n')
    value.remove_suffix(1);
  return value;
}

Output render_qwen3(bool hybrid, const Input &input, const Values &messages,
                    const Continuation &overlay, LoopBudget &loops, const Stop &stop) {
  RenderBuffer output;
  const bool first_system = string(get(&messages.front(), "role")) == "system";
  const auto *system_content = get(&messages.front(), "content");
  const auto &tools = array(get(&input.context, "tools"));
  if (!tools.empty()) {
    output.append("<|im_start|>system\n");
    if (first_system) {
      output.append(concatenate(system_content, overlay));
      output.append("\n\n");
    }
    qwen_tools(output, tools, overlay, loops, stop);
  } else if (first_system) {
    turn(output, "system", concatenate(system_content, overlay));
  }
  auto last_query = messages.size() - 1;
  if (hybrid) {
    // The hybrid source iterates the entire reverse array, even after a match.
    loops.count(messages.size());
    constexpr auto start = "<tool_response>"sv;
    constexpr auto end = "</tool_response>"sv;
    for (auto i = messages.size(); i != 0;) {
      stop.check();
      --i;
      const auto &message = messages[i];
      const auto *content = get(&message, "content");
      if (string(get(&message, "role")) != "user" || !is(content, Type::kString))
        continue;
      const auto body = overlay.text(content);
      const bool wrapped = body.substr(0, start.size()) == start && body.size() >= end.size() &&
                           body.substr(body.size() - end.size()) == end;
      if (!wrapped) {
        last_query = i;
        break;
      }
    }
  }
  for (std::size_t i = 0; i < messages.size(); ++i) {
    loops.count();
    const auto &message = messages[i];
    const auto role = string(get(&message, "role"));
    auto body = overlay.text(get(&message, "content"));
    if (role == "user" || (role == "system" && i != 0)) {
      turn(output, role, body);
    } else if (role == "tool") {
      begin_tool_reply(output, messages, i);
      output.append(body);
      end_tool_reply(output, messages, i);
    } else if (role == "assistant") {
      output.append(assistant_start);
      if (hybrid) {
        constexpr auto start = "<think>"sv;
        constexpr auto end = "</think>"sv;
        const auto *explicit_reasoning = get(&message, "reasoning_content");
        auto reasoning = string(explicit_reasoning);
        if (!is(explicit_reasoning, Type::kString)) {
          if (const auto first_close = body.find(end); first_close != body.npos) {
            reasoning = rstrip_lines(body.substr(0, first_close));
            if (const auto found = reasoning.rfind(start); found != body.npos)
              reasoning.remove_prefix(found + start.size());
            reasoning = lstrip_lines(reasoning);
            body = lstrip_lines(body.substr(body.rfind(end) + end.size()));
          }
        }
        if (i > last_query && (i + 1 == messages.size() || !reasoning.empty())) {
          output.append("<think>\n");
          output.append(rstrip_lines(lstrip_lines(reasoning)));
          output.append("\n</think>\n\n");
          output.append(lstrip_lines(body));
        } else {
          output.append(body);
        }
      } else {
        output.append(body);
      }
      bool first_call = true;
      for (const auto &call : array(get(&message, "tool_calls"))) {
        loops.count();
        if (!first_call || !body.empty())
          output.append("\n");
        first_call = false;
        qwen_call(output, call, true, overlay, stop);
      }
      output.append(turn_end);
    }
  }
  if (input.generation_prompt) {
    output.append(assistant_start);
    const auto *thinking = get(&input.context, "enable_thinking");
    if (hybrid && is(thinking, Type::kBoolean) && !thinking->boolean)
      output.append("<think>\n\n</think>\n\n");
  }
  overlay.finish(output);
  stop.check();
  return {std::move(output).finish(), {}, std::nullopt};
}
} // namespace

bool chatml_eligible(Formatter formatter, const Input &input, const Stop &stop) {
  const auto *messages = get(&input.context, "messages");
  const auto *tools = get(&input.context, "tools");
  if ((messages && !is(messages, Type::kArray)) || !nullable(tools, Type::kArray))
    return false;
  const auto &turns = array(messages);
  for (const auto &message : turns) {
    stop.check();
    if (!is(&message, Type::kObject))
      return false;
  }
  if (formatter == Formatter::kSmolLM3Original || formatter == Formatter::kSmolLM3Adaptation) {
    if (!turns.empty()) {
      const bool leading_system = string(get(&turns.front(), "role")) == "system";
      if (leading_system && !nullable(get(&turns.front(), "content"), Type::kString))
        return false;
      // The original also consults an unshadowed system_message for its
      // override branch. Leave that input to the generic backend.
      if (formatter == Formatter::kSmolLM3Original && !leading_system &&
          get(&input.context, "system_message"))
        return false;
    }
    const auto *xml = truth(tools) ? tools : get(&input.context, "xml_tools");
    const auto *python = get(&input.context, "python_tools");
    for (const auto *block : {xml, python}) {
      if (!nullable(block, Type::kArray))
        return false;
      for (const auto &signature : array(block)) {
        stop.check();
        if (!repr_domain(&signature, false, stop))
          return false;
      }
    }
    return true;
  }
  for (std::size_t i = 0; i < turns.size(); ++i) {
    stop.check();
    const auto &message = turns[i];
    const auto role = string(get(&message, "role"));
    const auto *body = get(&message, "content");
    if (formatter == Formatter::kQwen25 &&
        (role == "tool" || (i == 0 && role == "system" && truth(tools))) &&
        !repr_domain(body, false, stop))
      return false;
    if (role == "assistant") {
      const auto *calls = get(&message, "tool_calls");
      if (!nullable(calls, Type::kArray))
        return false;
      for (const auto &call : array(calls)) {
        stop.check();
        const auto *function = get(&call, "function");
        const bool qwen3 = formatter != Formatter::kQwen25;
        if (!is(&call, Type::kObject) ||
            (function && !is(function, Type::kObject) && !(qwen3 && is(function, Type::kNull))) ||
            !repr_domain(get(function && (!qwen3 || truth(function)) ? function : &call, "name"),
                         false, stop))
          return false;
      }
    }
  }
  return true;
}

Output render_chatml(Formatter formatter, const Input &input, const Stop &stop) {
  try {
    stop.check();
    const auto &messages = array(get(&input.context, "messages"));
    const Continuation overlay(input, messages, stop);
    if (messages.empty())
      undefined();
    LoopBudget loops(stop);
    if (formatter == Formatter::kSmolLM3Original || formatter == Formatter::kSmolLM3Adaptation)
      return render_smol(formatter == Formatter::kSmolLM3Original, input, messages, overlay, loops,
                         stop);
    if (formatter == Formatter::kQwen25)
      return render_qwen25(input, messages, overlay, loops, stop);
    return render_qwen3(formatter == Formatter::kQwen3Hybrid, input, messages, overlay, loops,
                        stop);
  } catch (const Error &error) {
    return {{}, {}, error};
  }
}
} // namespace templarity::native
