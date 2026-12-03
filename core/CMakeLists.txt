add_library(cropsim_core STATIC)
cropsim_apply_warnings(cropsim_core)

target_include_directories(cropsim_core
  PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/include"
    "${CMAKE_BINARY_DIR}/generated"
  PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/src")

target_link_libraries(cropsim_core
  PUBLIC
    spdlog::spdlog
    fmt::fmt
    tl::expected
    nlohmann_json::nlohmann_json
    glm::glm
  PRIVATE
    Boost::multiprecision)

target_compile_definitions(cropsim_core PUBLIC
  "CROPSIM_BUILD_CONFIG=\"$<CONFIG>\""
  SPDLOG_FMT_EXTERNAL)

# Modules (one directory per module under core/src). Other work packages add their module here
# or just drop files into an existing module directory.
set(CROPSIM_CORE_MODULES foundation)
foreach(_m ${CROPSIM_CORE_MODULES})
  cropsim_add_module(${_m})
endforeach()

# Modules added by later work packages are picked up automatically: every directory under core/src
# that is not listed above is added too.
file(GLOB _all_dirs LIST_DIRECTORIES true CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*")
foreach(_d ${_all_dirs})
  if(IS_DIRECTORY "${_d}")
    get_filename_component(_name "${_d}" NAME)
    if(NOT _name IN_LIST CROPSIM_CORE_MODULES)
      cropsim_add_module(${_name})
    endif()
  endif()
endforeach()

target_link_libraries(cropsim_core PUBLIC yaml-cpp::yaml-cpp nlohmann_json_schema_validator::validator xxHash::xxhash)
target_link_libraries(cropsim_core PUBLIC cropsim_coupling)  # yield-model coupling (track C3)

cropsim_embed_file("${CMAKE_SOURCE_DIR}/data/schema/crop_template.schema.json" "${CMAKE_BINARY_DIR}/generated/crop_schema.hpp" crop_schema)
cropsim_embed_file("${CMAKE_SOURCE_DIR}/data/schema/run_spec.schema.json" "${CMAKE_BINARY_DIR}/generated/run_spec_schema.hpp" run_spec_schema)
cropsim_embed_file("${CMAKE_SOURCE_DIR}/data/schema/run_spec_v2.schema.json" "${CMAKE_BINARY_DIR}/generated/run_spec_v2_schema.hpp" run_spec_v2_schema)
cropsim_embed_file("${CMAKE_SOURCE_DIR}/data/schema/model_profile.schema.json" "${CMAKE_BINARY_DIR}/generated/model_profile_schema.hpp" model_profile_schema)
if(CROPSIM_WITH_LASZIP)
  target_link_libraries(cropsim_core PUBLIC cropsim_laszip)
  target_compile_definitions(cropsim_core PUBLIC CROPSIM_LASZIP_ENABLED=1)
endif()
