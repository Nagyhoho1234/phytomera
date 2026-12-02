#include "cropsim/foundation/log.hpp"

#include <spdlog/sinks/base_sink.h>
#include <spdlog/sinks/rotating_file_sink.h>
#include <spdlog/sinks/stdout_color_sinks.h>

#include <filesystem>

#include "cropsim/foundation/status.hpp"

namespace cropsim::foundation {

class CallbackSink final : public spdlog::sinks::base_sink<std::mutex> {
 public:
  void set(LogCallback fn, void* user) {
    // base_sink::mutex_ is held by sink_it_, so taking it here waits for an in-flight callback.
    std::lock_guard<std::mutex> lock(mutex_);
    fn_ = fn;
    user_ = user;
  }

 protected:
  void sink_it_(const spdlog::details::log_msg& msg) override {
    if (fn_ == nullptr) return;
    const std::string logger(msg.logger_name.data(), msg.logger_name.size());
    const std::string text(msg.payload.data(), msg.payload.size());
    fn_(user_, static_cast<std::int32_t>(msg.level), logger.c_str(), text.c_str());
  }
  void flush_() override {}

 private:
  LogCallback fn_ = nullptr;
  void* user_ = nullptr;
};

namespace {
spdlog::level::level_enum to_spdlog(LogLevel l) {
  return static_cast<spdlog::level::level_enum>(static_cast<int>(l));
}
}  // namespace

LogHub::LogHub(const Options& options) : level_(options.level) {
  callback_sink_ = std::make_shared<CallbackSink>();
  sinks_.push_back(callback_sink_);
  if (options.console_stderr) {
    auto console = std::make_shared<spdlog::sinks::stderr_color_sink_mt>();
    console->set_pattern("[%H:%M:%S.%e] [%l] [%n] %v");
    sinks_.push_back(console);
  }
  try {
    std::string path = options.log_file;
    if (path.empty() && !options.log_dir.empty()) {
      std::filesystem::path dir(std::u8string(options.log_dir.begin(), options.log_dir.end()));
      std::filesystem::create_directories(dir);
      path = (dir / "cropsim_core.log").string();
    }
    if (!path.empty()) {
      auto file = std::make_shared<spdlog::sinks::rotating_file_sink_mt>(path, 8u * 1024u * 1024u, 3u);
      file->set_pattern("[%Y-%m-%d %H:%M:%S.%e] [%l] [%n] %v");
      sinks_.push_back(file);
    }
  } catch (const std::exception& e) {
    throw ErrorException(Error{ErrorCode::io, std::string("cannot open log file: ") + e.what(), {}});
  }
}

LogHub::~LogHub() {
  callback_sink_->set(nullptr, nullptr);
  flush();
}

Logger LogHub::get(std::string_view name) {
  std::lock_guard<std::mutex> lock(mutex_);
  auto it = loggers_.find(name);
  if (it != loggers_.end()) return it->second;
  auto logger = std::make_shared<spdlog::logger>(std::string(name), sinks_.begin(), sinks_.end());
  logger->set_level(to_spdlog(level_));
  logger->flush_on(spdlog::level::err);
  loggers_.emplace(std::string(name), logger);
  return logger;
}

void LogHub::set_callback(LogCallback fn, void* user) { callback_sink_->set(fn, user); }

void LogHub::set_level(LogLevel level) {
  std::lock_guard<std::mutex> lock(mutex_);
  level_ = level;
  for (auto& kv : loggers_) kv.second->set_level(to_spdlog(level));
}

LogLevel LogHub::level() const {
  std::lock_guard<std::mutex> lock(mutex_);
  return level_;
}

void LogHub::flush() {
  std::lock_guard<std::mutex> lock(mutex_);
  for (auto& kv : loggers_) kv.second->flush();
}

}  // namespace cropsim::foundation
