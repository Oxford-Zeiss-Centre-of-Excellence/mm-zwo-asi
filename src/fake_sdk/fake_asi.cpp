// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2026, the mm-zwo-asi contributors
//
// A fake ASICamera2 library: the same C API as ZWO's SDK (ASICamera2.h),
// synthetic frames, a simulated TEC, and *strict* enforcement of the SDK rules
// the real camera relies on (docs/dev/camera-rules.md). Wherever the real SDK
// would hang, corrupt data or silently misbehave, the fake returns an error
// AND records a protocol violation (ZWOFake_ViolationCount) so tests fail.
//
// Camera description comes from JSON in the fixture schema
// (docs/dev/fake-sdk-and-fixtures.md):
//   ZWO_FAKE_FIXTURE=<dir>   captured fixture (camera_info.json, controls.json, ...)
//   ZWO_FAKE_MODEL=<name>    built-in synthetic model: asi6200mm (default), synthetic12
//   ZWO_FAKE_NUM_CAMERAS=<n> how many identical cameras to pretend (default 1, 0 allowed)
//   ZWO_FAKE_TIME_SCALE=<f>  multiply all simulated durations (default 1.0)

#include "ASICamera2.h"
#include "zwo_fake.h"
#include "fake_models.hpp"  // generated: built-in model JSON strings

#include <nlohmann/json.hpp>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <type_traits>
#include <vector>

using json = nlohmann::json;
using Clock = std::chrono::steady_clock;

