include_guard(GLOBAL)

function(templarity_get_embedded_fallback_install_info)
  set(_one_value OUT_ENABLED OUT_MANAGED_ROOT_RELATIVE OUT_PREREQUISITE_TARGET
                 OUT_MAINTENANCE_MODULE_RELATIVE)
  cmake_parse_arguments(TEF "" "${_one_value}" "" ${ARGN})
  if(TEF_UNPARSED_ARGUMENTS OR NOT TEF_OUT_ENABLED OR
     NOT TEF_OUT_MANAGED_ROOT_RELATIVE OR NOT TEF_OUT_PREREQUISITE_TARGET OR
     NOT TEF_OUT_MAINTENANCE_MODULE_RELATIVE)
    message(FATAL_ERROR
      "templarity_get_embedded_fallback_install_info requires all four OUT arguments")
  endif()

  if(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
    get_property(_managed GLOBAL PROPERTY TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE)
    get_property(_maintenance GLOBAL PROPERTY
      TEMPLARITY_EMBEDDED_MAINTENANCE_MODULE_RELATIVE)
    set(${TEF_OUT_ENABLED} TRUE PARENT_SCOPE)
    set(${TEF_OUT_MANAGED_ROOT_RELATIVE} "${_managed}" PARENT_SCOPE)
    set(${TEF_OUT_PREREQUISITE_TARGET}
        templarity_embedded_fallback_prerequisite PARENT_SCOPE)
    set(${TEF_OUT_MAINTENANCE_MODULE_RELATIVE} "${_maintenance}" PARENT_SCOPE)
  else()
    set(${TEF_OUT_ENABLED} FALSE PARENT_SCOPE)
    set(${TEF_OUT_MANAGED_ROOT_RELATIVE} "" PARENT_SCOPE)
    set(${TEF_OUT_PREREQUISITE_TARGET} "" PARENT_SCOPE)
    set(${TEF_OUT_MAINTENANCE_MODULE_RELATIVE} "" PARENT_SCOPE)
  endif()
endfunction()

function(templarity_register_embedded_fallback_install)
  cmake_parse_arguments(TEF "SUPPORT_ONLY" "" "" ${ARGN})
  if(TEF_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR
      "templarity_register_embedded_fallback_install accepts only SUPPORT_ONLY")
  endif()
  if(NOT TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL)
    message(FATAL_ERROR
      "Embedded fallback install registration requires TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL")
  endif()
  get_property(_configured_top_level GLOBAL PROPERTY
    TEMPLARITY_EMBEDDED_CONFIGURED_TOP_LEVEL)
  get_property(_configured_destination GLOBAL PROPERTY
    TEMPLARITY_EMBEDDED_CONFIGURED_FALLBACK_DESTINATION)
  if(TEF_SUPPORT_ONLY AND _configured_top_level)
    message(FATAL_ERROR "SUPPORT_ONLY requires an embedding parent")
  endif()
  if(_configured_destination AND NOT _configured_top_level)
    message(FATAL_ERROR
      "Embedded parent integration uses the relocatable managed-root destination; the explicit absolute destination is standalone-only")
  endif()
  get_property(_registered GLOBAL PROPERTY TEMPLARITY_EMBEDDED_INSTALL_REGISTERED)
  if(_registered)
    message(FATAL_ERROR "Embedded fallback install rules were already registered")
  endif()

  get_property(_source GLOBAL PROPERTY TEMPLARITY_EMBEDDED_SOURCE_DIR)
  get_property(_binary GLOBAL PROPERTY TEMPLARITY_EMBEDDED_BINARY_DIR)
  get_property(_support GLOBAL PROPERTY TEMPLARITY_EMBEDDED_SUPPORT_RELATIVE)
  get_property(_validator GLOBAL PROPERTY TEMPLARITY_EMBEDDED_VALIDATOR_RELATIVE)
  get_property(_maintenance GLOBAL PROPERTY
    TEMPLARITY_EMBEDDED_MAINTENANCE_MODULE_RELATIVE)
  get_property(_license GLOBAL PROPERTY TEMPLARITY_EMBEDDED_LICENSE_RELATIVE)
  get_filename_component(_maintenance_dir "${_maintenance}" DIRECTORY)
  get_filename_component(_validator_dir "${_validator}" DIRECTORY)

  install(TARGETS templarity_provision_validate
    RUNTIME DESTINATION "${_validator_dir}")
  install(FILES
    "${_source}/provisioning/provision.py"
    "${_source}/contracts/json-number-v1/release-lock.json"
    "${_source}/contracts/t4.5.6/support-policy.json"
    DESTINATION "${_support}")
  install(DIRECTORY "${_source}/worker_v0_2/templarity_worker"
    DESTINATION "${_support}"
    FILES_MATCHING PATTERN "*.py")
  install(FILES
    "${_binary}/TemplarityProvision.cmake"
    "${_binary}/TemplarityProvisionInstalled.cmake"
    DESTINATION "${_maintenance_dir}")
  install(FILES "${_source}/LICENSE_1_0.txt" "${_source}/COPYRIGHT.txt"
    "${_source}/LICENSES/Apache-2.0.txt" "${_source}/LICENSES/Gemma4-NOTICE.txt"
    "${_source}/LICENSES/ChatML-NOTICE.txt"
    DESTINATION "${_license}")
  if(NOT TEF_SUPPORT_ONLY)
    install(SCRIPT "${_binary}/TemplarityInstallProvision.cmake")
  endif()
  set_property(GLOBAL PROPERTY TEMPLARITY_EMBEDDED_INSTALL_REGISTERED TRUE)
endfunction()
