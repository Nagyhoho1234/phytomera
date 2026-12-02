#pragma once
// Logging (design 12). One LogHub per context: shared sinks (optional console, optional rotating file,
// optional host callback) and one spdlog logger per module name.
#include <cstdint>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>
#include <vector>

#include <spdlog/spdlog.h>

namespace cropsim::foundation {

enum class LogLevel : std::int32_t { trace = 0, debug = 1, info = 2, warn = 3, error = 4, critical = 5 };

// Matches cs_log_fn. May be invoked from any thread; must not call back into the core.
using LogCallback = void (*)(void* user, std::int32_t level, const char* logger, const char* message);

using Logger = std::shared_ptr<spdlog::logger>;

class CallbackSink;

class LogHub {
 public:
  struct Options {
    LogLevel level = LogLevel::info;
    bool console_stderr = false;
    std::string log_dir;  // empty = no file; file name cropsim_core.log (rotating)
    std::string log_file;  // explicit file path (CLI --log-file); empty = none
  };

  explicit LogHub(const Options& options);  // throws ErrorException(io) if a file cannot be opened
  ~LogHub();
  LogHub(const LogHub&) = delete;
  LogHub& operator=(const LogHub&) = delete;

  // Logger for a module ("foundation", "sim", ...). Created on first use, kept for the hub's lifetime.
  Logger get(std::string_view name);

  // Sets or clears (fn == nullptr) the host callback. When this returns, no callback of the previous
  // registration is running or will run.
  void set_callback(LogCallback fn, void* user);

  void set_level(LogLevel level);
  LogLevel level() const;

  void flush();

 private:
  std::vector<spdlog::sink_ptr> sinks_;
  std::shared_ptr<CallbackSink> callback_sink_;
  mutable std::mutex mutex_;
  std::map<std::string, Logger, std::less<>> loggers_;
  LogLevel level_;
};

}  // namespace cropsim::foundation
