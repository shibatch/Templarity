#include "json.h"

#include "checked_arithmetic.h"
#include "utf8.h"

#include <charconv>
#include <cmath>
#include <new>
#include <unordered_set>

namespace templarity::core::json {
namespace {

constexpr Status kSyntax{TEMPLARITY_STATUS_INVALID_REQUEST, TEMPLARITY_DETAIL_JSON_SYNTAX};
constexpr Status kDuplicate{TEMPLARITY_STATUS_INVALID_REQUEST,
                            TEMPLARITY_DETAIL_JSON_DUPLICATE_KEY};
constexpr Status kLexical{TEMPLARITY_STATUS_INVALID_REQUEST, TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER};
constexpr Status kRange{TEMPLARITY_STATUS_INVALID_REQUEST, TEMPLARITY_DETAIL_JSON_NUMBER_RANGE};
constexpr Status kDepth{TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_JSON_NESTING};
constexpr Status kNodes{TEMPLARITY_STATUS_RESOURCE_LIMIT, TEMPLARITY_DETAIL_LIMIT_JSON_NODES};

bool hexadecimal(char value, std::uint32_t &digit) noexcept {
  if (value >= '0' && value <= '9') {
    digit = static_cast<std::uint32_t>(value - '0');
    return true;
  }
  if (value >= 'a' && value <= 'f') {
    digit = static_cast<std::uint32_t>(value - 'a' + 10);
    return true;
  }
  if (value >= 'A' && value <= 'F') {
    digit = static_cast<std::uint32_t>(value - 'A' + 10);
    return true;
  }
  return false;
}

bool append_scalar(std::uint32_t scalar, std::string &output) {
  if (scalar <= 0x7fU) {
    output.push_back(static_cast<char>(scalar));
  } else if (scalar <= 0x7ffU) {
    output.push_back(static_cast<char>(0xc0U | (scalar >> 6U)));
    output.push_back(static_cast<char>(0x80U | (scalar & 0x3fU)));
  } else if (scalar <= 0xffffU) {
    output.push_back(static_cast<char>(0xe0U | (scalar >> 12U)));
    output.push_back(static_cast<char>(0x80U | ((scalar >> 6U) & 0x3fU)));
    output.push_back(static_cast<char>(0x80U | (scalar & 0x3fU)));
  } else if (scalar <= 0x10ffffU) {
    output.push_back(static_cast<char>(0xf0U | (scalar >> 18U)));
    output.push_back(static_cast<char>(0x80U | ((scalar >> 12U) & 0x3fU)));
    output.push_back(static_cast<char>(0x80U | ((scalar >> 6U) & 0x3fU)));
    output.push_back(static_cast<char>(0x80U | (scalar & 0x3fU)));
  } else {
    return false;
  }
  return true;
}

bool nonzero_significand(std::string_view token) noexcept {
  const std::size_t end = token.find_first_of("eE");
  return token.substr(0, end).find_first_of("123456789") != std::string_view::npos;
}

class Parser {
public:
  Parser(std::string_view bytes, ParseLimits limits) : bytes_(bytes), limits_(limits) {}

  Status run(Value &output) {
    if (bytes_.size() >= 3 && static_cast<unsigned char>(bytes_[0]) == 0xefU &&
        static_cast<unsigned char>(bytes_[1]) == 0xbbU &&
        static_cast<unsigned char>(bytes_[2]) == 0xbfU) {
      return kInvalidUtf8;
    }
    ValidatedUtf8View validated;
    const Status utf8 = validate_utf8(bytes_.data(), bytes_.size(), NullPolicy::kAllow, validated);
    if (!utf8.ok()) {
      return kInvalidUtf8;
    }
    skip_space();
    Status status = value(1, output);
    if (!status.ok()) {
      return status;
    }
    skip_space();
    return position_ == bytes_.size() ? kOk : kSyntax;
  }

private:
  Status node(std::size_t depth) {
    if (depth > limits_.maximum_depth) {
      return kDepth;
    }
    if (nodes_ == limits_.maximum_nodes) {
      return kNodes;
    }
    ++nodes_;
    return kOk;
  }

  void skip_space() noexcept {
    while (position_ < bytes_.size() && (bytes_[position_] == ' ' || bytes_[position_] == '\t' ||
                                         bytes_[position_] == '\r' || bytes_[position_] == '\n')) {
      ++position_;
    }
  }

  bool consume(std::string_view token) noexcept {
    if (bytes_.substr(position_, token.size()) != token) {
      return false;
    }
    position_ += token.size();
    return true;
  }