namespace {

// ---------------------------------------------------------------------------
// model description (fixture schema)
// ---------------------------------------------------------------------------

struct ControlState {
    ASI_CONTROL_CAPS caps{};
    long value = 0;
    bool is_auto = false;
};

struct Model {
    ASI_CAMERA_INFO info{};
    std::vector<ControlState> controls;
    int offset_highest_dr = 0, offset_unity_gain = 0, gain_lowest_rn = 0, offset_lowest_rn = 0;
    std::vector<ASI_CAMERA_MODE> modes{ASI_MODE_NORMAL};
    std::map<int, std::pair<int, int>> roi_limits;  // bin -> (max_w, max_h)
    int width_multiple = 8;
    int height_multiple = 2;
    std::string sdk_version = "1.42 (fake)";
    std::string serial = "0000000000000000";
    struct DarkStat {
        int bin, gain, offset;
        double mean, std;
    };
    std::vector<DarkStat> darks;  // from darks/summary.json (captured fixtures only)
};

template <typename T>
T jget(const json& j, const char* key, T fallback) {
    auto it = j.find(key);
    if (it == j.end() || it->is_null()) return fallback;
    if constexpr (std::is_arithmetic_v<T>) {
        if (it->is_boolean()) return static_cast<T>(it->get<bool>() ? 1 : 0);
        if (!it->is_number()) return fallback;
    } else {
        if (!it->is_string()) return fallback;
    }
    return it->get<T>();
}

ASI_BOOL jbool(const json& j, const char* key) {
    return jget<int>(j, key, 0) ? ASI_TRUE : ASI_FALSE;
}

void copy_str(char* dst, std::size_t n, const std::string& s) {
    std::strncpy(dst, s.c_str(), n - 1);
    dst[n - 1] = '\0';
}

Model parse_model(const json& camera_info, const json& controls, const json& gain_offset,
                  const json& modes, const json& roi_limits) {
    Model m;
    ASI_CAMERA_INFO& i = m.info;
    copy_str(i.Name, sizeof(i.Name), jget<std::string>(camera_info, "Name", "ZWO fake camera"));
    i.MaxHeight = jget<long>(camera_info, "MaxHeight", 1080);
    i.MaxWidth = jget<long>(camera_info, "MaxWidth", 1920);
    i.IsColorCam = jbool(camera_info, "IsColorCam");
    i.BayerPattern = static_cast<ASI_BAYER_PATTERN>(jget<int>(camera_info, "BayerPattern", 0));
    {
        int k = 0;
        if (camera_info.contains("SupportedBins"))
            for (const auto& b : camera_info["SupportedBins"]) {
                if (k >= 15) break;
                const int v = b.get<int>();
                if (v <= 0) break;
                i.SupportedBins[k++] = v;
            }
        if (k == 0) i.SupportedBins[k++] = 1;
        i.SupportedBins[k] = 0;
    }
    {
        int k = 0;
        if (camera_info.contains("SupportedVideoFormat"))
            for (const auto& f : camera_info["SupportedVideoFormat"]) {
                if (k >= 7) break;
                const int v = f.get<int>();
                if (v < 0) break;
                i.SupportedVideoFormat[k++] = static_cast<ASI_IMG_TYPE>(v);
            }
        if (k == 0) i.SupportedVideoFormat[k++] = ASI_IMG_RAW8;
        i.SupportedVideoFormat[k] = ASI_IMG_END;
    }
    i.PixelSize = jget<double>(camera_info, "PixelSize", 3.76);
    i.MechanicalShutter = jbool(camera_info, "MechanicalShutter");
    i.ST4Port = jbool(camera_info, "ST4Port");
    i.IsCoolerCam = jbool(camera_info, "IsCoolerCam");
    i.IsUSB3Host = jbool(camera_info, "IsUSB3Host");
    i.IsUSB3Camera = jbool(camera_info, "IsUSB3Camera");
    i.ElecPerADU = jget<float>(camera_info, "ElecPerADU", 1.0f);
    i.BitDepth = jget<int>(camera_info, "BitDepth", 16);
    i.IsTriggerCam = jbool(camera_info, "IsTriggerCam");
    m.sdk_version = jget<std::string>(camera_info, "sdk_version", m.sdk_version);
    m.serial = jget<std::string>(camera_info, "serial", m.serial);

    for (const auto& c : controls) {
        ControlState s;
        s.caps.ControlType = static_cast<ASI_CONTROL_TYPE>(jget<int>(c, "ControlType", 0));
        copy_str(s.caps.Name, sizeof(s.caps.Name), jget<std::string>(c, "Name", ""));
        copy_str(s.caps.Description, sizeof(s.caps.Description), jget<std::string>(c, "Description", ""));
        s.caps.MaxValue = jget<long>(c, "MaxValue", 0);
        s.caps.MinValue = jget<long>(c, "MinValue", 0);
        s.caps.DefaultValue = jget<long>(c, "DefaultValue", 0);
        s.caps.IsAutoSupported = jbool(c, "IsAutoSupported");
        s.caps.IsWritable = jbool(c, "IsWritable");
        s.value = jget<long>(c, "current_value", s.caps.DefaultValue);
        s.is_auto = jget<int>(c, "current_auto", 0) != 0;
        m.controls.push_back(s);
    }

    m.offset_highest_dr = jget<int>(gain_offset, "Offset_HighestDR", 0);
    m.offset_unity_gain = jget<int>(gain_offset, "Offset_UnityGain", 0);
    m.gain_lowest_rn = jget<int>(gain_offset, "Gain_LowestRN", 0);
    m.offset_lowest_rn = jget<int>(gain_offset, "Offset_LowestRN", 0);

    if (modes.contains("supported_modes")) {
        m.modes.clear();
        for (const auto& v : modes["supported_modes"]) m.modes.push_back(static_cast<ASI_CAMERA_MODE>(v.get<int>()));
        if (m.modes.empty()) m.modes.push_back(ASI_MODE_NORMAL);
    }

    for (auto it = roi_limits.begin(); it != roi_limits.end(); ++it) {
        if (it.key() == "width_multiple") m.width_multiple = it->get<int>();
        else if (it.key() == "height_multiple") m.height_multiple = it->get<int>();
        else if (it->is_object())
            m.roi_limits[std::stoi(it.key())] = {jget<int>(*it, "max_width", 0), jget<int>(*it, "max_height", 0)};
    }
    return m;
}

json read_json_file(const std::string& path, bool required) {
    std::ifstream f(path);
    if (!f) {
        if (required) throw std::runtime_error("fake ASI SDK: cannot read " + path);
        return json::object();
    }
    return json::parse(f);
}

Model load_fixture(const std::string& dir) {
    const json meta = read_json_file(dir + "/capture_meta.json", false);
    if (meta.is_object() && jget<int>(meta, "exit_code", 0) != 0)
        throw std::runtime_error("fixture " + dir + " is incomplete (capture_meta.json exit_code != 0)");
    const json controls = read_json_file(dir + "/controls.json", true);
    Model m = parse_model(read_json_file(dir + "/camera_info.json", true),
                          controls.is_array() ? controls : json::array(),
                          read_json_file(dir + "/gain_offset.json", false),
                          read_json_file(dir + "/modes.json", false),
                          read_json_file(dir + "/roi_limits.json", false));
    // Dark frames are synthesised from the captured statistics; the .npy
    // files themselves are not needed (and the big ones are not in git).
    const json darks = read_json_file(dir + "/darks/summary.json", false);
    if (darks.is_object() && darks.contains("frames"))
        for (const auto& f : darks["frames"])
            m.darks.push_back({jget<int>(f, "bin", 1), jget<int>(f, "gain", 0), jget<int>(f, "offset", 0),
                               jget<double>(f, "mean", 0.0), jget<double>(f, "std", 0.0)});
    return m;
}

Model load_model() {
    const char* fixture = std::getenv("ZWO_FAKE_FIXTURE");
    if (fixture && *fixture) return load_fixture(fixture);
    const char* name = std::getenv("ZWO_FAKE_MODEL");
    const std::string model = (name && *name) ? name : "asi6200mm";
    const char* text = zwo_fake_models::find(model);
    if (!text) throw std::runtime_error("fake ASI SDK: unknown ZWO_FAKE_MODEL '" + model + "'");
    const json j = json::parse(text);
    return parse_model(j.at("camera_info"), j.at("controls"), j.value("gain_offset", json::object()),
                       j.value("modes", json::object()), j.value("roi_limits", json::object()));
}

double env_double(const char* key, double fallback) {
    const char* v = std::getenv(key);
    if (!v || !*v) return fallback;
    try {
        return std::stod(v);
    } catch (...) {
        return fallback;
    }
}

// ---------------------------------------------------------------------------
// one simulated camera
// ---------------------------------------------------------------------------

enum class State { Idle, Exposing, Video };

struct FakeCamera {
    Model model;
    double time_scale = 1.0;

