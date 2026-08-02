#include <templarity/templarity.h>

_Static_assert(TEMPLARITY_API_VERSION == 1, "API version");
_Static_assert(TEMPLARITY_ABI_VERSION == 1, "ABI version");
_Static_assert(TEMPLARITY_CAPABILITY_ALL_KNOWN == UINT64_C(0x003fffff), "capability mask");
_Static_assert(TEMPLARITY_STATUS_INTERNAL_FAILURE == 23, "status range");
_Static_assert(TEMPLARITY_FALLBACK_STATE_WORKER_LOST == 12, "fallback range");

int templarity_header_c11_smoke(void) {
    templarity_renderer_config config = {0};
    templarity_render_request request = {0};
    config.struct_size = sizeof(config);
    config.abi_version = TEMPLARITY_ABI_VERSION;
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_ABI_VERSION;
    return (int)(config.struct_size + request.struct_size != 0U);
}
