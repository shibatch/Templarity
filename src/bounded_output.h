#ifndef TEMPLARITY_SRC_BOUNDED_OUTPUT_H_INCLUDED
#define TEMPLARITY_SRC_BOUNDED_OUTPUT_H_INCLUDED

#include "status.h"
#include "utf8.h"

#include <cstddef>
#include <string>
#include <string_view>

namespace templarity::core {

class BoundedOutput {
public:
  explicit BoundedOutput(std::size_t maximum) noexcept : maximum_(maximum) {}

  Status append(ValidatedUtf8View value) noexcept;
  std::string_view bytes() const noexcept { return bytes_; }
  std::size_t maximum() const noexcept { return maximum_; }

private:
  std::size_t maximum_;
  std::string bytes_;
};

} // namespace templarity::core

#endif