    std::mutex mutex;
    bool open = false;
    bool initialized = false;

    int width = 0, height = 0, bin = 1;
    ASI_IMG_TYPE img_type = ASI_IMG_RAW8;
    int start_x = 0, start_y = 0;
    ASI_CAMERA_MODE camera_mode = ASI_MODE_NORMAL;

    State state = State::Idle;
    ASI_EXPOSURE_STATUS exp_status = ASI_EXP_IDLE;
    Clock::time_point exp_start;
    double exp_total_ms = 0;
    unsigned long long snap_counter = 0;
    bool exposure_is_dark = false;
    std::uint64_t noise_state = 0x9E3779B97F4A7C15ull;

    Clock::time_point video_start;
    long long last_video_frame = -1;
    int dropped = 0;
    int pending_soft_triggers = 0;
    std::atomic<int> reads_in_flight{0};
    std::atomic<bool> video_stopped{false};

    // TEC simulation
    double temperature_c = 20.0;
    double ambient_c = 20.0;
    Clock::time_point temp_updated = Clock::now();

    int violations = 0;
    std::string last_violation;
    int last_wait_ms = -1;

    void violate(const std::string& what) {
        ++violations;
        last_violation = what;
    }

    ControlState* control(int type) {
        for (auto& c : model.controls)
            if (static_cast<int>(c.caps.ControlType) == type) return &c;
        return nullptr;
    }
    long control_value(int type, long fallback) {
        ControlState* c = control(type);
        return c ? c->value : fallback;
    }

    std::pair<int, int> max_size(int b) const {
        auto it = model.roi_limits.find(b);
        if (it != model.roi_limits.end() && it->second.first > 0) return it->second;
        return {static_cast<int>(model.info.MaxWidth / b), static_cast<int>(model.info.MaxHeight / b)};
    }

    bool bin_supported(int b) const {
        for (int v : model.info.SupportedBins) {
            if (v <= 0) break;
            if (v == b) return true;
        }
        return false;
    }
    bool type_supported(ASI_IMG_TYPE t) const {
        for (ASI_IMG_TYPE v : model.info.SupportedVideoFormat) {
            if (v == ASI_IMG_END) break;
            if (v == t) return true;
        }
        return false;
    }

    int bytes_per_pixel() const {
        switch (img_type) {
            case ASI_IMG_RAW16: return 2;
            case ASI_IMG_RGB24: return 3;
            default: return 1;
        }
    }
    long frame_bytes() const { return static_cast<long>(width) * height * bytes_per_pixel(); }

    double exposure_ms() { return control_value(ASI_EXPOSURE, 10000) / 1000.0 * time_scale; }
    double readout_ms() const {
        // ~350 MB/s over USB3 (ASI6200 16-bit full frame ~3 fps), 40 MB/s over USB2.
        const double bytes_per_ms = model.info.IsUSB3Host ? 350e3 : 40e3;
        return static_cast<double>(frame_bytes()) / bytes_per_ms * time_scale;
    }
    double frame_period_ms() { return std::max(exposure_ms(), readout_ms()) + 0.05; }

    void update_temperature() {
        const auto now = Clock::now();
        const double dt_s = std::chrono::duration<double>(now - temp_updated).count() / std::max(time_scale, 1e-6);
        temp_updated = now;
        const bool cooler_on = model.info.IsCoolerCam && control_value(ASI_COOLER_ON, 0) != 0;
        double goal = ambient_c;
        double tau_s = 60.0;
        if (cooler_on) {
            // A TEC can pull at most ~35 C below ambient.
            goal = std::max(static_cast<double>(control_value(ASI_TARGET_TEMP, 0)), ambient_c - 35.0);
            tau_s = 30.0;
        }
        temperature_c += (goal - temperature_c) * (1.0 - std::exp(-dt_s / tau_s));
        if (ControlState* p = control(ASI_COOLER_POWER_PERC))
            p->value = cooler_on ? std::lround(std::clamp((ambient_c - temperature_c) / 35.0 * 100.0, 0.0, 100.0)) : 0;
        if (ControlState* t = control(ASI_TEMPERATURE)) t->value = std::lround(temperature_c * 10.0);
    }

    void reset_format() {
        bin = 1;
        img_type = ASI_IMG_RAW8;  // SDK default after ASIInitCamera
        const auto ms = max_size(1);
        width = ms.first - ms.first % model.width_multiple;
        height = ms.second - ms.second % model.height_multiple;
        start_x = start_y = 0;
    }

