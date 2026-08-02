#include <templarity/templarity.h>
#include <type_traits>

static_assert(TEMPLARITY_API_VERSION == 1);
static_assert(TEMPLARITY_CAPABILITY_BUILT_IN_TOOLS == (UINT64_C(1) << 21));
static_assert(std::is_standard_layout_v<templarity_limits_v1>);

int templarity_header_cpp_smoke() {
    templarity_optional_string value{};
    value.presence = TEMPLARITY_PRESENCE_VALUE;
    return value.value.size == 0U ? 0 : 1;
}
