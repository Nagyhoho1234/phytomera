# WOFOST 7.2 yield engine (potato, grain maize, later sunflower), static library cropsim_wofost.
# Standalone: depends only on yaml-cpp and nlohmann_json.  Written fresh from the published algorithm; PCSE (EUPL) is
# used only as verification data and oracle, never vendored.
add_library(cropsim_wofost STATIC
  src/weather.cpp
  src/soil.cpp
  src/engine.cpp
  src/params_io.cpp
  src/io.cpp
  src/run_spec.cpp
  include/cropsim/yield/wofost/params.hpp
  include/cropsim/yield/wofost/weather.hpp
  include/cropsim/yield/wofost/soil.hpp
  include/cropsim/yield/wofost/state.hpp
  include/cropsim/yield/wofost/engine.hpp
  include/cropsim/yield/wofost/io.hpp)
cropsim_apply_warnings(cropsim_wofost)
target_include_directories(cropsim_wofost PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_link_libraries(cropsim_wofost PUBLIC yaml-cpp::yaml-cpp nlohmann_json::nlohmann_json)

# Verification driver: runs the PCSE WOFOST 7.2 reference cases and prints/writes the pass counts per case and variable.
add_executable(cropsim_wofost_verify tools/wofost_verify.cpp)
cropsim_apply_warnings(cropsim_wofost_verify)
target_link_libraries(cropsim_wofost_verify PRIVATE cropsim_wofost)