    // Dark frame (ASIStartExposure(..., bIsDark=TRUE)) from captured statistics:
    // approximately normal noise with the mean/std recorded for the closest
    // (bin, gain, offset). Returns false if the fixture has no dark data.
    bool render_dark(unsigned char* buf) {
        if (model.darks.empty()) return false;
        const long gain = control_value(ASI_GAIN, 0), offset = control_value(ASI_OFFSET, 0);
        const Model::DarkStat* best = nullptr;
        long best_score = 0;
        for (const auto& d : model.darks) {
            const long score = (d.bin == bin ? 0 : 100000) + std::labs(d.gain - gain) * 10 + std::labs(d.offset - offset);
            if (!best || score < best_score) {
                best = &d;
                best_score = score;
            }
        }
        const std::size_t n = static_cast<std::size_t>(width) * height;
        for (std::size_t i = 0; i < n; ++i) {
            double u = 0;  // Irwin-Hall(4): mean 2, variance 1/3
            for (int k = 0; k < 4; ++k) {
                noise_state = noise_state * 6364136223846793005ull + 1442695040888963407ull;
                u += static_cast<double>(noise_state >> 11) / 9007199254740992.0;
            }
            const double v = std::clamp(best->mean + (u - 2.0) * std::sqrt(3.0) * best->std, 0.0, 65535.0);
            const auto v16 = static_cast<std::uint16_t>(v);
            if (img_type == ASI_IMG_RAW16) std::memcpy(buf + 2 * i, &v16, 2);
            else if (img_type == ASI_IMG_RGB24) buf[3 * i] = buf[3 * i + 1] = buf[3 * i + 2] = static_cast<unsigned char>(v16 >> 8);
            else buf[i] = static_cast<unsigned char>(v16 >> 8);
        }
        return true;
    }

    // Synthetic image: a ramp that encodes sensor position and frame index so
    // tests can verify ROI, flip and frame order from pixel values.
    void render(unsigned char* buf, unsigned long long frame) {
        const int depth = std::clamp(model.info.BitDepth, 8, 16);
        const int offset = static_cast<int>(control_value(ASI_OFFSET, 0));
        const long flip = control_value(ASI_FLIP, 0);
        const bool fh = (flip == ASI_FLIP_HORIZ || flip == ASI_FLIP_BOTH);
        const bool fv = (flip == ASI_FLIP_VERT || flip == ASI_FLIP_BOTH);
        const unsigned mask = (depth >= 32) ? 0xFFFFFFFFu : ((1u << depth) - 1u);
        const unsigned base = static_cast<unsigned>(offset * 16 + 13 * frame);
        for (int row = 0; row < height; ++row) {
            const int sy = start_y + (fv ? (height - 1 - row) : row);
            for (int col = 0; col < width; ++col) {
                const int sx = start_x + (fh ? (width - 1 - col) : col);
                const unsigned v = (base + static_cast<unsigned>(sx) + 7u * static_cast<unsigned>(sy)) & mask;
                const std::size_t i = static_cast<std::size_t>(row) * width + col;
                switch (img_type) {
                    case ASI_IMG_RAW16: {
                        // Sensors with < 16 bits deliver MSB-aligned RAW16.
                        const std::uint16_t out = static_cast<std::uint16_t>(v << (16 - depth));
                        std::memcpy(buf + 2 * i, &out, 2);
                        break;
                    }
                    case ASI_IMG_RGB24: {
                        const unsigned char g = static_cast<unsigned char>(v >> (depth - 8));
                        buf[3 * i + 0] = g;
                        buf[3 * i + 1] = static_cast<unsigned char>(g + 1);
                        buf[3 * i + 2] = static_cast<unsigned char>(g + 2);
                        break;
                    }
                    default:
                        buf[i] = static_cast<unsigned char>(v >> (depth - 8));
                        break;
                }
            }
        }
    }
};

// ---------------------------------------------------------------------------
// global registry
// ---------------------------------------------------------------------------

std::mutex g_mutex;
std::vector<std::unique_ptr<FakeCamera>> g_cameras;
bool g_loaded = false;
std::string g_env_key;  // environment the cameras were created from
std::string g_load_error;

std::string env_key() {
    std::string k;
    for (const char* name : {"ZWO_FAKE_FIXTURE", "ZWO_FAKE_MODEL", "ZWO_FAKE_NUM_CAMERAS", "ZWO_FAKE_TIME_SCALE"}) {
        const char* v = std::getenv(name);
        k += name;
        k += '=';
        k += v ? v : "";
        k += ';';
    }
    return k;
}
char g_version[64] = "1.42 (fake)";

bool any_open() {
    for (const auto& c : g_cameras)
        if (c->open) return true;
    return false;
}

void ensure_loaded() {
    if (g_loaded) return;
    g_cameras.clear();
    g_load_error.clear();
    g_loaded = true;
    g_env_key = env_key();
    int n = static_cast<int>(env_double("ZWO_FAKE_NUM_CAMERAS", 1));
    n = std::clamp(n, 0, 8);
    try {
        const Model m = load_model();
        std::strncpy(g_version, m.sdk_version.c_str(), sizeof(g_version) - 1);
        for (int k = 0; k < n; ++k) {
            auto cam = std::make_unique<FakeCamera>();
            cam->model = m;
            cam->model.info.CameraID = k;
            cam->time_scale = std::max(1e-4, env_double("ZWO_FAKE_TIME_SCALE", 1.0));
            if (ControlState* t = cam->control(ASI_TEMPERATURE)) cam->ambient_c = t->value / 10.0;
            cam->temperature_c = cam->ambient_c;
            cam->reset_format();
            g_cameras.push_back(std::move(cam));
        }
    } catch (const std::exception& e) {
        g_load_error = e.what();
        g_cameras.clear();
        std::fprintf(stderr, "fake ASI SDK: %s -> no cameras\n", e.what());
    }
}

FakeCamera* find(int id) {
    std::lock_guard<std::mutex> lock(g_mutex);
    ensure_loaded();
    if (id < 0 || id >= static_cast<int>(g_cameras.size())) return nullptr;
    return g_cameras[static_cast<std::size_t>(id)].get();
}

// Common prologue: camera exists and is open.
#define FAKE_CAMERA_OR_RETURN(id, cam)                       \
    FakeCamera* cam = find(id);                              \
    if (!cam) return ASI_ERROR_INVALID_ID;                   \
    std::unique_lock<std::mutex> lock_(cam->mutex);          \
    if (!cam->open) return ASI_ERROR_CAMERA_CLOSED;

}  // namespace

