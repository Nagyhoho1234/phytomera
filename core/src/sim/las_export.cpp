#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <stdexcept>

#include "cropsim/sim/simulation.hpp"
#ifdef CROPSIM_LASZIP_ENABLED
#include <laszip/laszip_api.h>
#endif
namespace cropsim::sim {
void export_las(const std::vector<Point>& points, const std::filesystem::path& path, bool compressed) {
#ifdef CROPSIM_LASZIP_ENABLED
  struct Writer {
    laszip_POINTER handle = nullptr;
    bool opened = false;
    Writer() {
      if (laszip_create(&handle)) throw std::runtime_error("LASzip create failed");
    }
    ~Writer() {
      if (opened) laszip_close_writer(handle);
      if (handle) laszip_destroy(handle);
    }
    void check(laszip_I32 status) {
      if (status) {
        laszip_CHAR* message = nullptr;
        laszip_get_error(handle, &message);
        throw std::runtime_error(message ? message : "LASzip operation failed");
      }
    }
  } writer;
  laszip_header_struct* header = nullptr;
  writer.check(laszip_get_header_pointer(writer.handle, &header));
  header->version_major = 1;
  header->version_minor = 4;
  header->header_size = 375;
  header->offset_to_point_data = 375;
  header->point_data_format = 6;
  header->point_data_record_length = 38;
  header->number_of_point_records = 0;
  std::memset(header->number_of_points_by_return, 0, sizeof(header->number_of_points_by_return));
  header->extended_number_of_point_records = points.size();
  header->extended_number_of_points_by_return[0] = points.size();
  header->x_scale_factor = header->y_scale_factor = header->z_scale_factor = .0001;
  std::strncpy(header->system_identifier, "CropSim simulated local Z-up", 31);
  std::strncpy(header->generating_software, "CropSim uncalibrated TLS", 31);
  if (!points.empty()) {
    header->min_x = header->max_x = points[0].x;
    header->min_y = header->max_y = points[0].y;
    header->min_z = header->max_z = points[0].z;
    for (const auto& p : points) {
      if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z))
        throw std::invalid_argument("non-finite LAS coordinate");
      header->min_x = std::min(header->min_x, p.x);
      header->max_x = std::max(header->max_x, p.x);
      header->min_y = std::min(header->min_y, p.y);
      header->max_y = std::max(header->max_y, p.y);
      header->min_z = std::min(header->min_z, p.z);
      header->max_z = std::max(header->max_z, p.z);
    }
    header->x_offset = header->min_x;
    header->y_offset = header->min_y;
    header->z_offset = header->min_z;
  }
  writer.check(laszip_add_attribute(writer.handle, 4, "organ_id", "CropSim organ identifier", 1, 0));
  writer.check(laszip_add_attribute(writer.handle, 2, "organ_class", "CropSim organ class", 1, 0));
  writer.check(laszip_add_attribute(writer.handle, 2, "day", "Simulation day", 1, 0));
  const std::string metadata =
      Json{{"simulated_data", true},
           {"frame", "right-handed Z-up metres; local coordinates; no georeferencing"},
           {"scanner", "opaque first-hit reference TLS"},
           {"returns", 1},
           {"intensity", "16bit clamped raw power0.45*cos(incidence)/range^2"},
           {"gps_time", "simulation day times86400, not observed GPS"},
           {"limits", "Uncalibrated virtual crop; no validated yield forecast"}}
          .dump();
  writer.check(laszip_add_vlr(writer.handle, "CropSim", 1, static_cast<laszip_U16>(metadata.size()),
                              "simulated run metadata", reinterpret_cast<const laszip_U8*>(metadata.data())));
  std::ofstream stream(path, std::ios::binary);
  if (!stream) throw std::runtime_error("cannot write LAS output");
  writer.check(laszip_open_writer_stream(writer.handle, stream, compressed ? 1 : 0, 0));
  writer.opened = true;
  laszip_point_struct* point = nullptr;
  writer.check(laszip_get_point_pointer(writer.handle, &point));
  for (const auto& p : points) {
    laszip_F64 coordinates[]{p.x, p.y, p.z};
    writer.check(laszip_set_coordinates(writer.handle, coordinates));
    point->intensity = static_cast<laszip_U16>(std::clamp(static_cast<double>(p.intensity), 0., 1.) * 65535);
    point->extended_point_type = 1;
    point->return_number = 1;
    point->number_of_returns = 1;
    point->synthetic_flag = 1;
    if (p.organ_class > 15) throw std::invalid_argument("unknown scientific organ class");
    point->classification = p.organ_class == 0 ? 2 : 5;
    point->extended_return_number = 1;
    point->extended_number_of_returns = 1;
    point->extended_classification_flags = 1;
    point->extended_classification = point->classification;
    point->gps_time = static_cast<double>(p.day) * 86400;
    std::memcpy(point->extra_bytes, &p.organ_id, 4);
    std::memcpy(point->extra_bytes + 4, &p.organ_class, 2);
    std::memcpy(point->extra_bytes + 6, &p.day, 2);
    writer.check(laszip_write_point(writer.handle));
  }
  writer.check(laszip_close_writer(writer.handle));
  writer.opened = false;
  stream.flush();
  if (!stream) throw std::runtime_error("LAS output write failed");
#else
  (void)points;
  (void)path;
  (void)compressed;
  throw std::invalid_argument("LAS/LAZ support disabled at build time");
#endif
}
} // namespace cropsim::sim
