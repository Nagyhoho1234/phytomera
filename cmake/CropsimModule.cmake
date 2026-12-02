# cropsim_add_module(<module>)
# Adds all core/src/<module>/*.cpp to the cropsim_core target (created by core/CMakeLists.txt).
# Globbing with CONFIGURE_DEPENDS lets work packages add files without editing CMake (ADR-25).
function(cropsim_add_module module)
  file(GLOB _srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/${module}/*.cpp")
  file(GLOB _privhdrs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/${module}/*.hpp")
  file(GLOB _pubhdrs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/include/cropsim/${module}/*.hpp")
  target_sources(cropsim_core PRIVATE ${_srcs} ${_privhdrs} ${_pubhdrs})
  source_group("${module}" FILES ${_srcs} ${_privhdrs} ${_pubhdrs})
endfunction()