  Status value(std::size_t depth, Value &output) {
    const Status count = node(depth);
    if (!count.ok()) {
      return count;
    }
    if (position_ >= bytes_.size()) {
      return kSyntax;
    }
    output.source_begin = position_;
    const char first = bytes_[position_];
    Status status = kSyntax;
    if (first == '{') {
      status = object(depth, output);
    } else if (first == '[') {
      status = array(depth, output);
    } else if (first == '"') {
      output.type = Type::kString;
      status = string(output.string);
    } else if (first == 't' && consume("true")) {
      output.type = Type::kBoolean;
      output.boolean = true;
      status = kOk;
    } else if (first == 'f' && consume("false")) {
      output.type = Type::kBoolean;
      output.boolean = false;
      status = kOk;
    } else if (first == 'n' && consume("null")) {
      output.type = Type::kNull;
      status = kOk;
    } else if (first == '-' || (first >= '0' && first <= '9')) {
      status = number(output);
    }
    if (status.ok()) {
      output.source_end = position_;
    }
    return status;
  }

  Status string(std::string &output) {
    if (position_ >= bytes_.size() || bytes_[position_++] != '"') {
      return kSyntax;
    }
    output.clear();
    while (position_ < bytes_.size()) {
      const unsigned char value = static_cast<unsigned char>(bytes_[position_++]);
      if (value == '"') {
        return kOk;
      }
      if (value < 0x20U) {
        return kSyntax;
      }
      if (value != '\\') {
        output.push_back(static_cast<char>(value));
        continue;
      }
      if (position_ >= bytes_.size()) {
        return kSyntax;
      }
      const char escape = bytes_[position_++];
      switch (escape) {
      case '"':
      case '\\':
      case '/':
        output.push_back(escape);
        break;
      case 'b':
        output.push_back('\b');
        break;
      case 'f':
        output.push_back('\f');
        break;
      case 'n':
        output.push_back('\n');
        break;
      case 'r':
        output.push_back('\r');
        break;
      case 't':
        output.push_back('\t');
        break;
      case 'u': {
        std::uint32_t scalar = 0;
        if (!unicode_unit(scalar)) {
          return kSyntax;
        }
        if (scalar >= 0xd800U && scalar <= 0xdbffU) {
          if (position_ + 2 > bytes_.size() || bytes_[position_] != '\\' ||
              bytes_[position_ + 1] != 'u') {
            return kInvalidUtf8;
          }
          position_ += 2;
          std::uint32_t low = 0;
          if (!unicode_unit(low) || low < 0xdc00U || low > 0xdfffU) {
            return kInvalidUtf8;
          }
          scalar = 0x10000U + ((scalar - 0xd800U) << 10U) + (low - 0xdc00U);
        } else if (scalar >= 0xdc00U && scalar <= 0xdfffU) {
          return kInvalidUtf8;
        }
        if (!append_scalar(scalar, output)) {
          return kInvalidUtf8;
        }
        break;
      }
      default:
        return kSyntax;
      }
    }
    return kSyntax;
  }

  bool unicode_unit(std::uint32_t &result) noexcept {
    if (position_ + 4 > bytes_.size()) {
      return false;
    }
    result = 0;
    for (unsigned index = 0; index < 4; ++index) {
      std::uint32_t digit = 0;
      if (!hexadecimal(bytes_[position_++], digit)) {
        return false;
      }
      result = (result << 4U) | digit;
    }
    return true;
  }

