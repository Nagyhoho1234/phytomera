// Leaf-area allocation shared by the tomato (C3/E5) and field-crop (C6b) couplers.
// E5 [D]: the yield model's leaf area is the single leaf area of a coupled run.  It is drawn on the architecture's
// leaves by enlarging each leaf beyond its template size (the template leaf size is an [E] prior and is not changed),
// up to kLeafAreaCapRatio times the template leaf area per leaf; whatever does not fit is reported as unplaced.
#pragma once

#include <vector>

namespace cropsim::coupling {

// Largest ratio of drawn leaf area to the template (full-size) leaf area per leaf [D] (linear scale 2).  One shared
// constant: the S v2 resource model (resources_v2.cpp) clamps its DRAWING `growth` with it too, but S leaves its area
// itself uncapped and reports no unplaced area, whereas the coupled E5 allocation caps the area and reports the excess.
// It applies only where the template leaf size is an [E] prior (tomato, potato).  Leaves whose size is mapped [M]
// (maize rank profile) are never drawn beyond their sourced size at their current age (cap = 1 x current area).
constexpr double kLeafAreaCapRatio = 4.0;

// Capped water-filling of a total area over leaves in proportion to `weights`.  caps[i] <= 0 means no cap for leaf i.
// Returns the area per leaf; `unplaced` (optional) receives total - sum(area) (>= 0).
std::vector<double> allocate_leaf_area(double total, const std::vector<double>& weights, const std::vector<double>& caps,
                                       double* unplaced);

}  // namespace cropsim::coupling