// ===========================================================================
// ASICamera2 C API
// ===========================================================================

extern "C" {

int ASIGetNumOfConnectedCameras() {
    std::lock_guard<std::mutex> lock(g_mutex);
    // Re-scan when nothing is open and the environment changed. Otherwise the
    // cameras keep their state across close/open, like powered hardware
    // (e.g. the cooler stays on).
    if (!any_open() && env_key() != g_env_key) g_loaded = false;
    ensure_loaded();
    return static_cast<int>(g_cameras.size());
}

int ASIGetProductIDs(int* pPIDs) {
    (void)pPIDs;
    return 0;
}

ASI_BOOL ASICameraCheck(int iVID, int iPID) {
    (void)iPID;
    return iVID == 0x03C3 ? ASI_TRUE : ASI_FALSE;
}

ASI_ERROR_CODE ASIGetCameraProperty(ASI_CAMERA_INFO* pASICameraInfo, int iCameraIndex) {
    if (!pASICameraInfo) return ASI_ERROR_GENERAL_ERROR;
    FakeCamera* cam = find(iCameraIndex);
    if (!cam) return ASI_ERROR_INVALID_INDEX;
    *pASICameraInfo = cam->model.info;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetCameraPropertyByID(int iCameraID, ASI_CAMERA_INFO* pASICameraInfo) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!pASICameraInfo) return ASI_ERROR_GENERAL_ERROR;
    *pASICameraInfo = cam->model.info;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIOpenCamera(int iCameraID) {
    FakeCamera* cam = find(iCameraID);
    if (!cam) return ASI_ERROR_INVALID_ID;
    std::lock_guard<std::mutex> lock(cam->mutex);
    if (!cam->open) {
        cam->open = true;
        cam->initialized = false;
        cam->violations = 0;
        cam->last_violation.clear();
        cam->last_wait_ms = -1;
        cam->snap_counter = 0;
    }
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIInitCamera(int iCameraID) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state != State::Idle) {
        cam->violate("ASIInitCamera while capturing");
        return ASI_ERROR_INVALID_SEQUENCE;
    }
    cam->initialized = true;
    cam->reset_format();
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASICloseCamera(int iCameraID) {
    FakeCamera* cam = find(iCameraID);
    if (!cam) return ASI_ERROR_INVALID_ID;
    std::lock_guard<std::mutex> lock(cam->mutex);
    if (cam->reads_in_flight.load() > 0) cam->violate("ASICloseCamera while ASIGetVideoData is pending");
    cam->video_stopped = true;
    cam->state = State::Idle;
    cam->open = false;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetNumOfControls(int iCameraID, int* piNumberOfControls) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!piNumberOfControls) return ASI_ERROR_GENERAL_ERROR;
    *piNumberOfControls = static_cast<int>(cam->model.controls.size());
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetControlCaps(int iCameraID, int iControlIndex, ASI_CONTROL_CAPS* pControlCaps) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!pControlCaps) return ASI_ERROR_GENERAL_ERROR;
    if (iControlIndex < 0 || iControlIndex >= static_cast<int>(cam->model.controls.size()))
        return ASI_ERROR_INVALID_CONTROL_TYPE;
    *pControlCaps = cam->model.controls[static_cast<std::size_t>(iControlIndex)].caps;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetControlValue(int iCameraID, ASI_CONTROL_TYPE ControlType, long* plValue, ASI_BOOL* pbAuto) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (ControlType == ASI_TEMPERATURE || ControlType == ASI_COOLER_POWER_PERC) cam->update_temperature();
    ControlState* c = cam->control(ControlType);
    if (!c) return ASI_ERROR_INVALID_CONTROL_TYPE;
    if (plValue) *plValue = c->value;
    if (pbAuto) *pbAuto = c->is_auto ? ASI_TRUE : ASI_FALSE;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetControlValue(int iCameraID, ASI_CONTROL_TYPE ControlType, long lValue, ASI_BOOL bAuto) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    ControlState* c = cam->control(ControlType);
    if (!c) return ASI_ERROR_INVALID_CONTROL_TYPE;
    if (!c->caps.IsWritable) return ASI_ERROR_GENERAL_ERROR;
    if ((ControlType == ASI_HARDWARE_BIN || ControlType == ASI_HIGH_SPEED_MODE) && cam->state == State::Video) {
        cam->violate(std::string("changing ") + c->caps.Name + " while video capture is running");
        return ASI_ERROR_VIDEO_MODE_ACTIVE;
    }
    if (ControlType == ASI_COOLER_ON || ControlType == ASI_TARGET_TEMP) cam->update_temperature();
    // The real SDK clamps out-of-range values and returns success.
    c->value = std::clamp(lValue, c->caps.MinValue, c->caps.MaxValue);
    c->is_auto = (bAuto == ASI_TRUE) && c->caps.IsAutoSupported;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetROIFormat(int iCameraID, int iWidth, int iHeight, int iBin, ASI_IMG_TYPE Img_type) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Video) {
        cam->violate("ASISetROIFormat while video capture is running");
        return ASI_ERROR_VIDEO_MODE_ACTIVE;
    }
    if (cam->state == State::Exposing) {
        cam->violate("ASISetROIFormat during an exposure");
        return ASI_ERROR_EXPOSURE_IN_PROGRESS;
    }
    if (!cam->bin_supported(iBin)) return ASI_ERROR_INVALID_SIZE;
    if (!cam->type_supported(Img_type)) return ASI_ERROR_INVALID_IMGTYPE;
    const auto ms = cam->max_size(iBin);
    if (iWidth <= 0 || iHeight <= 0 || iWidth % cam->model.width_multiple != 0 ||
        iHeight % cam->model.height_multiple != 0 || iWidth > ms.first || iHeight > ms.second)
        return ASI_ERROR_INVALID_SIZE;
    cam->width = iWidth;
    cam->height = iHeight;
    cam->bin = iBin;
    cam->img_type = Img_type;
    // Like the real SDK: the ROI is re-centred after a format change.
    cam->start_x = ((ms.first - iWidth) / 2) & ~1;
    cam->start_y = ((ms.second - iHeight) / 2) & ~1;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetROIFormat(int iCameraID, int* piWidth, int* piHeight, int* piBin, ASI_IMG_TYPE* pImg_type) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (piWidth) *piWidth = cam->width;
    if (piHeight) *piHeight = cam->height;
    if (piBin) *piBin = cam->bin;
    if (pImg_type) *pImg_type = cam->img_type;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetStartPos(int iCameraID, int iStartX, int iStartY) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing) {
        cam->violate("ASISetStartPos during an exposure");
        return ASI_ERROR_EXPOSURE_IN_PROGRESS;
    }
    const auto ms = cam->max_size(cam->bin);
    if (iStartX < 0 || iStartY < 0 || iStartX + cam->width > ms.first || iStartY + cam->height > ms.second)
        return ASI_ERROR_OUTOF_BOUNDARY;
    cam->start_x = iStartX;
    cam->start_y = iStartY;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetStartPos(int iCameraID, int* piStartX, int* piStartY) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (piStartX) *piStartX = cam->start_x;
    if (piStartY) *piStartY = cam->start_y;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetDroppedFrames(int iCameraID, int* piDropFrames) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (piDropFrames) *piDropFrames = cam->dropped;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIEnableDarkSubtract(int iCameraID, char* pcBMPPath) {
    (void)pcBMPPath;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_INVALID_PATH;
}

