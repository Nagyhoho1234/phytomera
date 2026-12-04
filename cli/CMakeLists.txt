add_executable(cropsim)
cropsim_apply_warnings(cropsim)

# CLI sources are compiled directly into the executable so the linker cannot drop the command
# registrars (ADR-25). New cmd_<name>.cpp files are picked up by the glob.
file(GLOB _cli_srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp")
file(GLOB _cli_hdrs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.hpp")
target_sources(cropsim PRIVATE ${_cli_srcs} ${_cli_hdrs})
target_include_directories(cropsim PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_link_libraries(cropsim PRIVATE cropsim_core cropsim_yield cropsim_wofost CLI11::CLI11)
