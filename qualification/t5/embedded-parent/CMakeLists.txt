cmake_minimum_required(VERSION 3.16)
project(TemplarityT5InstallParent LANGUAGES CXX)

set(TEMPLARITY_BUILD_SHARED OFF)
set(TEMPLARITY_BUILD_TESTS OFF)
set(TEMPLARITY_ENABLE_INSTALL OFF)
set(TEMPLARITY_ENABLE_PACKAGING OFF)
set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL ON)
add_subdirectory("${TEMPLARITY_SOURCE_DIR}" templarity EXCLUDE_FROM_ALL)

templarity_get_embedded_fallback_install_info(
  OUT_ENABLED enabled
  OUT_MANAGED_ROOT_RELATIVE managed
  OUT_PREREQUISITE_TARGET prerequisite
  OUT_MAINTENANCE_MODULE_RELATIVE maintenance)
templarity_register_embedded_fallback_install(SUPPORT_ONLY)

add_executable(t5_consumer "${TEMPLARITY_SOURCE_DIR}/qualification/t4.5.8/parent/consumer.cpp")
target_compile_definitions(t5_consumer PRIVATE TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE="${managed}")
target_link_libraries(t5_consumer PRIVATE Templarity::templarity)
add_dependencies(t5_consumer "${prerequisite}")
install(TARGETS t5_consumer RUNTIME DESTINATION bin)

configure_file(ProvisionAtDestination.cmake.in ProvisionAtDestination.cmake @ONLY)
install(SCRIPT "${CMAKE_CURRENT_BINARY_DIR}/ProvisionAtDestination.cmake")
