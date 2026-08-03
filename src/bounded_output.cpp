#include "bounded_output.h"

#include "checked_arithmetic.h"

#include <new>

namespace templarity::core {

Status BoundedOutput::append(ValidatedUtf8View value) noexcept {
  std::size_t target = 0;
  if (!checked_add(bytes_.size(), value.bytes().size(), target) || target > maximum_) {
    return kRenderedUtf8Limit;
  }
  try {
    bytes_.append(value.bytes().data(), value.bytes().size());
  } catch (const std::bad_alloc &) {
    return kOutOfMemory;
  } catch (...) {
    return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
  }
  return kOk;
}

} // namespace templarity::core