  Status number(Value &output) {
    const std::size_t begin = position_;
    if (bytes_[position_] == '-') {
      ++position_;
      if (position_ >= bytes_.size()) {
        return kSyntax;
      }
    }
    if (bytes_[position_] == '0') {
      ++position_;
      if (position_ < bytes_.size() && bytes_[position_] >= '0' && bytes_[position_] <= '9') {
        while (position_ < bytes_.size() && bytes_[position_] >= '0' && bytes_[position_] <= '9') {
          ++position_;
        }
        return kLexical;
      }
    } else if (bytes_[position_] >= '1' && bytes_[position_] <= '9') {
      while (position_ < bytes_.size() && bytes_[position_] >= '0' && bytes_[position_] <= '9') {
        ++position_;
      }
    } else {
      return kSyntax;
    }
    bool non_integer = false;
    if (position_ < bytes_.size() && bytes_[position_] == '.') {
      if (!limits_.allow_v0_2_number)
        return kLexical;
      non_integer = true;
      ++position_;
      const std::size_t fractional_begin = position_;
      while (position_ < bytes_.size() && bytes_[position_] >= '0' &&
             bytes_[position_] <= '9')
        ++position_;
      if (position_ == fractional_begin)
        return kLexical;
    }
    if (position_ < bytes_.size() &&
        (bytes_[position_] == 'e' || bytes_[position_] == 'E')) {
      if (!limits_.allow_v0_2_number)
        return kLexical;
      non_integer = true;
      ++position_;
      if (position_ < bytes_.size() &&
          (bytes_[position_] == '+' || bytes_[position_] == '-'))
        ++position_;
      const std::size_t exponent_begin = position_;
      while (position_ < bytes_.size() && bytes_[position_] >= '0' &&
             bytes_[position_] <= '9')
        ++position_;
      if (position_ == exponent_begin)
        return kLexical;
    }
    const auto token = bytes_.substr(begin, position_ - begin);
    if (token.size() > limits_.maximum_number_token)
      return kNumberTokenLimit;
    if (non_integer) {
      if (!nonzero_significand(token)) {
        output.type = Type::kFloat;
        output.floating = token.front() == '-' ? -0.0 : 0.0;
        return kOk;
      }
      double result = 0.0;
      const auto converted = std::from_chars(token.data(), token.data() + token.size(), result);
      if (converted.ec != std::errc{} || converted.ptr != token.data() + token.size() ||
          !std::isfinite(result))
        return kRange;
      if (result == 0.0)
        return kRange;
      output.type = Type::kFloat;
      output.floating = result;
      return kOk;
    }
    if (token == "-0")
      return kLexical;
    std::int64_t result = 0;
    const auto converted = std::from_chars(token.data(), token.data() + token.size(), result);
    if (converted.ec == std::errc::result_out_of_range) {
      if (limits_.allow_uint64 && !token.empty() && token.front() != '-') {
        std::uint64_t unsigned_result = 0;
        const auto unsigned_converted =
            std::from_chars(token.data(), token.data() + token.size(), unsigned_result);
        if (unsigned_converted.ec == std::errc{} &&
            unsigned_converted.ptr == token.data() + token.size()) {
          output.type = Type::kInteger;
          output.unsigned_integer = unsigned_result;
          output.integer_exceeds_int64 = true;
          return kOk;
        }
      }
      return kRange;
    }
    if (converted.ec != std::errc{} || converted.ptr != token.data() + token.size()) {
      return kSyntax;
    }
    output.type = Type::kInteger;
    output.integer = result;
    if (result >= 0)
      output.unsigned_integer = static_cast<std::uint64_t>(result);
    return kOk;
  }

  Status array(std::size_t depth, Value &output) {
    output.type = Type::kArray;
    ++position_;
    skip_space();
    if (position_ < bytes_.size() && bytes_[position_] == ']') {
      ++position_;
      return kOk;
    }
    while (position_ < bytes_.size()) {
      output.array.emplace_back();
      Status status = value(depth + 1, output.array.back());
      if (!status.ok()) {
        return status;
      }
      skip_space();
      if (position_ < bytes_.size() && bytes_[position_] == ']') {
        ++position_;
        return kOk;
      }
      if (position_ >= bytes_.size() || bytes_[position_++] != ',') {
        return kSyntax;
      }
      skip_space();
    }
    return kSyntax;
  }

  Status object(std::size_t depth, Value &output) {
    output.type = Type::kObject;
    ++position_;
    skip_space();
    if (position_ < bytes_.size() && bytes_[position_] == '}') {
      ++position_;
      return kOk;
    }
    std::unordered_set<std::string> names;
    while (position_ < bytes_.size()) {
      std::string name;
      Status status = string(name);
      if (!status.ok()) {
        return status;
      }
      if (!names.insert(name).second)
        return kDuplicate;
      skip_space();
      if (position_ >= bytes_.size() || bytes_[position_++] != ':') {
        return kSyntax;
      }
      skip_space();
      output.object.emplace_back(std::move(name), Value{});
      status = value(depth + 1, output.object.back().second);
      if (!status.ok()) {
        return status;
      }
      skip_space();
      if (position_ < bytes_.size() && bytes_[position_] == '}') {
        ++position_;
        return kOk;
      }
      if (position_ >= bytes_.size() || bytes_[position_++] != ',') {
        return kSyntax;
      }
      skip_space();
    }
    return kSyntax;
  }

  std::string_view bytes_;
  ParseLimits limits_;
  std::size_t position_ = 0;
  std::size_t nodes_ = 0;
};

} // namespace

const Value *Value::find(std::string_view name) const noexcept {
  if (type != Type::kObject) {
    return nullptr;
  }
  for (const auto &member : object) {
    if (member.first == name) {
      return &member.second;
    }
  }
  return nullptr;
}

Status parse(std::string_view bytes, ParseLimits limits, Value &output) noexcept {
  output = Value{};
  try {
    return Parser(bytes, limits).run(output);
  } catch (const std::bad_alloc &) {
    return kOutOfMemory;
  } catch (...) {
    return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
  }
}

} // namespace templarity::core::json
