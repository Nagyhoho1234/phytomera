#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <mutex>
#include <optional>
#include <unordered_map>

#include "cropsim/sim/simulation.hpp"

#include "cs_internal.hpp"
using cropsim::sim::Json;
struct cs_sim {
  cs_context* owner = nullptr;
  std::mutex mutex;
  std::unique_ptr<cropsim::sim::Simulation> value;
};
struct cs_scan {
  cs_context* owner = nullptr;
  std::mutex mutex;
  cropsim::sim::Json scanner;
  std::vector<cropsim::sim::Point> points;
  std::optional<uint64_t> effective_observation_seed;
  bool fiction = false;
};
struct cs_job {
  cs_context* owner = nullptr;
  std::atomic<bool> cancel{false};
  std::atomic<float> progress{0};
  std::atomic<cs_status> status{CS_E_BUSY};
  std::string error;
  std::mutex mutex;
  std::condition_variable cv;
};
namespace {
std::unordered_map<cs_scan*, std::shared_ptr<cs_scan>> scans;
std::vector<std::shared_ptr<cs_scan>> scan_tombstones;
std::unordered_map<cs_job*, std::shared_ptr<cs_job>> jobs;
std::vector<std::shared_ptr<cs_job>> job_tombstones;
std::mutex registry_mutex;
std::unordered_map<cs_sim*, std::shared_ptr<cs_sim>> registry;
// Tombstones prevent an allocator from reusing a destroyed handle address (ABA).
std::vector<std::shared_ptr<cs_sim>> tombstones;
std::shared_ptr<cs_sim> get(cs_sim* h) {
  std::lock_guard lock(registry_mutex);
  auto it = registry.find(h);
  if (it == registry.end() || !cropsim::capi::validate_context(it->second->owner)) return {};
  return it->second;
}
std::shared_ptr<cs_scan> get_scan(cs_scan* h) {
  std::lock_guard lock(registry_mutex);
  auto it = scans.find(h);
  if (it == scans.end() || !cropsim::capi::validate_context(it->second->owner)) return nullptr;
  return it->second;
}
std::shared_ptr<cs_job> get_job(cs_job* h) {
  std::lock_guard lock(registry_mutex);
  auto it = jobs.find(h);
  return it == jobs.end() ? nullptr : it->second;
}
struct JobResult {
  cs_status status;
  std::string error;
  bool complete_progress = false;
};
void publish_job_result(cs_job& job, JobResult result) {
  // The target lock is already released. Synchronize terminal publication with job waiters.
  {
    std::lock_guard lock(job.mutex);
    job.error = std::move(result.error);
    if (result.complete_progress) job.progress = 1;
    job.status = result.status;
  }
  job.cv.notify_all();
}
cs_status copy(const std::string& value, char* buf, size_t cap, size_t* needed) {
  if (needed) *needed = value.size() + 1;
  if (cap > 0 && !buf) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL output buffer");
  if (buf && cap) {
    size_t n = std::min(cap - 1, value.size());
    std::memcpy(buf, value.data(), n);
    buf[n] = '\0';
  }
  return cap > value.size() ? CS_OK : CS_E_BUFFER_TOO_SMALL;
}
#define SIM_LOCK(h)                                                                                          \
  auto s = get(h);                                                                                           \
  if (!s) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid simulation handle or destroyed owner");   \
  std::unique_lock lock(s->mutex, std::try_to_lock);                                                         \
  if (!lock.owns_lock()) return cropsim::capi::fail(CS_E_BUSY, "simulation is busy")
} // namespace
namespace cropsim::capi {
void cancel_context_jobs(cs_context* ctx) {
  std::lock_guard lock(registry_mutex);
  for (auto& [key, job] : jobs) {
    (void)key;
    if (job->owner == ctx) job->cancel = true;
  }
}
void release_context_simulations(cs_context* ctx) {
  std::lock_guard lock(registry_mutex);
  for (auto it = scans.begin(); it != scans.end();)
    if (it->second->owner == ctx) {
      std::vector<cropsim::sim::Point>().swap(it->second->points);
      scan_tombstones.push_back(it->second);
      it = scans.erase(it);
    } else
      ++it;
  for (auto it = registry.begin(); it != registry.end();)
    if (it->second->owner == ctx) {
      it->second->value.reset();
      tombstones.push_back(it->second);
      it = registry.erase(it);
    } else
      ++it;
  for (auto it = jobs.begin(); it != jobs.end();)
    if (it->second->owner == ctx) {
      job_tombstones.push_back(it->second);
      it = jobs.erase(it);
    } else
      ++it;
}
} // namespace cropsim::capi
namespace {
struct TableStorage {
  std::vector<std::string> names, units;
  std::vector<std::vector<double>> numbers;
  std::vector<std::vector<std::string>> strings;
  std::vector<std::vector<const char*>> pointers;
  std::vector<cs_column> columns;
};
cs_status make_table(cs_context* ctx, const Json& rows,
                     const std::vector<std::pair<std::string, std::string>>& fields, cs_table_view* out) {
  if (!out || out->struct_size < sizeof(cs_table_view))
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "invalid table view");
  auto t = std::make_shared<TableStorage>();
  size_t n = fields.size();
  t->names.reserve(n);
  t->units.reserve(n);
  t->numbers.resize(n);
  t->strings.resize(n);
  t->pointers.resize(n);
  t->columns.resize(n);
  for (size_t c = 0; c < n; ++c) {
    t->names.push_back(fields[c].first);
    t->units.push_back(fields[c].second);
    bool numeric = true;
    for (const auto& row : rows)
      if (!row.contains(fields[c].first) || !row[fields[c].first].is_number()) numeric = false;
    if (numeric) {
      for (const auto& row : rows) t->numbers[c].push_back(row[fields[c].first].get<double>());
    } else {
      t->strings[c].reserve(rows.size());
      for (const auto& row : rows) {
        auto value = row.value(fields[c].first, Json());
        t->strings[c].push_back(value.is_string() ? value.get<std::string>() : value.dump());
      }
      for (const auto& value : t->strings[c]) t->pointers[c].push_back(value.c_str());
    }
    t->columns[c] = {t->names[c].c_str(), t->units[c].c_str(),
                     static_cast<uint32_t>(numeric ? CS_COLUMN_F64 : CS_COLUMN_UTF8),
                     numeric ? static_cast<uint32_t>(sizeof(double))
                             : static_cast<uint32_t>(sizeof(const char*)),
                     numeric ? static_cast<const void*>(t->numbers[c].data())
                             : static_cast<const void*>(t->pointers[c].data())};
  }
  cs_table_view v{};
  v.struct_size = out->struct_size;
  v.row_count = rows.size();
  v.column_count = static_cast<uint32_t>(n);
  v.columns = t->columns.data();
  v.lease = ctx->leases.acquire(
      cropsim::foundation::ImmutableBuffer::from_vector(std::vector<std::shared_ptr<TableStorage>>{t}));
  *out = v;
  return CS_OK;
}
void parameter_rows(const Json& value, const std::string& path, Json& rows) {
  if (value.is_object()) {
    if (value.contains("v"))
      rows.push_back({{"path", path},
                      {"value", value["v"]},
                      {"unit", value.value("unit", std::string{})},
                      {"conf", value.value("conf", std::string{})},
                      {"src", value.value("src", Json::array())},
                      {"rows", value.value("rows", Json::array())},
                      {"note", value.value("note", std::string{})}});
    for (auto it = value.begin(); it != value.end(); ++it)
      parameter_rows(it.value(), path + "/" + it.key(), rows);
  } else if (value.is_array())
    for (size_t i = 0; i < value.size(); ++i) parameter_rows(value[i], path + "/" + std::to_string(i), rows);
}
} // namespace
extern "C" {
CS_API cs_status CS_CALL cs_sim_organ_table(cs_sim* h, int32_t day, cs_table_view* out) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  return make_table(s->owner, s->value->snapshot(day)["organs"],
                    {{"id", ""},
                     {"parent", ""},
                     {"type", ""},
                     {"birth_day", "d"},
                     {"radius_m", "m"},
                     {"mass_g", "g_fresh"},
                     {"dry_mass_g", "gDM"},
                     {"maturity", "1"}},
                    out);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_metrics_table(cs_sim* h, cs_table_view* out) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  return make_table(s->owner, s->value->metrics(),
                    {{"day", "d"},
                     {"stage", ""},
                     {"height_m", "m"},
                     {"leaf_area_m2", "m2"},
                     {"leaf_count", "count"},
                     {"fresh_biomass_g", "g_fresh"},
                     {"dry_biomass_g", "gDM"},
                     {"harvest_g", "g_fresh"},
                     {"nonstructural_reserve_dry_g", "gDM"},
                     {"total_dry_matter_g", "gDM"}},
                    out);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_stage_table(cs_sim* h, cs_table_view* out) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  Json rows = Json::array();
  std::string previous;
  for (int d = 0; d <= s->value->current_day(); ++d) {
    auto j = s->value->snapshot(d);
    auto stage = j["stage"].get<std::string>();
    if (stage != previous) {
      rows.push_back({{"day", d}, {"stage", stage}});
      previous = stage;
    }
    for (const auto& event : j["events"]) rows.push_back({{"day", d}, {"stage", event["kind"]}});
  }
  return make_table(s->owner, rows, {{"day", "d"}, {"stage", ""}}, out);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_parameter_table(cs_sim* h, cs_table_view* out) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  Json rows = Json::array();
  parameter_rows(s->value->crop_template(), "", rows);
  return make_table(
      s->owner, rows,
      {{"path", ""}, {"value", ""}, {"unit", ""}, {"conf", ""}, {"src", ""}, {"rows", ""}, {"note", ""}},
      out);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_scan_create(cs_context* h, const char* json, cs_scan** out) {
  CS_GUARD_BEGIN CS_REQUIRE_CONTEXT(ctx, h) if (!json || !out) return cropsim::capi::fail(
      CS_E_INVALID_ARGUMENT, "NULL scanner argument");
  *out = nullptr;
  auto s = std::make_shared<cs_scan>();
  s->owner = ctx;
  s->scanner = cropsim::sim::read_document(json);
  std::lock_guard lock(registry_mutex);
  scans[s.get()] = s;
  *out = s.get();
  return CS_OK;
  CS_GUARD_END
}
CS_API void CS_CALL cs_scan_destroy(cs_scan* h) {
  CS_GUARD_VOID_BEGIN auto s = get_scan(h);
  if (s) {
    std::lock_guard guard(s->mutex);
    std::lock_guard lock(registry_mutex);
    std::vector<cropsim::sim::Point>().swap(s->points);
    scan_tombstones.push_back(s);
    scans.erase(h);
  }
  CS_GUARD_VOID_END
}
CS_API cs_status CS_CALL cs_scan_run(cs_scan* h, cs_sim* sim, int32_t day, int32_t below, cs_job** out) {
  CS_GUARD_BEGIN auto scanner = get_scan(h);
  if (!scanner) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid scanner");
  SIM_LOCK(sim);
  if (scanner->owner != s->owner)
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "scanner and sim contexts differ");
  if (!out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL job output");
  if (below < 0 || below > 1)
    return cropsim::capi::fail(CS_E_NOT_IMPLEMENTED, "below mode supports none and see-through");
  auto mesh = s->value->mesh(
      day, 0, 2,
      below == 0 ? ((uint64_t{1} << 0) | (uint64_t{1} << 1) | (uint64_t{1} << 3) | (uint64_t{1} << 4)) : 0);
  if (below == 0) {
    auto base = static_cast<uint32_t>(mesh.vertices.size());
    mesh.vertices.insert(mesh.vertices.end(), {{-100, -100, 0, 0, 0, 1, 0, 0},
                                               {100, -100, 0, 0, 0, 1, 0, 0},
                                               {100, 100, 0, 0, 0, 1, 0, 0},
                                               {-100, 100, 0, 0, 0, 1, 0, 0}});
    mesh.indices.insert(mesh.indices.end(), {base, base + 1, base + 2, base, base + 2, base + 3});
  }
  auto job = std::make_shared<cs_job>();
  job->owner = s->owner;
  {
    std::lock_guard guard(registry_mutex);
    jobs[job.get()] = job;
  }
  *out = job.get();
  auto seed = s->value->spec().value("seed", uint64_t{42});
  s->owner->pool->submit([scanner, job, mesh = std::move(mesh), day, seed, below] {
    JobResult result{CS_E_CANCELLED, {}};
    try {
      std::lock_guard guard(scanner->mutex);
      if (!job->cancel) {
        auto points = cropsim::sim::scan(mesh, scanner->scanner, day, seed);
        const auto explicit_seed = scanner->scanner.find("observation_seed");
        const bool cancelled = job->cancel;
        if (explicit_seed == scanner->scanner.end() || !cancelled) {
          scanner->points = std::move(points);
          scanner->fiction = below == 1;
          if (explicit_seed != scanner->scanner.end())
            scanner->effective_observation_seed = explicit_seed->get<uint64_t>();
        }
        result.complete_progress = true;
        result.status = cancelled ? CS_E_CANCELLED : CS_OK;
      }
    } catch (...) {
      auto error = cropsim::foundation::error_from_current_exception();
      result.error = std::move(error.message);
      result.status = static_cast<cs_status>(error.code);
    }
    publish_job_result(*job, std::move(result));
  });
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_scan_points(cs_scan* h, cs_buffer_view* out) {
  CS_GUARD_BEGIN auto s = get_scan(h);
  if (!s) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid scanner");
  if (!out || out->struct_size < sizeof(cs_buffer_view))
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "invalid point view");
  std::unique_lock lock(s->mutex, std::try_to_lock);
  if (!lock.owns_lock()) return CS_E_BUSY;
  static_assert(sizeof(cs_scan_point) == sizeof(cropsim::sim::Point));
  auto b = cropsim::foundation::ImmutableBuffer::from_vector(s->points);
  cs_buffer_view v{};
  v.struct_size = out->struct_size;
  v.element_size = sizeof(cs_scan_point);
  v.element_count = s->points.size();
  v.data = b.data();
  v.lease = s->owner->leases.acquire(std::move(b));
  *out = v;
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_scan_display_points(cs_scan* h, int32_t frame, int32_t colour,
                                                cs_buffer_view* out) {
  CS_GUARD_BEGIN auto s = get_scan(h);
  if (!s) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid scanner");
  if (!out || out->struct_size < sizeof(cs_buffer_view) || frame < 0 || frame > 1)
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "invalid display arguments");
  std::unique_lock lock(s->mutex, std::try_to_lock);
  if (!lock.owns_lock()) return CS_E_BUSY;
  if (colour < 0 || colour > 3)
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT,
                               "colour mode:0intensity,1height,2organ class,3organ id");
  std::vector<cs_point_xyzc> points;
  for (const auto& p : s->points)
    points.push_back(
        {static_cast<float>(p.x), static_cast<float>(frame ? p.z : p.y),
         static_cast<float>(frame ? p.y : p.z),
         (colour >= 2
              ? (0xff000000u | (((colour == 2 ? p.organ_class : p.organ_id) * 2654435761u) & 0x00ffffffu))
          : colour == 1 ? (0xff000000u |
                           (static_cast<uint32_t>(std::clamp((p.z + 1.) / 4., 0., 1.) * 255) << 8) | 0x40u)
                        : (0xff000000u | static_cast<uint32_t>(
                                             std::clamp(static_cast<double>(p.intensity) * 4, 0., 1.) * 255) *
                                             0x010101u))});
  auto b = cropsim::foundation::ImmutableBuffer::from_vector(std::move(points));
  cs_buffer_view v{};
  v.struct_size = out->struct_size;
  v.element_size = sizeof(cs_point_xyzc);
  v.element_count = b.element_count();
  v.data = b.data();
  v.lease = s->owner->leases.acquire(std::move(b));
  *out = v;
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_scan_stats(cs_scan* h, char* buf, size_t cap, size_t* needed) {
  CS_GUARD_BEGIN auto s = get_scan(h);
  if (!s) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid scanner");
  std::unique_lock lock(s->mutex, std::try_to_lock);
  if (!lock.owns_lock()) return CS_E_BUSY;
  Json stats{{"point_count", s->points.size()},
             {"fiction", s->fiction},
             {"scanner", s->scanner},
             {"limits", "Simulated opaque first-hit triangle TLS reference; no beam divergence or multiple returns"}};
  if (s->effective_observation_seed) stats["effective_observation_seed"] = *s->effective_observation_seed;
  return copy(stats.dump(), buf, cap, needed);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_export_cloud(cs_scan* h, const char* path, const char* format) {
  CS_GUARD_BEGIN auto s = get_scan(h);
  if (!s) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid scanner");
  if (!path || !format) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL cloud export argument");
  std::unique_lock lock(s->mutex, std::try_to_lock);
  if (!lock.owns_lock()) return CS_E_BUSY;
  cropsim::sim::export_points(
      s->points, std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(path))), format);
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_run_to_async(cs_sim* h, int32_t day, cs_job** out) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL job output");
  *out = nullptr;
  int target = day == -1 ? s->value->last_day() : day;
  if (target < 0 || target > s->value->last_day())
    return cropsim::capi::fail(CS_E_OUT_OF_RANGE, "async day out of range");
  s->value->preflight_run_to(target);
  auto job = std::make_shared<cs_job>();
  job->owner = s->owner;
  {
    std::lock_guard guard(registry_mutex);
    jobs[job.get()] = job;
  }
  *out = job.get();
  s->owner->pool->submit([s, job, target] {
    JobResult result{CS_OK, {}};
    try {
      std::unique_lock guard(s->mutex);
      while (s->value && s->value->current_day() < target) {
        if (job->cancel) {
          result.status = CS_E_CANCELLED;
          break;
        }
        int previous = s->value->current_day();
        s->value->run_to(previous + 1);
        job->progress = static_cast<float>(s->value->current_day()) / static_cast<float>(std::max(1, target));
        if (s->value->at(s->value->current_day()).terminal) break;
      }
      result.complete_progress = result.status == CS_OK;
    } catch (...) {
      auto error = cropsim::foundation::error_from_current_exception();
      result.error = std::move(error.message);
      result.status = static_cast<cs_status>(error.code);
    }
    publish_job_result(*job, std::move(result));
  });
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_job_progress(cs_job* h, float* out) {
  CS_GUARD_BEGIN auto j = get_job(h);
  if (!j) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid job");
  if (!out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL progress");
  *out = j->progress;
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_job_wait(cs_job* h, uint32_t timeout) {
  CS_GUARD_BEGIN auto j = get_job(h);
  if (!j) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid job");
  std::unique_lock guard(j->mutex);
  j->cv.wait_for(guard, std::chrono::milliseconds(timeout), [&] { return j->status != CS_E_BUSY; });
  auto status = j->status.load();
  if (status != CS_OK && status != CS_E_BUSY)
    return cropsim::capi::fail(status, j->error.empty() ? "operation cancelled" : j->error);
  return status;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_job_status(cs_job* h, cs_status* out) {
  CS_GUARD_BEGIN auto j = get_job(h);
  if (!j) return cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid job");
  if (!out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL status");
  *out = j->status;
  if (*out != CS_OK && *out != CS_E_BUSY)
    cropsim::capi::set_last_error(j->error.empty() ? "operation cancelled" : j->error);
  return CS_OK;
  CS_GUARD_END
}
CS_API void CS_CALL cs_job_cancel(cs_job* h) {
  CS_GUARD_VOID_BEGIN auto j = get_job(h);
  if (j) j->cancel = true;
  CS_GUARD_VOID_END
}
CS_API void CS_CALL cs_job_destroy(cs_job* h) {
  CS_GUARD_VOID_BEGIN auto j = get_job(h);
  if (j) {
    j->cancel = true;
    std::unique_lock guard(j->mutex);
    j->cv.wait(guard, [&] { return j->status != CS_E_BUSY; });
    std::lock_guard lock(registry_mutex);
    job_tombstones.push_back(j);
    jobs.erase(h);
  }
  CS_GUARD_VOID_END
}
CS_API cs_status CS_CALL cs_template_validate(cs_context* h, const char* path, char* buf, size_t cap,
                                              size_t* needed) {
  CS_GUARD_BEGIN CS_REQUIRE_CONTEXT(ctx, h)(void) ctx;
  if (!path) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL template");
  auto result = cropsim::sim::validate_template(cropsim::sim::read_document(path));
  auto status = copy(result.dump(), buf, cap, needed);
  return status == CS_OK && !result["valid"].get<bool>() ? CS_E_VALIDATION : status;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_template_options(cs_context* h, const char* path, const char* paramset, char* buf,
                                             size_t cap, size_t* needed) {
  CS_GUARD_BEGIN CS_REQUIRE_CONTEXT(ctx, h)(void) ctx;
  (void)paramset;
  if (!path) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL template");
  return copy(cropsim::sim::options(cropsim::sim::read_document(path)).dump(), buf, cap, needed);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_template_hash(cs_context* h, const char* path, const char* spec,
                                          uint8_t out[16]) {
  CS_GUARD_BEGIN CS_REQUIRE_CONTEXT(ctx, h)(void) ctx;
  if (!path || !out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL hash argument");
  auto j = cropsim::sim::read_document(path);
  auto hash = cropsim::sim::hash128(j.dump() + std::string(spec ? spec : "{}"));
  std::memcpy(out, hash.data(), 16);
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_create(cs_context* h, const char* json, cs_sim** out) {
  CS_GUARD_BEGIN CS_REQUIRE_CONTEXT(ctx, h) if (!json || !out) return cropsim::capi::fail(
      CS_E_INVALID_ARGUMENT, "NULL simulation argument");
  *out = nullptr;
  auto s = std::make_shared<cs_sim>();
  s->owner = ctx;
  auto spec = Json::parse(json);
  const auto limit = ctx->desc.memory_budget_bytes;
  if (limit > 0) {
    const auto requested = spec.contains("run_spec_version") ? cropsim::sim::read_memory_budget_v1(spec, limit)
                                                           : spec.value("memory_budget_bytes", limit);
    spec["memory_budget_bytes"] = std::min(requested, limit);
  }
  s->value = std::make_unique<cropsim::sim::Simulation>(spec);
  std::lock_guard lock(registry_mutex);
  registry[s.get()] = s;
  *out = s.get();
  return CS_OK;
  CS_GUARD_END
}
CS_API void CS_CALL cs_sim_destroy(cs_sim* h) {
  CS_GUARD_VOID_BEGIN auto s = get(h);
  if (s) {
    std::lock_guard lock(s->mutex);
    std::lock_guard registry_lock(registry_mutex);
    auto it = registry.find(h);
    if (it != registry.end()) {
      s->value.reset();
      tombstones.push_back(s);
      registry.erase(it);
    }
  }
  CS_GUARD_VOID_END
}
CS_API cs_status CS_CALL cs_sim_run_to(cs_sim* h, int32_t day) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  s->value->run_to(day == -1 ? s->value->last_day() : day);
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_current_day(cs_sim* h, int32_t* day) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!day) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL day");
  *day = s->value->current_day();
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_last_day(cs_sim* h, int32_t* day) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!day) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL day");
  *day = s->value->last_day();
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_snapshot_json(cs_sim* h, int32_t day, char* buf, size_t cap, size_t* needed) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  return copy(s->value->snapshot(day).dump(), buf, cap, needed);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_get_diagnostics(cs_sim* h, char* buf, size_t cap, size_t* needed) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  return copy(s->value->diagnostics().dump(), buf, cap, needed);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_state_hash(cs_sim* h, int32_t day, uint8_t out[16]) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL hash output");
  auto hash = cropsim::sim::hash128(s->value->snapshot(day).dump());
  std::memcpy(out, hash.data(), 16);
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_metrics_json(cs_sim* h, char* buf, size_t cap, size_t* needed) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  return copy(s->value->metrics().dump(), buf, cap, needed);
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_sim_parameter_json(cs_sim* h, char* buf, size_t cap, size_t* needed) {
  return cs_sim_get_diagnostics(h, buf, cap, needed);
}
CS_API cs_status CS_CALL cs_sim_get_mesh(cs_sim* h, const cs_mesh_request* req, cs_mesh_view* out) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!req || !out || req->struct_size < sizeof(cs_mesh_request) || out->struct_size < sizeof(cs_mesh_view))
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "invalid mesh struct");
  auto mesh = s->value->mesh(req->day, req->frame, req->lod, req->organ_group_mask, req->fraction);
  static_assert(sizeof(cs_vertex) == sizeof(cropsim::sim::Vertex));
  size_t vb = mesh.vertices.size() * sizeof(cs_vertex), ib = mesh.indices.size() * sizeof(uint32_t);
  const uint64_t budget = s->owner->desc.memory_budget_bytes;
  if (budget > 0) {
    const uint64_t held = s->owner->leases.live_bytes() + s->value->state_bytes();
    if (held > budget || vb + ib > budget - held)
      return cropsim::capi::fail(CS_E_OUT_OF_MEMORY,
                                 "mesh plus retained states/leases exceeds context memory budget");
  }
  std::vector<uint64_t> storage((vb + ib + 7) / 8);
  if (vb) std::memcpy(storage.data(), mesh.vertices.data(), vb);
  if (ib) std::memcpy(reinterpret_cast<char*>(storage.data()) + vb, mesh.indices.data(), ib);
  auto buffer = cropsim::foundation::ImmutableBuffer::from_vector(std::move(storage));
  cs_mesh_view result{};
  result.struct_size = out->struct_size;
  result.vertex_count = mesh.vertices.size();
  result.index_count = mesh.indices.size();
  result.vertices = static_cast<const cs_vertex*>(buffer.data());
  result.indices = reinterpret_cast<const uint32_t*>(static_cast<const char*>(buffer.data()) + vb);
  std::copy(mesh.bounds.begin(), mesh.bounds.end(), result.bounds);
  result.lease = s->owner->leases.acquire(std::move(buffer));
  *out = result;
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_export_mesh(cs_sim* h, const cs_mesh_request* req, const char* path,
                                        const char* format) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!req || req->struct_size < sizeof(cs_mesh_request) || !path || !format)
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "invalid mesh export argument");
  cropsim::sim::export_mesh(s->value->mesh(req->day, 0, req->lod, req->organ_group_mask, req->fraction),
                            std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(path))),
                            format);
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_export_rsml(cs_sim* h, int32_t day, const char* path) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!path) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL RSML path");
  const auto& organs = s->value->at(day).organs;
  std::ofstream f(std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(path))),
                  std::ios::binary);
  if (!f) return cropsim::capi::fail(CS_E_IO, "cannot write RSML");
  f << "<?xml version=\"1.0\" "
       "encoding=\"UTF-8\"?>\n<rsml><metadata><version>1.0</version><unit>m</unit><resolution>1</"
       "resolution><software>CropSim simulated uncalibrated data</software></metadata><scene><plant "
       "id=\"1\">\n";
  std::function<void(const cropsim::sim::Organ&)> emit = [&](const auto& o) {
    f << "<root id=\"" << o.id << "\"><geometry><polyline><point x=\"" << o.a.x << "\" y=\"" << o.a.y
      << "\" z=\"" << o.a.z << "\"/><point x=\"" << o.b.x << "\" y=\"" << o.b.y << "\" z=\"" << o.b.z
      << "\"/></polyline></geometry>\n";
    for (const auto& child : organs)
      if (child.type == "root" && child.parent == o.id) emit(child);
    f << "</root>\n";
  };
  for (const auto& o : organs)
    if (o.type == "root" && (o.parent == 0 || organs.at(o.parent - 1).type != "root")) emit(o);
  f << "</plant></scene></rsml>\n";
  if (!f) return cropsim::capi::fail(CS_E_IO, "RSML write failed");
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_export_organs(cs_sim* h, int32_t day, const char* path, const char* format) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!path || !format) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL organ export argument");
  if (std::string(format) != "json")
    return cropsim::capi::fail(CS_E_NOT_IMPLEMENTED, "organ export format: json");
  cropsim::sim::write_json(std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(path))),
                           s->value->snapshot(day));
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_bundle_save(cs_sim* h, const char* path, const char* view) {
  CS_GUARD_BEGIN SIM_LOCK(h);
  if (!path) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL bundle path");
  auto j = s->value->bundle();
  j["view"] = view ? Json::parse(view) : Json::object();
  cropsim::sim::write_json(std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(path))), j);
  return CS_OK;
  CS_GUARD_END
}
CS_API cs_status CS_CALL cs_bundle_load(cs_context* h, const char* path, cs_sim** out) {
  CS_GUARD_BEGIN if (!path || !out) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "NULL bundle argument");
  auto j = cropsim::sim::read_document(path);
  const auto format = j.value("format", std::string{});
  if (format == "cropsim-run-2" || format == "cropsim-run-3") {
    CS_REQUIRE_CONTEXT(ctx, h)
    *out = nullptr;
    auto simulation = std::make_shared<cs_sim>();
    simulation->owner = ctx;
    simulation->value = std::make_unique<cropsim::sim::Simulation>(cropsim::sim::Simulation::from_bundle(j));
    std::lock_guard guard(registry_mutex);
    registry[simulation.get()] = simulation;
    *out = simulation.get();
    return CS_OK;
  }
  auto spec = j.at("run_spec").dump();
  auto status = cs_sim_create(h, spec.c_str(), out);
  if (status != CS_OK) return status;
  status = cs_sim_run_to(*out, j.at("last_day").get<int>());
  if (status != CS_OK) {
    cs_sim_destroy(*out);
    *out = nullptr;
  }
  return status;
  CS_GUARD_END
}
}