ASI_ERROR_CODE ASIDisableDarkSubtract(int iCameraID) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIStartVideoCapture(int iCameraID) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing) {
        cam->violate("ASIStartVideoCapture during a snap exposure (mode mixing)");
        return ASI_ERROR_EXPOSURE_IN_PROGRESS;
    }
    if (cam->state == State::Video) return ASI_SUCCESS;
    cam->state = State::Video;
    cam->video_stopped = false;
    cam->video_start = Clock::now();
    cam->last_video_frame = -1;
    cam->dropped = 0;
    cam->pending_soft_triggers = 0;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIStopVideoCapture(int iCameraID) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->reads_in_flight.load() > 0)
        cam->violate("ASIStopVideoCapture while ASIGetVideoData is pending (risk of USB hang)");
    cam->video_stopped = true;
    if (cam->state == State::Video) cam->state = State::Idle;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetVideoData(int iCameraID, unsigned char* pBuffer, long lBuffSize, int iWaitms) {
    FakeCamera* cam = find(iCameraID);
    if (!cam) return ASI_ERROR_INVALID_ID;
    std::unique_lock<std::mutex> lock(cam->mutex);
    if (!cam->open) return ASI_ERROR_CAMERA_CLOSED;
    cam->last_wait_ms = iWaitms;
    if (cam->state != State::Video) {
        cam->violate(cam->state == State::Exposing ? "ASIGetVideoData during a snap exposure (mode mixing)"
                                                   : "ASIGetVideoData without ASIStartVideoCapture");
        return ASI_ERROR_INVALID_SEQUENCE;
    }
    if (!pBuffer || lBuffSize < cam->frame_bytes()) return ASI_ERROR_BUFFER_TOO_SMALL;

    cam->reads_in_flight++;
    const auto deadline =
        Clock::now() + std::chrono::microseconds(static_cast<long long>(std::max(0, iWaitms) * 1000.0 * cam->time_scale));
    ASI_ERROR_CODE rc = ASI_ERROR_TIMEOUT;
    for (;;) {
        if (cam->video_stopped || cam->state != State::Video) {
            rc = ASI_ERROR_INVALID_SEQUENCE;
            break;
        }
        const double period = cam->frame_period_ms();
        const auto now = Clock::now();
        long long frame = -1;
        if (cam->camera_mode == ASI_MODE_NORMAL) {
            const double elapsed = std::chrono::duration<double, std::milli>(now - cam->video_start).count();
            const long long available = static_cast<long long>(elapsed / period) - 1;
            if (available > cam->last_video_frame) frame = available;
        } else if (cam->pending_soft_triggers > 0) {
            // trigger modes: one frame per ASISendSoftTrigger (hardware edges are never simulated)
            --cam->pending_soft_triggers;
            frame = cam->last_video_frame + 1;
        }
        if (frame >= 0) {
            if (frame > cam->last_video_frame + 1)
                cam->dropped += static_cast<int>(frame - cam->last_video_frame - 1);
            cam->last_video_frame = frame;
            cam->render(pBuffer, static_cast<unsigned long long>(frame));
            rc = ASI_SUCCESS;
            break;
        }
        if (now >= deadline) break;
        lock.unlock();
        std::this_thread::sleep_for(std::chrono::microseconds(500));
        lock.lock();
    }
    cam->reads_in_flight--;
    return rc;
}

