#ifndef TEMPLARITY_SRC_JSON_H_INCLUDED
#define TEMPLARITY_SRC_JSON_H_INCLUDED

#include "status.h"

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace templarity::core::json {

enum class Type { kNull, kBoolean, kInteger, kFloat, kString, kArray, kObject };

struct Value {
  Type type = Type::kNull;
  bool boolean = false;
  std::int64_t integer = 0;
  std::uint64_t unsigned_integer = 0;
  bool integer_exceeds_int64 = false;
  double floating = 0.0;
  std::string string;
  std::vector<Value> array;
  std::vector<std::pair<std::string, Value>> object;
  std::size_t source_begin = 0;
  std::size_t source_end = 0;

  const Value *find(std::string_view name) const noexcept;
};

struct ParseLimits {
  std::size_t maximum_depth;
  std::size_t maximum_nodes;
  bool allow_uint64 = false;
  bool allow_v0_2_number = false;
  std::size_t maximum_number_token = static_cast<std::size_t>(-1);
};

// Private parser signal; callers map it to their own versioned error vocabulary.
inline constexpr Status kNumberTokenLimit{TEMPLARITY_STATUS_RESOURCE_LIMIT,
                                           TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER};

Status parse(std::string_view bytes, ParseLimits limits, Value &output) noexcept;

} // namespace templarity::core::json

#endif
