#include "utf8.h"

#include <cstdint>

namespace templarity::core {
namespace {

constexpr bool continuation(std::uint8_t value) noexcept {
  return value >= 0x80U && value <= 0xBFU;
}

} // namespace

Status validate_utf8(const char *data, std::size_t size, NullPolicy null_policy,
                     ValidatedUtf8View &output) noexcept {
  output = ValidatedUtf8View(std::string_view{});
  if (data == nullptr && size != 0) {
    return kInvalidStringView;
  }
  const auto *bytes = reinterpret_cast<const std::uint8_t *>(data);
  std::size_t index = 0;
  while (index < size) {
    const std::uint8_t first = bytes[index];
    if (first <= 0x7FU) {
      if (first == 0 && null_policy == NullPolicy::kReject) {
        return kInvalidUtf8;
      }
      ++index;
      continue;
    }
    if (first >= 0xC2U && first <= 0xDFU) {
      if (size - index < 2 || !continuation(bytes[index + 1])) {
        return kInvalidUtf8;
      }
      index += 2;
      continue;
    }
    if (first >= 0xE0U && first <= 0xEFU) {
      if (size - index < 3 || !continuation(bytes[index + 2])) {
        return kInvalidUtf8;
      }
      const std::uint8_t second = bytes[index + 1];
      const bool valid_second =
          (first == 0xE0U && second >= 0xA0U && second <= 0xBFU) ||
          (first == 0xEDU && second >= 0x80U && second <= 0x9FU) ||
          (((first >= 0xE1U && first <= 0xECU) || (first >= 0xEEU && first <= 0xEFU)) &&
           continuation(second));
      if (!valid_second) {
        return kInvalidUtf8;
      }
      index += 3;
      continue;
    }
    if (first >= 0xF0U && first <= 0xF4U) {
      if (size - index < 4 || !continuation(bytes[index + 2]) || !continuation(bytes[index + 3])) {
        return kInvalidUtf8;
      }
      const std::uint8_t second = bytes[index + 1];
      const bool valid_second = (first == 0xF0U && second >= 0x90U && second <= 0xBFU) ||
                                (first >= 0xF1U && first <= 0xF3U && continuation(second)) ||
                                (first == 0xF4U && second >= 0x80U && second <= 0x8FU);
      if (!valid_second) {
        return kInvalidUtf8;
      }
      index += 4;
      continue;
    }
    return kInvalidUtf8;
  }
  output = ValidatedUtf8View(std::string_view(data == nullptr ? "" : data, size));
  return kOk;
}

} // namespace templarity::core
