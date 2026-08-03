#ifndef TEMPLARITY_SRC_FORMATTER_H_INCLUDED
#define TEMPLARITY_SRC_FORMATTER_H_INCLUDED

#include "bounded_output.h"

#include <cstddef>
#include <string_view>

namespace templarity::core {

struct ValidatedTextMessage {
  ValidatedUtf8View role;
  bool content_is_null;
  ValidatedUtf8View content;
};

struct ValidatedRenderInput {
  const ValidatedTextMessage *messages;
  std::size_t message_count;
  bool add_generation_prompt;
  bool continue_final_message;
};

class Formatter {
public:
  virtual ~Formatter() = default;
  virtual Status format(const ValidatedRenderInput &input,
                        BoundedOutput &output) const noexcept = 0;
};

} // namespace templarity::core

#endif
