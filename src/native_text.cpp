#include "native_text.h"

#include <array>
#include <charconv>
#include <stdexcept>

namespace templarity::native {

// Python str.strip() whitespace on already validated UTF-8 bytes.
static std::size_t whitespace(std::string_view text) {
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
    throw std::logic_error("finite native argument formatting");
  const std::string_view scientific(data.data(),
                                    static_cast<std::size_t>(written.ptr - data.data()));
  const auto e = scientific.find('e');
  if (e == std::string_view::npos)
    throw std::logic_error("finite native argument exponent");
  auto exponent = scientific.substr(e + 1);
  if (exponent.front() == '+')
    exponent.remove_prefix(1);
  int power = 0;
  const auto converted = std::from_chars(exponent.data(), exponent.data() + exponent.size(), power);
  if (converted.ec != std::errc{})
    throw std::logic_error("finite native argument exponent");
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

void LoopBudget::count(std::size_t n) {
  stop_.check();
  if (n > left_)
    throw Error{TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_LOOP_ITERATIONS};
  left_ -= n;
}

namespace {
constexpr std::string_view marker = "CONTINUE_FINAL_MESSAGE_TAG ";
[[noreturn]] void continuation_error(templarity_v0_2_logical_detail detail) {
  throw Error{TEMPLARITY_V0_2_CATEGORY_CONTINUATION_FAILURE, detail};
}
} // namespace

Continuation::Continuation(const Input &input, const Values &messages, const Stop &stop) {
  if (!input.continuation)
    return;
  if (input.generation_prompt)
    continuation_error(TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_PROMPT);
  if (input.track_generation)
    continuation_error(TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_TRACKING);
  if (messages.empty())
    continuation_error(TEMPLARITY_V0_2_DETAIL_FINAL_MESSAGE_MISSING);
  const auto *value = get(&messages.back(), "content");
  if (is(value, Type::kArray)) {
    for (auto it = value->array.rbegin(); it != value->array.rend(); ++it) {
      stop.check();
      if (const auto *candidate = get(&*it, "text"); is(candidate, Type::kString)) {
        selected_ = candidate;
        break;
      }
    }
    if (!selected_)
      continuation_error(TEMPLARITY_V0_2_DETAIL_STRUCTURED_TEXT_MISSING);
  } else if (is(value, Type::kString)) {
    selected_ = value;
  } else {
    continuation_error(TEMPLARITY_V0_2_DETAIL_SELECTED_FIELD_MISSING);
  }
  marked_ = selected_->string;
  marked_.append(marker);
}

void Continuation::finish(RenderBuffer &output) const {
  if (!selected_)
    return;
  const std::string_view rendered = output.text();
  const auto position = rendered.rfind(marker.substr(0, marker.size() - 1));
  if (position == rendered.npos || rendered.find(trim(selected_->string)) == rendered.npos)
    continuation_error(TEMPLARITY_V0_2_DETAIL_FINAL_VALUE_NOT_RENDERED);
  output.truncate(rendered.substr(position, marker.size()) == marker
                      ? position
                      : rtrim(rendered.substr(0, position)).size());
}
} // namespace templarity::native
