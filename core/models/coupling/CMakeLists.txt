# Coupling of the yield models to the plant architecture.  Plain-data API: depends only on the yield libraries
# (cropsim_yield for the tomato model Y, cropsim_wofost for the potato/maize WOFOST model), so the architecture code
# (cropsim_core) can adapt its organs to them without a circular dependency.
add_library(cropsim_coupling STATIC
  src/yield_coupler.cpp
  src/field_yield_coupler.cpp
  src/leaf_area.cpp
  include/cropsim/coupling/yield_coupler.hpp
  include/cropsim/coupling/field_yield_coupler.hpp
  include/cropsim/coupling/leaf_area.hpp)
cropsim_apply_warnings(cropsim_coupling)
target_include_directories(cropsim_coupling PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_link_libraries(cropsim_coupling PUBLIC cropsim_yield cropsim_wofost)
