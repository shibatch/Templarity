cmake_minimum_required(VERSION 3.16)

project(Templarity
  VERSION 1.0.0
  DESCRIPTION "Bounded native chat-template rendering library"
  LANGUAGES CXX
)

find_package(Threads REQUIRED)

option(TEMPLARITY_BUILD_SHARED "Build Templarity as a shared library" OFF)
if(CMAKE_CURRENT_SOURCE_DIR STREQUAL CMAKE_SOURCE_DIR)
  set(TEMPLARITY_IS_TOP_LEVEL ON)
  include(CTest)
  set(TEMPLARITY_BUILD_TESTS_DEFAULT "${BUILD_TESTING}")
  set(TEMPLARITY_ENABLE_INSTALL_DEFAULT ON)
  set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL_DEFAULT ON)
  set(TEMPLARITY_ENABLE_PACKAGING_DEFAULT ON)
else()
  set(TEMPLARITY_IS_TOP_LEVEL OFF)
  set(TEMPLARITY_BUILD_TESTS_DEFAULT OFF)
  set(TEMPLARITY_ENABLE_INSTALL_DEFAULT OFF)
  set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL_DEFAULT OFF)
  set(TEMPLARITY_ENABLE_PACKAGING_DEFAULT OFF)
endif()
option(TEMPLARITY_BUILD_TESTS "Build Templarity's internal tests"
       "${TEMPLARITY_BUILD_TESTS_DEFAULT}")
option(TEMPLARITY_ENABLE_INSTALL
       "Enable standalone Templarity library/header/export install rules"
       "${TEMPLARITY_ENABLE_INSTALL_DEFAULT}")
option(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL
       "Enable registration of application-private fallback support install rules"
       "${TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL_DEFAULT}")
option(TEMPLARITY_ENABLE_PACKAGING "Enable Templarity CPack targets"
       "${TEMPLARITY_ENABLE_PACKAGING_DEFAULT}")
unset(TEMPLARITY_BUILD_TESTS_DEFAULT)
unset(TEMPLARITY_ENABLE_INSTALL_DEFAULT)
unset(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL_DEFAULT)
unset(TEMPLARITY_ENABLE_PACKAGING_DEFAULT)

if(TEMPLARITY_ENABLE_PACKAGING AND NOT TEMPLARITY_ENABLE_INSTALL)
  message(FATAL_ERROR
    "TEMPLARITY_ENABLE_PACKAGING requires standalone TEMPLARITY_ENABLE_INSTALL")
endif()
if(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL AND
   NOT TEMPLARITY_ENABLE_INSTALL AND TEMPLARITY_BUILD_SHARED)
  message(FATAL_ERROR
    "Embedded-only fallback install requires static Templarity linkage")
endif()

include(GNUInstallDirs)
if(TEMPLARITY_ENABLE_INSTALL)
  include(CMakePackageConfigHelpers)
