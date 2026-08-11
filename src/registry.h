#ifndef TEMPLARITY_SRC_REGISTRY_H_INCLUDED
#define TEMPLARITY_SRC_REGISTRY_H_INCLUDED

#include <string_view>

namespace templarity::core::registry {

inline constexpr std::string_view kProjectDefaultDescriptor =
    "templarity.project-default.empty-registry.v1";
inline constexpr std::string_view kProjectDefaultSemanticIdentity =
    "urn:templarity:registry:sha256:"
    "ce33a8757671c2146cb41e8471d317de5a8ae2b6d208a5b0fbf5db0bf9ca769a";

} // namespace templarity::core::registry

#endif
