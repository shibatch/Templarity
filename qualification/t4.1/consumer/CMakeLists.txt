cmake_minimum_required(VERSION 3.16)

project(TemplarityInstalledConsumer LANGUAGES C CXX)

if(NOT DEFINED Templarity_DIR OR NOT IS_ABSOLUTE "${Templarity_DIR}")
  message(FATAL_ERROR "Templarity_DIR must name the relocated package directory")
endif()
if(NOT DEFINED TEMPLARITY_EXPECT_SHARED)
  message(FATAL_ERROR "TEMPLARITY_EXPECT_SHARED must be set explicitly")
endif()

set(CMAKE_FIND_PACKAGE_NO_PACKAGE_REGISTRY ON)
set(CMAKE_FIND_USE_PACKAGE_REGISTRY FALSE)
set(CMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY FALSE)
set(TEMPLARITY_FIND_VERSION "1.0.0" CACHE STRING
    "Templarity version requested by the qualification consumer")
option(TEMPLARITY_FIND_EXACT "Require the exact requested Templarity version" ON)
if(TEMPLARITY_FIND_EXACT)
  find_package(Templarity ${TEMPLARITY_FIND_VERSION} EXACT CONFIG REQUIRED)
else()
  find_package(Templarity ${TEMPLARITY_FIND_VERSION} CONFIG REQUIRED)
endif()

get_target_property(_templarity_definitions
  Templarity::templarity INTERFACE_COMPILE_DEFINITIONS)
get_target_property(_templarity_features
  Templarity::templarity INTERFACE_COMPILE_FEATURES)
if(_templarity_features)
  message(FATAL_ERROR
    "installed target unexpectedly exposes compile features: ${_templarity_features}")
endif()
get_target_property(_templarity_includes
  Templarity::templarity INTERFACE_INCLUDE_DIRECTORIES)
foreach(_templarity_include IN LISTS _templarity_includes)
  if(_templarity_include MATCHES "(^|/)src($|/)")
    message(FATAL_ERROR
      "installed target exposes a private include: ${_templarity_include}")
  endif()
endforeach()
get_target_property(_templarity_links
  Templarity::templarity INTERFACE_LINK_LIBRARIES)
if(TEMPLARITY_EXPECT_SHARED)
  if(NOT "TEMPLARITY_SHARED_USE" IN_LIST _templarity_definitions)
    message(FATAL_ERROR "shared imported target lacks TEMPLARITY_SHARED_USE")
  endif()
  if(_templarity_links)
    message(FATAL_ERROR
      "shared imported target exposes static-only dependencies: ${_templarity_links}")
  endif()
  set(_templarity_expected_definition TEMPLARITY_EXPECT_SHARED_USE)
else()
  if("TEMPLARITY_SHARED_USE" IN_LIST _templarity_definitions)
    message(FATAL_ERROR "static imported target exposes TEMPLARITY_SHARED_USE")
  endif()
  if(NOT _templarity_links MATCHES "Threads::Threads")
    message(FATAL_ERROR "static imported target lacks its thread dependency")
  endif()
  foreach(_templarity_link IN LISTS _templarity_links)
    if(NOT _templarity_link MATCHES "^\\$<LINK_ONLY:[^>]+>$")
      message(FATAL_ERROR
        "static imported dependency is not link-only: ${_templarity_link}")
    endif()
  endforeach()
  set(_templarity_expected_definition TEMPLARITY_EXPECT_STATIC_USE)
endif()

add_executable(templarity_installed_c11 c11_consumer.c)
set_target_properties(templarity_installed_c11 PROPERTIES
  C_STANDARD 11
  C_STANDARD_REQUIRED YES
  C_EXTENSIONS NO
)
target_compile_definitions(templarity_installed_c11
  PRIVATE ${_templarity_expected_definition})
target_link_libraries(templarity_installed_c11 PRIVATE Templarity::templarity)

add_executable(templarity_installed_cpp17 cpp17_consumer.cpp)
target_compile_features(templarity_installed_cpp17 PRIVATE cxx_std_17)
set_target_properties(templarity_installed_cpp17 PROPERTIES CXX_EXTENSIONS NO)
target_compile_definitions(templarity_installed_cpp17
  PRIVATE ${_templarity_expected_definition})
target_link_libraries(templarity_installed_cpp17 PRIVATE Templarity::templarity)

add_executable(templarity_installed_abi_layout ../../t4.4/abi_layout.c)
set_target_properties(templarity_installed_abi_layout PROPERTIES
  C_STANDARD 11
  C_STANDARD_REQUIRED YES
  C_EXTENSIONS NO
)
target_link_libraries(templarity_installed_abi_layout PRIVATE Templarity::templarity)

enable_testing()
add_test(NAME TemplarityInstalledC11 COMMAND templarity_installed_c11)
add_test(NAME TemplarityInstalledCpp17 COMMAND templarity_installed_cpp17)
add_test(NAME TemplarityInstalledAbiLayout COMMAND templarity_installed_abi_layout)