ASI_ERROR_CODE ASIGetVideoDataGPS(int iCameraID, unsigned char* pBuffer, long lBuffSize, int iWaitms,
                                  ASI_GPS_DATA* gpsData) {
    (void)pBuffer; (void)lBuffSize; (void)iWaitms; (void)gpsData;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_GPS_NOT_SUPPORTED;
}

ASI_ERROR_CODE ASIPulseGuideOn(int iCameraID, ASI_GUIDE_DIRECTION direction) {
    (void)direction;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return cam->model.info.ST4Port ? ASI_SUCCESS : ASI_ERROR_GENERAL_ERROR;
}

ASI_ERROR_CODE ASIPulseGuideOff(int iCameraID, ASI_GUIDE_DIRECTION direction) {
    return ASIPulseGuideOn(iCameraID, direction);
}

ASI_ERROR_CODE ASIStartExposure(int iCameraID, ASI_BOOL bIsDark) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Video) {
        cam->violate("ASIStartExposure while video capture is running (mode mixing)");
        return ASI_ERROR_VIDEO_MODE_ACTIVE;
    }
    if (cam->state == State::Exposing) {
        cam->violate("ASIStartExposure while an exposure is already running");
        return ASI_ERROR_EXPOSURE_IN_PROGRESS;
    }
    cam->state = State::Exposing;
    cam->exposure_is_dark = (bIsDark == ASI_TRUE);
    cam->exp_status = ASI_EXP_WORKING;
    cam->exp_start = Clock::now();
    cam->exp_total_ms = cam->exposure_ms() + cam->readout_ms();
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIStopExposure(int iCameraID) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing) {
        cam->state = State::Idle;
        cam->exp_status = ASI_EXP_FAILED;
    }
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetExpStatus(int iCameraID, ASI_EXPOSURE_STATUS* pExpStatus) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing && cam->exp_status == ASI_EXP_WORKING) {
        const double elapsed = std::chrono::duration<double, std::milli>(Clock::now() - cam->exp_start).count();
        if (elapsed >= cam->exp_total_ms) cam->exp_status = ASI_EXP_SUCCESS;
    }
    if (pExpStatus) *pExpStatus = cam->exp_status;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetDataAfterExp(int iCameraID, unsigned char* pBuffer, long lBuffSize) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state != State::Exposing || cam->exp_status != ASI_EXP_SUCCESS) {
        cam->violate("ASIGetDataAfterExp without a finished exposure");
        return ASI_ERROR_GENERAL_ERROR;
    }
    if (!pBuffer || lBuffSize < cam->frame_bytes()) return ASI_ERROR_BUFFER_TOO_SMALL;
    if (!cam->exposure_is_dark || !cam->render_dark(pBuffer)) cam->render(pBuffer, cam->snap_counter);
    cam->snap_counter++;
    cam->state = State::Idle;
    cam->exp_status = ASI_EXP_IDLE;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetDataAfterExpGPS(int iCameraID, unsigned char* pBuffer, long lBuffSize, ASI_GPS_DATA* gpsData) {
    (void)pBuffer; (void)lBuffSize; (void)gpsData;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_GPS_NOT_SUPPORTED;
}

