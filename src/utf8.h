#ifndef TEMPLARITY_SRC_UTF8_H_INCLUDED
#define TEMPLARITY_SRC_UTF8_H_INCLUDED

#include "status.h"

#include <cstddef>
#include <string_view>

namespace templarity::core {

enum class NullPolicy { kAllow, kReject };

class ValidatedUtf8View {
public:
  constexpr ValidatedUtf8View() noexcept = default;
  constexpr std::string_view bytes() const noexcept { return bytes_; }

private:
  friend Status validate_utf8(const char *, std::size_t, NullPolicy, ValidatedUtf8View &) noexcept;
  explicit constexpr ValidatedUtf8View(std::string_view bytes) noexcept : bytes_(bytes) {}
  std::string_view bytes_{};
};

Status validate_utf8(const char *data, std::size_t size, NullPolicy null_policy,
                     ValidatedUtf8View &output) noexcept;

} // namespace templarity::core

#endif
