#ifndef TEMPLARITY_SRC_SHA256_H_INCLUDED
#define TEMPLARITY_SRC_SHA256_H_INCLUDED

#include <string>
#include <string_view>

namespace templarity::core {

std::string sha256_identity(std::string_view bytes);

} // namespace templarity::core

#endif