ASI_ERROR_CODE ASIGetID(int iCameraID, ASI_ID* pID) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (pID) std::memset(pID->id, 0, sizeof(pID->id));
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetID(int iCameraID, ASI_ID ID) {
    (void)ID;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetGainOffset(int iCameraID, int* pOffset_HighestDR, int* pOffset_UnityGain, int* pGain_LowestRN,
                                int* pOffset_LowestRN) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (pOffset_HighestDR) *pOffset_HighestDR = cam->model.offset_highest_dr;
    if (pOffset_UnityGain) *pOffset_UnityGain = cam->model.offset_unity_gain;
    if (pGain_LowestRN) *pGain_LowestRN = cam->model.gain_lowest_rn;
    if (pOffset_LowestRN) *pOffset_LowestRN = cam->model.offset_lowest_rn;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetLMHGainOffset(int iCameraID, int* pLGain, int* pMGain, int* pHGain, int* pHOffset) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (pLGain) *pLGain = 0;
    if (pMGain) *pMGain = cam->model.gain_lowest_rn;
    if (pHGain) *pHGain = static_cast<int>(cam->control(ASI_GAIN) ? cam->control(ASI_GAIN)->caps.MaxValue : 0);
    if (pHOffset) *pHOffset = cam->model.offset_lowest_rn;
    return ASI_SUCCESS;
}

char* ASIGetSDKVersion() { return g_version; }

ASI_ERROR_CODE ASIGetCameraSupportMode(int iCameraID, ASI_SUPPORTED_MODE* pSupportedMode) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (!pSupportedMode) return ASI_ERROR_GENERAL_ERROR;
    std::size_t k = 0;
    for (; k < cam->model.modes.size() && k < 15; ++k) pSupportedMode->SupportedCameraMode[k] = cam->model.modes[k];
    pSupportedMode->SupportedCameraMode[k] = ASI_MODE_END;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetCameraMode(int iCameraID, ASI_CAMERA_MODE* mode) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (mode) *mode = cam->camera_mode;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetCameraMode(int iCameraID, ASI_CAMERA_MODE mode) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) {
        cam->violate("ASISetCameraMode on a camera without trigger support");
        return ASI_ERROR_INVALID_MODE;
    }
    if (cam->state == State::Video) {
        cam->violate("ASISetCameraMode while video capture is running");
        return ASI_ERROR_VIDEO_MODE_ACTIVE;
    }
    if (std::find(cam->model.modes.begin(), cam->model.modes.end(), mode) == cam->model.modes.end())
        return ASI_ERROR_INVALID_MODE;
    cam->camera_mode = mode;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISendSoftTrigger(int iCameraID, ASI_BOOL bStart) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (bStart == ASI_TRUE && cam->state == State::Video) cam->pending_soft_triggers++;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetSerialNumber(int iCameraID, ASI_SN* pSN) {
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!pSN) return ASI_ERROR_GENERAL_ERROR;
    std::memset(pSN->id, 0, sizeof(pSN->id));
    const std::string& s = cam->model.serial;
    for (std::size_t k = 0; k < 8 && 2 * k + 1 < s.size(); ++k)
        pSN->id[k] = static_cast<unsigned char>(std::strtoul(s.substr(2 * k, 2).c_str(), nullptr, 16));
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetTriggerOutputIOConf(int iCameraID, ASI_TRIG_OUTPUT_PIN pin, ASI_BOOL bPinHigh, long lDelay,
                                         long lDuration) {
    (void)pin; (void)bPinHigh; (void)lDelay; (void)lDuration;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return cam->model.info.IsTriggerCam ? ASI_SUCCESS : ASI_ERROR_INVALID_MODE;
}

ASI_ERROR_CODE ASIGetTriggerOutputIOConf(int iCameraID, ASI_TRIG_OUTPUT_PIN pin, ASI_BOOL* bPinHigh, long* lDelay,
                                         long* lDuration) {
    (void)pin;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (bPinHigh) *bPinHigh = ASI_TRUE;
    if (lDelay) *lDelay = 0;
    if (lDuration) *lDuration = 0;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGPSGetData(int iCameraID, ASI_GPS_DATA* startLineGPSData, ASI_GPS_DATA* endLineGPSData) {
    (void)startLineGPSData; (void)endLineGPSData;
    FAKE_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_GPS_NOT_SUPPORTED;
}

// ===========================================================================
// fake-only test hooks (zwo_fake.h)
// ===========================================================================

int ZWOFake_IsFake(void) { return 1; }

int ZWOFake_Reset(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (any_open()) return -1;
    g_loaded = false;
    g_cameras.clear();
    return 0;
}

int ZWOFake_ViolationCount(int id) {
    FakeCamera* cam = find(id);
    if (!cam) return -1;
    std::lock_guard<std::mutex> lock(cam->mutex);
    return cam->violations;
}

const char* ZWOFake_LastViolation(int id) {
    static thread_local std::string copy;
    FakeCamera* cam = find(id);
    if (!cam) return "";
    std::lock_guard<std::mutex> lock(cam->mutex);
    copy = cam->last_violation;
    return copy.c_str();
}

int ZWOFake_LastVideoWaitMs(int id) {
    FakeCamera* cam = find(id);
    if (!cam) return -1;
    std::lock_guard<std::mutex> lock(cam->mutex);
    return cam->last_wait_ms;
}

unsigned ZWOFake_PatternValue(int sx, int sy, unsigned long long frame, int offset, int bit_depth) {
    const int depth = std::clamp(bit_depth, 8, 16);
    const unsigned mask = (1u << depth) - 1u;
    return (static_cast<unsigned>(offset * 16 + 13 * frame) + static_cast<unsigned>(sx) + 7u * static_cast<unsigned>(sy)) &
           mask;
}

}  // extern "C"
