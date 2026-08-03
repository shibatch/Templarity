#ifndef TEMPLARITY_SRC_STATUS_H_INCLUDED
#define TEMPLARITY_SRC_STATUS_H_INCLUDED

#include <templarity/templarity.h>

namespace templarity::core {

struct Status {
  templarity_status_code code;
  templarity_detail_code detail;

  constexpr bool ok() const noexcept { return code == TEMPLARITY_STATUS_OK; }
};

inline constexpr Status kOk{TEMPLARITY_STATUS_OK, TEMPLARITY_DETAIL_NONE};
inline constexpr Status kInvalidUtf8{TEMPLARITY_STATUS_INVALID_UTF8,
                                     TEMPLARITY_DETAIL_INVALID_UTF8};
inline constexpr Status kInvalidStringView{TEMPLARITY_STATUS_INVALID_ARGUMENT,
                                           TEMPLARITY_DETAIL_INVALID_STRING_VIEW};
inline constexpr Status kRenderedUtf8Limit{TEMPLARITY_STATUS_RESOURCE_LIMIT,
                                           TEMPLARITY_DETAIL_LIMIT_RENDERED_UTF8};
inline constexpr Status kOutOfMemory{TEMPLARITY_STATUS_OUT_OF_MEMORY,
                                     TEMPLARITY_DETAIL_OUT_OF_MEMORY};

} // namespace templarity::core

#endif
