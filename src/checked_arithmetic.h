#ifndef TEMPLARITY_SRC_CHECKED_ARITHMETIC_H_INCLUDED
#define TEMPLARITY_SRC_CHECKED_ARITHMETIC_H_INCLUDED

#include <limits>
#include <type_traits>

namespace templarity::core {

template <typename T> constexpr bool checked_add(T left, T right, T &result) noexcept {
  static_assert(std::is_unsigned_v<T>, "checked arithmetic requires an unsigned type");
  if (right > std::numeric_limits<T>::max() - left) {
    return false;
  }
  result = static_cast<T>(left + right);
  return true;
}

template <typename T> constexpr bool checked_multiply(T left, T right, T &result) noexcept {
  static_assert(std::is_unsigned_v<T>, "checked arithmetic requires an unsigned type");
  if (left != 0 && right > std::numeric_limits<T>::max() / left) {
    return false;
  }
  result = static_cast<T>(left * right);
  return true;
}

} // namespace templarity::core

#endif
