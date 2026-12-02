add_library(cropsim_native SHARED)
cropsim_apply_warnings(cropsim_native)

file(GLOB _capi_srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp")
file(GLOB _capi_hdrs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.hpp"
                                       "${CMAKE_CURRENT_SOURCE_DIR}/include/cropsim/*.h")
target_sources(cropsim_native PRIVATE ${_capi_srcs} ${_capi_hdrs})

target_include_directories(cropsim_native
  PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include"
  PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")

target_compile_definitions(cropsim_native PRIVATE
  CROPSIM_NATIVE_BUILD
  CROPSIM_ABI_VERSION_MAJOR_FOR_CHECK=${CROPSIM_ABI_MAJOR}
  CROPSIM_ABI_VERSION_MINOR_FOR_CHECK=${CROPSIM_ABI_MINOR})

target_link_libraries(cropsim_native PRIVATE cropsim_core)
set_target_properties(cropsim_native PROPERTIES PREFIX "" OUTPUT_NAME "cropsim_native")