endif()
if(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
  set(TEMPLARITY_FALLBACK_POLICY "AUTO" CACHE STRING
      "Private fallback install policy: AUTO, REQUIRED, or OFF")
  set_property(CACHE TEMPLARITY_FALLBACK_POLICY PROPERTY STRINGS AUTO REQUIRED OFF)
  set(TEMPLARITY_FALLBACK_DESTINATION "" CACHE PATH
      "Exact application-private fallback destination (empty derives it from the install prefix)")
  set(TEMPLARITY_FALLBACK_INTERPRETER "" CACHE FILEPATH
      "Optional exact CPython executable selected by installation tooling")
  set(TEMPLARITY_FALLBACK_WHEELHOUSE "" CACHE PATH
      "Optional exact closed fallback dependency wheelhouse")
  option(TEMPLARITY_FALLBACK_ALLOW_ACQUISITION
         "Authorize exact locked dependency acquisition during a real install" OFF)
  if(NOT TEMPLARITY_FALLBACK_POLICY MATCHES "^(AUTO|REQUIRED|OFF)$")
    message(FATAL_ERROR "TEMPLARITY_FALLBACK_POLICY must be AUTO, REQUIRED, or OFF")
  endif()
endif()

set(TEMPLARITY_TEST_WORKER_EXECUTABLE "" CACHE FILEPATH
    "Exact worker executable used by the optional native/worker integration test")
set(TEMPLARITY_V0_2_TEST_MANAGED_ROOT "" CACHE PATH
    "Prepared application-private v0.2 worker environment used by tests")

set(TEMPLARITY_LIBRARY_TYPE STATIC)
if(TEMPLARITY_BUILD_SHARED)
  set(TEMPLARITY_LIBRARY_TYPE SHARED)
endif()

add_library(templarity_core_objects OBJECT
  src/bounded_output.cpp
  src/json.cpp
  src/request.cpp
  src/result.cpp
  src/sha256.cpp
  src/utf8.cpp
  src/worker.cpp
)
target_compile_features(templarity_core_objects PUBLIC cxx_std_17)
target_include_directories(templarity_core_objects
  PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include
  PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src
)
if(CMAKE_DL_LIBS)
  target_link_libraries(templarity_core_objects PUBLIC ${CMAKE_DL_LIBS})
endif()
set_target_properties(templarity_core_objects PROPERTIES
  CXX_EXTENSIONS OFF
  CXX_VISIBILITY_PRESET hidden
  POSITION_INDEPENDENT_CODE YES
  VISIBILITY_INLINES_HIDDEN YES
)

set(TEMPLARITY_NATIVE_FORMATTER_SOURCES
  src/gemma4.cpp
  src/native_dispatch.cpp
  src/native_text.cpp
  src/chatml.cpp
  src/mistral_legacy.cpp
)
add_library(templarity ${TEMPLARITY_LIBRARY_TYPE}
  src/abi.cpp
  ${TEMPLARITY_NATIVE_FORMATTER_SOURCES}
  src/v0_2.cpp
  $<TARGET_OBJECTS:templarity_core_objects>
)
add_library(Templarity::templarity ALIAS templarity)
target_link_libraries(templarity PRIVATE Threads::Threads ${CMAKE_DL_LIBS})

target_compile_features(templarity PRIVATE cxx_std_17)
target_include_directories(templarity
  PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
  PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/src
)
set_target_properties(templarity PROPERTIES
  CXX_EXTENSIONS OFF
  CXX_VISIBILITY_PRESET hidden
  VISIBILITY_INLINES_HIDDEN YES
)

if(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
  add_executable(templarity_provision_validate provisioning/validate.cpp)
  set_target_properties(templarity_provision_validate PROPERTIES
    OUTPUT_NAME templarity-provision-validate)
  target_compile_features(templarity_provision_validate PRIVATE cxx_std_17)
  target_link_libraries(templarity_provision_validate PRIVATE Templarity::templarity Threads::Threads)
  if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(templarity_provision_validate PRIVATE
      -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
  endif()
  if(UNIX AND NOT APPLE AND TEMPLARITY_BUILD_SHARED)
    file(RELATIVE_PATH TEMPLARITY_VALIDATOR_TO_LIB
      "/${CMAKE_INSTALL_LIBEXECDIR}/Templarity" "/${CMAKE_INSTALL_LIBDIR}")
    set_target_properties(templarity_provision_validate PROPERTIES
      INSTALL_RPATH "\$ORIGIN/${TEMPLARITY_VALIDATOR_TO_LIB}")
  endif()
  add_custom_target(templarity_embedded_fallback_prerequisite
    DEPENDS templarity_provision_validate)
endif()
if(TEMPLARITY_BUILD_SHARED)
  target_compile_definitions(templarity
    PRIVATE TEMPLARITY_SHARED_BUILD TEMPLARITY_V0_2_SHARED_BUILD
    INTERFACE TEMPLARITY_SHARED_USE TEMPLARITY_V0_2_SHARED_USE
  )
  if(UNIX AND NOT APPLE)
    target_link_options(templarity PRIVATE
      "LINKER:--version-script=${CMAKE_CURRENT_SOURCE_DIR}/cmake/templarity.exports.map")
  endif()
  set_target_properties(templarity PROPERTIES
    VERSION "${PROJECT_VERSION}"
    SOVERSION 1
  )
endif()

if(TEMPLARITY_ENABLE_INSTALL)
  set(TEMPLARITY_INSTALL_CMAKEDIR
    "${CMAKE_INSTALL_LIBDIR}/cmake/Templarity")
  set(TEMPLARITY_CONFIG_NEEDS_THREADS ON)
  if(TEMPLARITY_BUILD_SHARED)
    set(TEMPLARITY_CONFIG_NEEDS_THREADS OFF)
  endif()
  if(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
    set(TEMPLARITY_CONFIG_HAS_PROVISIONING 1)
  else()
    set(TEMPLARITY_CONFIG_HAS_PROVISIONING 0)
  endif()

  configure_package_config_file(
    cmake/TemplarityConfig.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityConfig.cmake"
    INSTALL_DESTINATION "${TEMPLARITY_INSTALL_CMAKEDIR}"
  )
  write_basic_package_version_file(
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityConfigVersion.cmake"
    VERSION "${PROJECT_VERSION}"
    COMPATIBILITY SameMajorVersion
  )

  install(TARGETS templarity
    EXPORT TemplarityTargets
    ARCHIVE DESTINATION "${CMAKE_INSTALL_LIBDIR}"
    LIBRARY DESTINATION "${CMAKE_INSTALL_LIBDIR}"
    RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}"
  )
  install(FILES
    include/templarity/templarity.h
    include/templarity/templarity_v0_2.h
    DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}/templarity"
  )
  install(EXPORT TemplarityTargets
    FILE TemplarityTargets.cmake
    NAMESPACE Templarity::
    DESTINATION "${TEMPLARITY_INSTALL_CMAKEDIR}"
  )
  install(FILES
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityConfig.cmake"
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityConfigVersion.cmake"
    DESTINATION "${TEMPLARITY_INSTALL_CMAKEDIR}"
  )
  if(NOT TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
    install(FILES LICENSE_1_0.txt COPYRIGHT.txt LICENSES/Apache-2.0.txt
      LICENSES/Gemma4-NOTICE.txt LICENSES/ChatML-NOTICE.txt
      DESTINATION "${CMAKE_INSTALL_DATADIR}/licenses/Templarity"
    )
  endif()
  install(DIRECTORY examples/ DESTINATION "${CMAKE_INSTALL_DOCDIR}/examples"
    FILES_MATCHING PATTERN "CMakeLists.txt" PATTERN "*.c" PATTERN "*.cpp")
endif()

if(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
  foreach(_templarity_install_dir IN ITEMS
      CMAKE_INSTALL_DATADIR CMAKE_INSTALL_LIBDIR CMAKE_INSTALL_LIBEXECDIR)
    set(_templarity_install_dir_value "${${_templarity_install_dir}}")
    string(REPLACE "\\" "/" _templarity_install_dir_normalized
      "${_templarity_install_dir_value}")
    if(_templarity_install_dir_value STREQUAL "" OR
       IS_ABSOLUTE "${_templarity_install_dir_value}" OR
       _templarity_install_dir_normalized MATCHES "(^|/)\\.\\.(/|$)")
      message(FATAL_ERROR
        "${_templarity_install_dir} must be a non-empty install-prefix-relative directory when embedded fallback installation is enabled")
    endif()
  endforeach()
  unset(_templarity_install_dir)
  unset(_templarity_install_dir_value)
  unset(_templarity_install_dir_normalized)

  set(TEMPLARITY_EMBEDDED_SUPPORT_RELATIVE
      "${CMAKE_INSTALL_DATADIR}/Templarity/provisioning")
  set(TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE
      "${CMAKE_INSTALL_DATADIR}/Templarity/private-fallback-v0.2")
  set(TEMPLARITY_EMBEDDED_VALIDATOR_RELATIVE
      "${CMAKE_INSTALL_LIBEXECDIR}/Templarity/templarity-provision-validate")
  set(TEMPLARITY_EMBEDDED_MAINTENANCE_MODULE_RELATIVE
      "${CMAKE_INSTALL_LIBDIR}/cmake/Templarity/TemplarityProvisionInstalled.cmake")
  get_filename_component(TEMPLARITY_EMBEDDED_MAINTENANCE_RELATIVE_DIR
    "${TEMPLARITY_EMBEDDED_MAINTENANCE_MODULE_RELATIVE}" DIRECTORY)
  file(RELATIVE_PATH TEMPLARITY_EMBEDDED_MAINTENANCE_TO_PREFIX
    "/${TEMPLARITY_EMBEDDED_MAINTENANCE_RELATIVE_DIR}/" "/")

  configure_file(cmake/TemplarityProvision.cmake
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityProvision.cmake" COPYONLY)
  configure_file(cmake/TemplarityProvisionInstalled.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityProvisionInstalled.cmake" @ONLY)
  configure_file(cmake/TemplarityInstallProvision.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/TemplarityInstallProvision.cmake" @ONLY)

  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_SOURCE_DIR
    "${CMAKE_CURRENT_SOURCE_DIR}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_BINARY_DIR
    "${CMAKE_CURRENT_BINARY_DIR}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_CONFIGURED_TOP_LEVEL
    "${TEMPLARITY_IS_TOP_LEVEL}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_CONFIGURED_FALLBACK_DESTINATION
    "${TEMPLARITY_FALLBACK_DESTINATION}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_SUPPORT_RELATIVE
    "${TEMPLARITY_EMBEDDED_SUPPORT_RELATIVE}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE
    "${TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_VALIDATOR_RELATIVE
    "${TEMPLARITY_EMBEDDED_VALIDATOR_RELATIVE}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_MAINTENANCE_MODULE_RELATIVE
    "${TEMPLARITY_EMBEDDED_MAINTENANCE_MODULE_RELATIVE}")
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_LICENSE_RELATIVE
    "${CMAKE_INSTALL_DATADIR}/licenses/Templarity")
endif()

include(cmake/TemplarityEmbeddedFallback.cmake)
if(TEMPLARITY_IS_TOP_LEVEL AND TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
  templarity_register_embedded_fallback_install()
endif()

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
  target_compile_options(templarity PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
  target_compile_options(templarity_core_objects PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
endif()

if(TEMPLARITY_BUILD_TESTS)
  enable_language(C)
  enable_testing()
  if(UNIX)
    add_executable(templarity_mock_worker tests/mock_worker.cpp)
    target_compile_features(templarity_mock_worker PRIVATE cxx_std_17)
    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
      target_compile_options(templarity_mock_worker PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
    endif()
    foreach(mock_mode IN ITEMS normal render-gated handshake-budget render-budget
                               render-eof render-invalid render-timeout stderr-flood
                               shutdown-budget shutdown-eof mode-nonnull mode-one-over)
      add_custom_command(TARGET templarity_mock_worker POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
          $<TARGET_FILE:templarity_mock_worker>
          $<TARGET_FILE_DIR:templarity_mock_worker>/templarity-mock-${mock_mode})
    endforeach()
  endif()

  add_executable(templarity_core_tests tests/core_tests.cpp)
  target_compile_features(templarity_core_tests PRIVATE cxx_std_17)
  target_include_directories(templarity_core_tests PRIVATE src)
  target_link_libraries(templarity_core_tests PRIVATE templarity_core_objects)
  target_compile_definitions(templarity_core_tests PRIVATE
    TEMPLARITY_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}")

  add_executable(templarity_abi_tests tests/abi_tests.cpp)
  target_compile_features(templarity_abi_tests PRIVATE cxx_std_17)
  target_link_libraries(templarity_abi_tests PRIVATE Templarity::templarity Threads::Threads)
  target_compile_definitions(templarity_abi_tests PRIVATE
    TEMPLARITY_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}")
  if(TEMPLARITY_TEST_WORKER_EXECUTABLE)
    configure_file(${TEMPLARITY_TEST_WORKER_EXECUTABLE}
      ${CMAKE_CURRENT_BINARY_DIR}/templarity-worker COPYONLY)
    target_compile_definitions(templarity_abi_tests PRIVATE
      TEMPLARITY_TEST_WORKER_EXECUTABLE="${TEMPLARITY_TEST_WORKER_EXECUTABLE}")
  endif()
  if(TARGET templarity_mock_worker)
    add_dependencies(templarity_abi_tests templarity_mock_worker)
    target_compile_definitions(templarity_abi_tests PRIVATE
      TEMPLARITY_MOCK_WORKER="$<TARGET_FILE:templarity_mock_worker>")
  endif()

  add_executable(templarity_c11_smoke tests/c11_smoke.c)
  set_target_properties(templarity_c11_smoke PROPERTIES C_STANDARD 11 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_link_libraries(templarity_c11_smoke PRIVATE Templarity::templarity)

  add_executable(templarity_cpp_smoke tests/cpp_smoke.cpp)
  target_compile_features(templarity_cpp_smoke PRIVATE cxx_std_17)
  target_link_libraries(templarity_cpp_smoke PRIVATE Templarity::templarity)

  add_executable(templarity_v0_2_tests tests/v0_2_tests.cpp)
  target_compile_features(templarity_v0_2_tests PRIVATE cxx_std_17)
  target_link_libraries(templarity_v0_2_tests PRIVATE Templarity::templarity Threads::Threads)
  if(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
    target_compile_definitions(templarity_v0_2_tests PRIVATE
      TEMPLARITY_V0_2_TEST_MANAGED_ROOT="${TEMPLARITY_V0_2_TEST_MANAGED_ROOT}")
  endif()

  add_executable(templarity_v0_2_lifecycle_tests tests/v0_2_lifecycle_tests.cpp)
  target_compile_features(templarity_v0_2_lifecycle_tests PRIVATE cxx_std_17)
  target_link_libraries(templarity_v0_2_lifecycle_tests PRIVATE
    Templarity::templarity Threads::Threads)
  if(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
    target_compile_definitions(templarity_v0_2_lifecycle_tests PRIVATE
      TEMPLARITY_V0_2_TEST_MANAGED_ROOT="${TEMPLARITY_V0_2_TEST_MANAGED_ROOT}")
  endif()

  add_executable(templarity_v0_2_fault_tests
    tests/v0_2_fault_tests.cpp
    ${TEMPLARITY_NATIVE_FORMATTER_SOURCES}
    src/v0_2.cpp
    $<TARGET_OBJECTS:templarity_core_objects>
  )
  target_compile_features(templarity_v0_2_fault_tests PRIVATE cxx_std_17)
  target_include_directories(templarity_v0_2_fault_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include
    ${CMAKE_CURRENT_SOURCE_DIR}/src
  )
  target_compile_definitions(templarity_v0_2_fault_tests PRIVATE TEMPLARITY_V0_2_TESTING)
  target_compile_definitions(templarity_v0_2_fault_tests PRIVATE
    TEMPLARITY_TEST_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/fixtures")
  if(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
    target_compile_definitions(templarity_v0_2_fault_tests PRIVATE
      TEMPLARITY_V0_2_TEST_MANAGED_ROOT="${TEMPLARITY_V0_2_TEST_MANAGED_ROOT}")
  endif()
  target_link_libraries(templarity_v0_2_fault_tests PRIVATE Threads::Threads ${CMAKE_DL_LIBS})
  if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(templarity_v0_2_fault_tests PRIVATE
      -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
  endif()

  if(TEMPLARITY_BUILD_SHARED)
    target_compile_definitions(templarity_c11_smoke PRIVATE TEMPLARITY_EXPECT_SHARED_USE)
    target_compile_definitions(templarity_cpp_smoke PRIVATE TEMPLARITY_EXPECT_SHARED_USE)
  endif()

  add_test(NAME TemplarityCoreTest COMMAND templarity_core_tests)
  add_test(NAME TemplarityAbiTest COMMAND templarity_abi_tests)
  add_test(NAME TemplarityC11LinkedSmoke COMMAND templarity_c11_smoke)
  add_test(NAME TemplarityCppLinkedSmoke COMMAND templarity_cpp_smoke)
  add_test(NAME TemplarityV02Test COMMAND templarity_v0_2_tests)
  add_test(NAME TemplarityV02LifecycleTest COMMAND templarity_v0_2_lifecycle_tests)
  add_test(NAME TemplarityV02FaultTest COMMAND templarity_v0_2_fault_tests)
endif()

if(TEMPLARITY_ENABLE_PACKAGING)
  string(TOLOWER "${CMAKE_SYSTEM_NAME}" TEMPLARITY_PACKAGE_SYSTEM)
  string(TOLOWER "${CMAKE_SYSTEM_PROCESSOR}" TEMPLARITY_PACKAGE_ARCHITECTURE)
  if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(AMD64|amd64|x86_64)$")
    set(TEMPLARITY_PACKAGE_ARCHITECTURE "x86_64")
  endif()
  if(WIN32)
    set(TEMPLARITY_PACKAGE_SYSTEM "windows")
    set(CPACK_GENERATOR ZIP)
  else()
    set(CPACK_GENERATOR TGZ)
  endif()

  set(TEMPLARITY_PACKAGE_LINKAGE static)
  if(TEMPLARITY_BUILD_SHARED)
    set(TEMPLARITY_PACKAGE_LINKAGE shared)
  endif()

  set(CPACK_PACKAGE_NAME "templarity")
  set(CPACK_PACKAGE_VENDOR "Templarity contributors")
  set(CPACK_PACKAGE_DESCRIPTION_SUMMARY
    "Templarity native chat-template renderer (BSL-1.0)")
  set(CPACK_PACKAGE_VERSION "${PROJECT_VERSION}")
  set(CPACK_PACKAGE_FILE_NAME
    "templarity-${PROJECT_VERSION}-${TEMPLARITY_PACKAGE_SYSTEM}-${TEMPLARITY_PACKAGE_ARCHITECTURE}-${TEMPLARITY_PACKAGE_LINKAGE}")
  set(CPACK_RESOURCE_FILE_LICENSE "${CMAKE_CURRENT_SOURCE_DIR}/LICENSE_1_0.txt")
  set(CPACK_INCLUDE_TOPLEVEL_DIRECTORY ON)
  set(CPACK_MONOLITHIC_INSTALL ON)
  set(CPACK_INSTALL_SCRIPTS
      "${CMAKE_CURRENT_SOURCE_DIR}/cmake/TemplarityCPackStaging.cmake")
  set(CPACK_SOURCE_GENERATOR "")

  include(CPack)
endif()
