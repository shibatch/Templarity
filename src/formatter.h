#ifndef TEMPLARITY_SRC_FORMATTER_H_INCLUDED
#define TEMPLARITY_SRC_FORMATTER_H_INCLUDED

#include "bounded_output.h"

#include <cstddef>

namespace templarity::core {

enum class Presence { kAbsent, kNull, kValue };

class ValidatedOptionalUtf8 {
public:
  static constexpr ValidatedOptionalUtf8 absent() noexcept {
    return ValidatedOptionalUtf8(Presence::kAbsent, {});
  }
  static constexpr ValidatedOptionalUtf8 null() noexcept {
    return ValidatedOptionalUtf8(Presence::kNull, {});
  }
  static constexpr ValidatedOptionalUtf8 value(ValidatedUtf8View value) noexcept {
    return ValidatedOptionalUtf8(Presence::kValue, value);
  }

  constexpr Presence presence() const noexcept { return presence_; }
  constexpr ValidatedUtf8View value() const noexcept { return value_; }

private:
  constexpr ValidatedOptionalUtf8(Presence presence, ValidatedUtf8View value) noexcept
      : presence_(presence), value_(value) {}

  Presence presence_;
  ValidatedUtf8View value_;
};

struct ValidatedTextMessage {
  ValidatedUtf8View role;
  ValidatedOptionalUtf8 content;
};

struct ValidatedSpecialToken {
  ValidatedUtf8View name;
  ValidatedOptionalUtf8 value;
};

struct ValidatedRenderInput {
  const ValidatedTextMessage *messages;
  std::size_t message_count;
  const ValidatedSpecialToken *special_tokens;
  std::size_t special_token_count;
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
