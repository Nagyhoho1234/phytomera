#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <system_error>

#ifdef _WIN32
#include <Windows.h>
#include <fcntl.h>
#include <io.h>
#else
#include <sys/stat.h>
#include <unistd.h>
#endif

#include <CLI/CLI.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/foundation/status.hpp"
#include "cropsim/research/prescribed_architecture.hpp"

#include "command.hpp"

namespace {

namespace fs = std::filesystem;
namespace architecture = cropsim::research::prescribed_architecture_v1;
namespace foundation = cropsim::foundation;
using cropsim::cli::GlobalOptions;
using cropsim::cli::write_w4_bundle_atomically;

std::string input_path;
std::optional<std::string> output_path;

[[noreturn]] void io_error(std::string message) {
  throw foundation::ErrorException({foundation::ErrorCode::io, std::move(message), {}});
}

fs::path native_path(const std::string& path) {
  return fs::path(std::u8string(path.begin(), path.end()));
}

#ifdef _WIN32
using FileIdentity = FILE_ID_INFO;

std::string windows_error(DWORD error) {
  return std::error_code(static_cast<int>(error), std::system_category()).message();
}

FileIdentity identify(HANDLE file, const std::string& context) {
  if (GetFileType(file) != FILE_TYPE_DISK) io_error(context + ": expected a regular file");
  FileIdentity identity{};
  if (!GetFileInformationByHandleEx(file, FileIdInfo, &identity, static_cast<DWORD>(sizeof(identity))))
    io_error(context + ": cannot identify file: " + windows_error(GetLastError()));
  return identity;
}

FileIdentity input_identity(std::FILE* file, const std::string& context) {
  return identify(reinterpret_cast<HANDLE>(_get_osfhandle(_fileno(file))), context);
}

void check_output(const fs::path& path, const FileIdentity& input, const std::string& context) {
  const DWORD attributes = GetFileAttributesW(path.c_str());
  if (attributes == INVALID_FILE_ATTRIBUTES) {
    const DWORD error = GetLastError();
    if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND) return;
    io_error(context + ": " + windows_error(error));
  }
  if ((attributes & FILE_ATTRIBUTE_REPARSE_POINT) != 0) io_error(context + ": destination is a reparse point");
  if ((attributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_DEVICE)) != 0)
    io_error(context + ": destination must be a regular file");

  const HANDLE handle = CreateFileW(path.c_str(), FILE_READ_ATTRIBUTES,
                                    FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr,
                                    OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
  if (handle == INVALID_HANDLE_VALUE) io_error(context + ": " + windows_error(GetLastError()));
  const std::unique_ptr<void, decltype(&CloseHandle)> target(handle, CloseHandle);
  const auto identity = identify(target.get(), context);
  if (identity.VolumeSerialNumber == input.VolumeSerialNumber &&
      std::ranges::equal(identity.FileId.Identifier, input.FileId.Identifier))
    io_error(context + ": destination aliases the input");
}
#else
using FileIdentity = struct stat;

FileIdentity input_identity(std::FILE* file, const std::string& context) {
  FileIdentity identity{};
  if (fstat(fileno(file), &identity) != 0)
    io_error(context + ": cannot identify file: " + std::error_code(errno, std::generic_category()).message());
  if (!S_ISREG(identity.st_mode)) io_error(context + ": expected a regular file");
  return identity;
}

void check_output(const fs::path& path, const FileIdentity& input, const std::string& context) {
  FileIdentity identity{};
  if (lstat(path.c_str(), &identity) != 0) {
    const int error = errno;
    if (error == ENOENT) return;
    io_error(context + ": " + std::error_code(error, std::generic_category()).message());
  }
  if (!S_ISREG(identity.st_mode)) io_error(context + ": destination must be a regular file");
  if (identity.st_dev == input.st_dev && identity.st_ino == input.st_ino)
    io_error(context + ": destination aliases the input");
}
#endif

struct Input {
  std::string bytes;
  FileIdentity identity;
};

Input read_input(const std::string& name) {
  const auto context = "parse input " + name;
  const auto path = native_path(name);
  std::error_code status_error;
  const auto status = fs::status(path, status_error);
  if (status_error) io_error(context + ": " + status_error.message());
  if (!fs::is_regular_file(status)) io_error(context + ": expected a regular file");

#ifdef _WIN32
  std::FILE* handle = nullptr;
  const int open_error = _wfopen_s(&handle, path.c_str(), L"rb");
#else
  std::FILE* handle = std::fopen(path.c_str(), "rb");
  const int open_error = handle ? 0 : errno;
#endif
  if (!handle) io_error(context + ": " + std::error_code(open_error, std::generic_category()).message());
  const std::unique_ptr<std::FILE, decltype(&std::fclose)> file(handle, std::fclose);
  Input input{{}, input_identity(file.get(), context)};

  std::array<char, 64 * 1024> buffer{};
  for (;;) {
    const auto request = std::min(buffer.size(), architecture::max_input_bytes + 1 - input.bytes.size());
    const auto count = std::fread(buffer.data(), 1, request, file.get());
    if (count > architecture::max_input_bytes - input.bytes.size())
      throw std::invalid_argument("parse: input exceeds 16777216 bytes");
    input.bytes.append(buffer.data(), count);
    if (count < request) {
      if (std::ferror(file.get())) io_error(context + ": read failed");
      return input;
    }
  }
}

void setup(CLI::App& app) {
  app.description("Replay a prescribed plant architecture and fruit lifecycle scenario.");
  app.add_option("input", input_path, "UTF-8 JSON scenario file")->required();
  app.add_option("--out", output_path, "Result file. Defaults to stdout.");
}

int run(const GlobalOptions&) {
  const auto input = read_input(input_path);
  const auto result = architecture::evaluate(architecture::parse_input(input.bytes));
  std::string serialized;
  try {
    serialized = result.dump() + '\n';
  } catch (const nlohmann::json::exception& error) {
    io_error("publication serialization: " + std::string(error.what()));
  }

  if (output_path) {
    const auto context = "publication " + *output_path;
    check_output(native_path(*output_path), input.identity, context);
    try {
      write_w4_bundle_atomically(*output_path, serialized);
    } catch (const foundation::ErrorException& error) {
      io_error(context + ": " + error.what());
    }
  } else {
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) == -1) io_error("publication stdout: cannot set binary mode");
#endif
    if (std::fwrite(serialized.data(), 1, serialized.size(), stdout) != serialized.size() ||
        std::fflush(stdout) != 0)
      io_error("publication stdout: write failed");
  }
  return cropsim::cli::exit_code::ok;
}

} // namespace

CROPSIM_CLI_COMMAND("prescribed-architecture", setup, run);
