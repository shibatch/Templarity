// SPDX-License-Identifier: Apache-2.0
// Adapted from the three admitted Mistral AI instruction templates. See LICENSES/ChatML-NOTICE.txt.

#include "native_text.h"

namespace templarity::native {
namespace {
std::string_view operand(const Value *value, const Continuation &continuation) {
  if (!value)
    throw Error{TEMPLARITY_V0_2_CATEGORY_UNDEFINED_USE, TEMPLARITY_V0_2_DETAIL_UNDEFINED_OPERATION};
  if (!is(value, Type::kString))
    throw Error{TEMPLARITY_V0_2_CATEGORY_TEMPLATE_EVALUATION,
                TEMPLARITY_V0_2_DETAIL_INVALID_OPERATION};
  return continuation.text(value);
}
} // namespace

bool mistral_eligible(const Input &input, const Stop &stop) {
  const auto *messages = get(&input.context, "messages");
  const auto *bos = get(&input.context, "bos_token");
  if ((messages && !is(messages, Type::kArray)) ||
      (bos && !is(bos, Type::kString) && !is(bos, Type::kNull)))
    return false;
  for (const auto &message : array(messages)) {
    stop.check();
    if (!is(&message, Type::kObject))
      return false;
  }
  return true;
}

Output render_mistral(const Input &input, const Stop &stop) {
  try {
    stop.check();
    const auto &messages = array(get(&input.context, "messages"));
    const Continuation continuation(input, messages, stop);
    if (messages.empty())
      throw Error{TEMPLARITY_V0_2_CATEGORY_UNDEFINED_USE,
                  TEMPLARITY_V0_2_DETAIL_UNDEFINED_OPERATION};
    const bool system = string(get(&messages.front(), "role")) == "system";
    // A leading system turn assigns the variable, even when its content
    // is missing. Otherwise the template uses a caller-provided variable.
    const auto *system_message = system ? get(&messages.front(), "content")
                                        : get(&input.context, "system_message");
    const auto *bos = get(&input.context, "bos_token");
    RenderBuffer output;
    output.append(is(bos, Type::kNull) ? std::string_view("None") : string(bos));
    LoopBudget loops(stop);
    const std::size_t begin = system ? 1 : 0;
    for (auto i = begin; i < messages.size(); ++i) {
      loops.count();
      const auto role = string(get(&messages[i], "role"));
      const bool user = role == "user";
      if (user != ((i - begin) % 2 == 0) || (!user && role != "assistant"))
        throw Error{TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED,
                    TEMPLARITY_V0_2_DETAIL_RAISED_BY_TEMPLATE};
      const auto *content = get(&messages[i], "content");
      if (user) {
        output.append(" [INST] ");
        if (i == begin && system_message) {
          output.append(operand(system_message, continuation));
          output.append("\n\n");
        }
        output.append(operand(content, continuation));
        output.append(" [/INST]");
      } else {
        output.append(" ");
        output.append(operand(content, continuation));
        output.append(operand(get(&input.context, "eos_token"), continuation));
      }
    }
    continuation.finish(output);
    stop.check();
    // The exact shared legacy template ignores add_generation_prompt and has no generation block.
    return {std::move(output).finish(), {}, std::nullopt};
  } catch (const Error &error) {
    return {{}, {}, error};
  }
}
} // namespace templarity::native
