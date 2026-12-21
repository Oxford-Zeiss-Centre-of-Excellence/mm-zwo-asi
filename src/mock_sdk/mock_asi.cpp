// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// A mock ASICamera2 library: the same C API as ZWO's SDK (ASICamera2.h),
// synthetic frames, a simulated TEC, and *strict* enforcement of the SDK rules
// the real camera relies on (docs/dev/camera-rules.md). Wherever the real SDK
// would hang, corrupt data or silently misbehave, the mock returns an error
// AND records a protocol violation (ZWOMock_ViolationCount) so tests fail.
//
// Camera description comes from JSON in the fixture schema
// (docs/dev/mock-sdk-and-fixtures.md):
//   ZWO_MOCK_FIXTURE=<dir>   captured fixture (camera_info.json, controls.json, ...)
//   ZWO_MOCK_MODEL=<name>    built-in synthetic model: asi6200mm (default), synthetic12
//   ZWO_MOCK_NUM_CAMERAS=<n> how many identical cameras to pretend (default 1, 0 allowed)
//   ZWO_MOCK_TIME_SCALE=<f>  multiply all simulated durations (default 1.0)

#include "ASICamera2.h"
#include "zwo_mock.h"
#include "mock_models.hpp"  // generated: built-in model JSON strings

#include <nlohmann/json.hpp>

#include <algorithm>
#include <atomic>
#include <cctype>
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
#include <set>
#include <thread>
#include <tuple>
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
    std::string sdk_version = "1.42 (mock)";
    std::string serial = "0000000000000000";  // "" = the camera has no serial number
    struct DarkStat {
        int bin, gain, offset;
        double mean, std;
        // Per-pixel structure from a 32-frame dark stack (capture_darks.py), bin 1 only.
        // temporal_std: median per-pixel read noise; fpn_std: spread of the per-pixel
        // offsets; sigma_ratio: per-pixel read noise / median at the given percentiles;
        // hot pixels: fraction and excess level (10th/50th/90th percentile, ADU).
        double temporal_std = 0, fpn_std = 0, hot_fraction = 0;
        std::vector<double> ratio_pct, ratio;
        std::vector<double> hot_excess;
    };
    std::vector<DarkStat> darks;  // from darks/summary.json (captured fixtures only)
    // Timing (timings.json): full-frame video period and first-frame latency
    // per software bin. Measured on the ASI6200MM Pro (2026-12-18): ~3.1 fps
    // at every bin (binning is done after a full readout) and ~0.75 s until
    // the first frame / a snap.
    std::map<int, std::pair<double, double>> timing;  // bin -> (frame period ms, first-frame latency ms)

    // speed_matrix.json: (HardwareBin, HighSpeedMode, bin, bytes/pixel) ->
    // (full-frame period ms, first-frame latency ms). Measured 2026-12-18:
    // software bin ~3.2 fps at every bin, hardware bin 2/4 ~13 fps, bin 3 ~29 fps.
    std::map<std::tuple<int, int, int, int>, std::pair<double, double>> speed;
    // RAW16 dark level shift vs software bin for (HardwareBin, HighSpeedMode, bin)
    // (hardware bin ~94.7 vs 102.6 ADU; HighSpeedMode ~98.5).
    std::map<std::tuple<int, int, int>, double> dark_shift;
    // Bins at which RAW16 + HighSpeedMode never delivers a frame (rc 11).
    std::set<int> hsm_raw16_timeout_bins;
    // Hardware-bin quirks (hwbin_quirks.json). ASI6200 hardware bin 3: binned
    // columns 3184-3191 are a constant ~24600 ADU stripe in every row, column
    // 3183 is raised; ASISetStartPos moved start x 1592 to 1589.
    struct Stripe {
        int col_lo = 0, col_hi = -1;
        double adu = 0;
        int edge_col = -1;
        double edge_add = 0;
    };
    std::map<int, Stripe> hw_stripes;          // bin -> stripe
    std::map<int, int> hw_start_x_adjust;      // bin -> applied start x shift
    // Hardware-bin dark level: its own offset scale and more noise
    // (offset 10: 94.7 ADU, offset 20: median 112; std 7.4 bin 2, 8.9 bin 3).
    double hw_ref_offset = 10, hw_ref_mean = std::nan(""), hw_adu_per_step = 1.73;
    std::map<int, double> hw_dark_std;

    // dark synthesis
    double offset_adu_per_step = 10.0;
    double tail_fraction = 0, tail_depth_lo = 0, tail_depth_hi = 0;
    double deep_fraction = 0, deep_depth_lo = 0, deep_depth_hi = 0;

    // TEC: the cooler can hold at most max_delta_c below ambient (power 100 %).
    double cooler_ambient_c = std::nan("");
    double cooler_max_delta_c = 35.0;
    double cooler_tau_s = 30.0;
};

// The "serial" of a model: 16 hex digits as given; nullptr (JSON null) = the
// camera has no serial number; anything else, such as "REDACTED" in captured
// fixtures, reads as 16 zeros.
std::string mock_serial(const char* s) {
    if (!s) return "";
    const std::string v(s);
    const bool hex = v.size() == 16 && std::all_of(v.begin(), v.end(), [](unsigned char c) { return std::isxdigit(c); });
    return hex ? v : std::string(16, '0');
}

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
    copy_str(i.Name, sizeof(i.Name), jget<std::string>(camera_info, "Name", "ZWO mock camera"));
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
    if (auto it = camera_info.find("serial"); it != camera_info.end())
        m.serial = it->is_string() ? mock_serial(it->get<std::string>().c_str()) : mock_serial(nullptr);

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
        if (it->is_null()) continue;
        if (it.key() == "width_multiple") m.width_multiple = it->get<int>();
        else if (it.key() == "height_multiple") m.height_multiple = it->get<int>();
        else if (it->is_object())
            m.roi_limits[std::stoi(it.key())] = {jget<int>(*it, "max_width", 0), jget<int>(*it, "max_height", 0)};
    }
    return m;
}

void parse_timings(Model& m, const json& t) {
    if (!t.is_object() || !t.contains("bins")) return;
    const double exp_ms = jget<double>(t, "exposure_us", 1000.0) / 1000.0;
    for (auto it = t["bins"].begin(); it != t["bins"].end(); ++it) {
        const double fps = jget<double>(*it, "video_fps", 0.0);
        const double snap_s = jget<double>(*it, "snap_s_median", 0.0);
        if (fps <= 0 || snap_s <= 0) continue;
        m.timing[std::stoi(it.key())] = {1000.0 / fps, std::max(0.0, snap_s * 1000.0 - exp_ms)};
    }
}

void parse_speed_matrix(Model& m, const json& t) {
    if (!t.is_object() || !t.contains("results")) return;
    const double exp_ms = jget<double>(t, "exposure_us", 1000.0) / 1000.0;
    std::map<std::tuple<int, int, int>, double> dark_mean;
    for (const auto& r : t["results"]) {
        if (!r.is_object()) continue;
        const json rows = r.value("rows", json("full"));
        if (!(rows.is_string() && rows.get<std::string>() == "full")) continue;
        const int hw = jget<int>(r, "hw", 0), hs = jget<int>(r, "hs", 0), bin = jget<int>(r, "bin", 1);
        const int img = jget<int>(r, "img", 2);
        const int bytes = (img == ASI_IMG_RAW16) ? 2 : 1;
        const double fps = jget<double>(r, "fps", 0.0);
        const int frames_ok = jget<int>(r, "frames_ok", 0);
        if (fps > 0 && frames_ok > 0)
            m.speed[{hw, hs, bin, bytes}] = {1000.0 / fps,
                                             std::max(0.0, jget<double>(r, "first_frame_s", 0.0) * 1000.0 - exp_ms)};
        if (img != ASI_IMG_RAW16) continue;
        if (hs && frames_ok == 0 && jget<int>(r, "first_rc", 0) == ASI_ERROR_TIMEOUT)
            m.hsm_raw16_timeout_bins.insert(bin);
        const double mean = jget<double>(r, "dark_mean", 0.0), mx = jget<double>(r, "dark_max", 0.0);
        if (mean > 0 && mx < 50.0 * mean) dark_mean[{hw, hs, bin}] = mean;  // skip striped frames
    }
    for (const auto& [key, mean] : dark_mean) {
        auto base = dark_mean.find({0, 0, std::get<2>(key)});
        if (base != dark_mean.end()) m.dark_shift[key] = mean - base->second;
    }
}

void parse_dark_model(Model& m, const json& d) {
    if (!d.is_object()) return;
    if (d.contains("frames"))
        for (const auto& f : d["frames"])
        {
            Model::DarkStat ds{jget<int>(f, "bin", 1), jget<int>(f, "gain", 0), jget<int>(f, "offset", 0),
                               jget<double>(f, "mean", 0.0), jget<double>(f, "std", 0.0)};
            ds.temporal_std = jget<double>(f, "temporal_std", 0.0);
            ds.fpn_std = jget<double>(f, "fpn_std", 0.0);
            ds.hot_fraction = jget<double>(f, "hot_fraction", 0.0);
            if (f.contains("sigma_ratio") && f["sigma_ratio"].is_object()) {
                ds.ratio_pct = f["sigma_ratio"].value("percent", std::vector<double>{});
                ds.ratio = f["sigma_ratio"].value("ratio", std::vector<double>{});
                if (ds.ratio_pct.size() != ds.ratio.size()) ds.ratio_pct.clear(), ds.ratio.clear();
            }
            if (f.contains("hot_excess_adu")) ds.hot_excess = f["hot_excess_adu"].get<std::vector<double>>();
            m.darks.push_back(std::move(ds));
        }
    m.offset_adu_per_step = jget<double>(d, "offset_adu_per_step", m.offset_adu_per_step);
    if (d.contains("low_tail") && d["low_tail"].is_object()) {
        const json& t = d["low_tail"];
        m.tail_fraction = jget<double>(t, "fraction", 0.0);
        m.deep_fraction = jget<double>(t, "deep_fraction", 0.0);
        if (t.contains("depth_adu") && t["depth_adu"].size() == 2) {
            m.tail_depth_lo = t["depth_adu"][0].get<double>();
            m.tail_depth_hi = t["depth_adu"][1].get<double>();
        }
        if (t.contains("deep_depth_adu") && t["deep_depth_adu"].size() == 2) {
            m.deep_depth_lo = t["deep_depth_adu"][0].get<double>();
            m.deep_depth_hi = t["deep_depth_adu"][1].get<double>();
        }
    }
}

void parse_cooler(Model& m, const json& c) {
    if (!c.is_object()) return;
    m.cooler_ambient_c = jget<double>(c, "ambient_c", m.cooler_ambient_c);
    m.cooler_max_delta_c = jget<double>(c, "max_delta_c", m.cooler_max_delta_c);
    m.cooler_tau_s = jget<double>(c, "tau_s", m.cooler_tau_s);
}

void parse_quirks(Model& m, const json& q) {
    if (!q.is_object()) return;
    if (auto it = q.find("hsm_raw16_timeout_bins"); it != q.end() && it->is_array())
        for (const auto& b : *it)
            if (b.is_number_integer()) m.hsm_raw16_timeout_bins.insert(b.get<int>());
    if (auto it = q.find("hw_bin_stripes"); it != q.end() && it->is_object())
        for (auto s = it->begin(); s != it->end(); ++s) {
            Model::Stripe st;
            if ((*s).contains("cols") && (*s)["cols"].size() == 2) {
                st.col_lo = (*s)["cols"][0].get<int>();
                st.col_hi = (*s)["cols"][1].get<int>();
            }
            st.adu = jget<double>(*s, "adu", 24600.0);
            st.edge_col = jget<int>(*s, "edge_col", -1);
            st.edge_add = jget<double>(*s, "edge_add", 0.0);
            m.hw_stripes[std::stoi(s.key())] = st;
            m.hw_start_x_adjust[std::stoi(s.key())] = jget<int>(*s, "start_x_adjust", 0);
        }
    if (auto it = q.find("hw_bin_dark"); it != q.end() && it->is_object()) {
        m.hw_ref_offset = jget<double>(*it, "ref_offset", m.hw_ref_offset);
        m.hw_ref_mean = jget<double>(*it, "ref_mean", m.hw_ref_mean);
        m.hw_adu_per_step = jget<double>(*it, "adu_per_offset_step", m.hw_adu_per_step);
        if (auto sd = it->find("std"); sd != it->end() && sd->is_object())
            for (auto b = sd->begin(); b != sd->end(); ++b) m.hw_dark_std[std::stoi(b.key())] = b->get<double>();
    }
}

json read_json_file(const std::string& path, bool required) {
    std::ifstream f(path);
    if (!f) {
        if (required) throw std::runtime_error("mock ASI SDK: cannot read " + path);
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
    parse_timings(m, read_json_file(dir + "/timings.json", false));
    parse_speed_matrix(m, read_json_file(dir + "/speed_matrix.json", false));
    parse_dark_model(m, read_json_file(dir + "/darks/summary.json", false));
    // hwbin_quirks.json (measured hardware-bin 3 stripe, start-x adjustment)
    const json hq = read_json_file(dir + "/hwbin_quirks.json", false);
    if (hq.is_object() && hq.contains("hardware_bin_3")) {
        const json& h3 = hq["hardware_bin_3"];
        const int full = jget<int>(h3, "full_width", 0);
        if (full > 0) {
            Model::Stripe st;
            st.col_lo = full - 8;
            st.col_hi = full - 1;
            st.adu = 24600;
            st.edge_col = full - 9;
            st.edge_add = 76;
            m.hw_stripes[3] = st;
        }
        if (h3.contains("edge_roi_check")) {
            const json& e = h3["edge_roi_check"];
            m.hw_start_x_adjust[3] = jget<int>(e, "readback_start_x", 0) - jget<int>(e, "requested_start_x", 0);
        }
    }
    // optional mock-only extras (cooler, low-tail) next to the captured files
    const json extra = read_json_file(dir + "/mock_extra.json", false);
    if (extra.is_object()) {
        parse_cooler(m, extra.value("cooler", json::object()));
        parse_dark_model(m, extra.value("darks", json::object()));
        parse_quirks(m, extra.value("quirks", json::object()));
    }
    return m;
}

Model load_model() {
    const char* fixture = std::getenv("ZWO_MOCK_FIXTURE");
    if (fixture && *fixture) return load_fixture(fixture);
    const char* name = std::getenv("ZWO_MOCK_MODEL");
    const std::string model = (name && *name) ? name : "asi6200mm";
    const char* text = zwo_mock_models::find(model);
    if (!text) throw std::runtime_error("mock ASI SDK: unknown ZWO_MOCK_MODEL '" + model + "'");
    const json j = json::parse(text);
    Model m = parse_model(j.at("camera_info"), j.at("controls"), j.value("gain_offset", json::object()),
                          j.value("modes", json::object()), j.value("roi_limits", json::object()));
    parse_timings(m, j.value("timings", json::object()));
    parse_speed_matrix(m, j.value("speed_matrix", json::object()));
    parse_dark_model(m, j.value("darks", json::object()));
    parse_cooler(m, j.value("cooler", json::object()));
    parse_quirks(m, j.value("quirks", json::object()));
    return m;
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

struct MockCamera {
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
    bool cap_on = false;  // ZWO_MOCK_CAP=1: lens cap on, every frame is a dark frame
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
    // (full-frame period, first-frame latency) in unscaled ms for the current bin
    std::pair<double, double> timing_ms() {
        const int hw = control_value(ASI_HARDWARE_BIN, 0) ? 1 : 0;
        const int hs = control_value(ASI_HIGH_SPEED_MODE, 0) ? 1 : 0;
        const int bytes = img_type == ASI_IMG_RAW16 ? 2 : 1;
        for (const auto& key : {std::make_tuple(hw, hs, bin, bytes), std::make_tuple(hw, hs, bin, 2),
                                std::make_tuple(0, 0, bin, bytes), std::make_tuple(0, 0, bin, 2)}) {
            auto s = model.speed.find(key);
            if (s != model.speed.end()) return s->second;
        }
        auto it = model.timing.find(bin);
        if (it == model.timing.end()) it = model.timing.find(1);
        if (it != model.timing.end()) return it->second;
        // no timings: ~350 MB/s for a 16-bit full frame over USB3 (40 MB/s USB2)
        const double full = static_cast<double>(model.info.MaxWidth) * model.info.MaxHeight * 2.0;
        const double period = full / (model.info.IsUSB3Host ? 350e3 : 40e3);
        return {period, 2.0 * period};
    }
    // The sensor reads every row of the ROI at full resolution; binning does
    // not shorten it, a smaller row range does (measured: 1000 rows -> 20 fps,
    // close to linear).
    double row_fraction() const {
        return std::clamp(static_cast<double>(height) * bin / std::max(1L, model.info.MaxHeight), 0.02, 1.0);
    }
    double readout_ms() { return timing_ms().first * row_fraction() * time_scale; }
    double first_frame_latency_ms() { return timing_ms().second * row_fraction() * time_scale; }
    double frame_period_ms() { return std::max(exposure_ms(), readout_ms()) + 0.05; }
    // ASI6200 (measured): RAW16 + HighSpeedMode never delivers at bin 1 / 3.
    bool hsm_broken() {
        return img_type == ASI_IMG_RAW16 && control_value(ASI_HIGH_SPEED_MODE, 0) != 0 &&
               model.hsm_raw16_timeout_bins.count(bin) != 0;
    }
    const Model::Stripe* hw_stripe() {
        if (control_value(ASI_HARDWARE_BIN, 0) == 0) return nullptr;
        auto it = model.hw_stripes.find(bin);
        return it == model.hw_stripes.end() ? nullptr : &it->second;
    }
    // Stripe value for binned sensor column sx, or < 0 if none.
    static double stripe_value(const Model::Stripe* s, int sx, double level) {
        if (!s) return -1;
        if (sx >= s->col_lo && sx <= s->col_hi) return s->adu;
        if (sx == s->edge_col) return level + s->edge_add;
        return -1;
    }

    void update_temperature() {
        const auto now = Clock::now();
        const double dt_s = std::chrono::duration<double>(now - temp_updated).count() / std::max(time_scale, 1e-6);
        temp_updated = now;
        const bool cooler_on = model.info.IsCoolerCam && control_value(ASI_COOLER_ON, 0) != 0;
        double goal = ambient_c;
        double tau_s = 2.0 * model.cooler_tau_s;
        const double max_delta = std::max(1.0, model.cooler_max_delta_c);
        if (cooler_on) {
            // The TEC holds at most max_delta below ambient, at 100 % power.
            goal = std::max(static_cast<double>(control_value(ASI_TARGET_TEMP, 0)), ambient_c - max_delta);
            tau_s = model.cooler_tau_s;
        }
        temperature_c += (goal - temperature_c) * (1.0 - std::exp(-dt_s / tau_s));
        if (ControlState* p = control(ASI_COOLER_POWER_PERC))
            p->value = cooler_on ? std::lround(std::clamp((ambient_c - temperature_c) / max_delta * 100.0, 0.0, 100.0))
                                 : 0;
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
    // Deterministic per-pixel draws from the sensor position (no state).
    struct PixelDraw {
        double gauss, u_sigma, u_hot, u_level;
    };
    static std::uint64_t mix64(std::uint64_t z) {  // splitmix64 finaliser
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
        return z ^ (z >> 31);
    }
    static PixelDraw pixel_draw(int sx, int sy) {
        std::uint64_t h = mix64((static_cast<std::uint64_t>(static_cast<std::uint32_t>(sy)) << 32) ^
                                static_cast<std::uint32_t>(sx) ^ 0x5EED0F2C0FFEEull);
        auto next = [&h] {
            h = mix64(h + 0x9E3779B97F4A7C15ull);
            return static_cast<double>(h >> 11) / 9007199254740992.0;
        };
        double g = 0;
        for (int k = 0; k < 4; ++k) g += next();
        return {(g - 2.0) * std::sqrt(3.0), next(), next(), next()};
    }
    // Per-pixel read noise / median at percentile p (linear between the measured points).
    static double ratio_at(const Model::DarkStat& d, double p) {
        const auto& x = d.ratio_pct;
        const auto& y = d.ratio;
        if (p <= x.front()) return y.front();
        if (p >= x.back()) return y.back();
        for (std::size_t k = 1; k < x.size(); ++k)
            if (p <= x[k]) return y[k - 1] + (y[k] - y[k - 1]) * (p - x[k - 1]) / (x[k] - x[k - 1]);
        return y.back();
    }
    // Hot-pixel excess from its 10th/50th/90th percentiles, u in [0, 1).
    static double lerp3(const std::vector<double>& q, double u) {
        if (u < 0.5) return q[0] + (q[1] - q[0]) * (u / 0.5);
        return q[1] + (q[2] - q[1]) * ((u - 0.5) / 0.5);
    }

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
        // offset shifts the level linearly (~10 ADU/step on the ASI6200);
        // hardware bin / HighSpeedMode change it too (speed_matrix dark_mean).
        double mean = best->mean + (static_cast<double>(offset) - best->offset) * model.offset_adu_per_step;
        const int hw = control_value(ASI_HARDWARE_BIN, 0) ? 1 : 0;
        const int hs = control_value(ASI_HIGH_SPEED_MODE, 0) ? 1 : 0;
        double sigma = best->std;
        if (hw && !std::isnan(model.hw_ref_mean)) {
            // hardware bin: own level and offset scale, more noise
            mean = model.hw_ref_mean + (static_cast<double>(offset) - model.hw_ref_offset) * model.hw_adu_per_step;
            if (auto it = model.dark_shift.find({0, hs, bin}); hs && it != model.dark_shift.end()) mean += it->second;
            if (auto it = model.hw_dark_std.find(bin); it != model.hw_dark_std.end()) sigma = it->second;
        } else if (auto it = model.dark_shift.find({hw, hs, bin}); it != model.dark_shift.end()) {
            mean += it->second;
        }
        const Model::Stripe* stripe = hw_stripe();
        // A random low tail (bin 1 only; binning averages it away): a few
        // pixels per frame fall ~40-105 ADU below the level, so offset 10
        // (mean ~103) clips some to 0 while offset >= 15 does not.
        const bool tail = bin == 1 && (model.tail_fraction > 0 || model.deep_fraction > 0);
        auto uniform = [this] {
            noise_state = noise_state * 6364136223846793005ull + 1442695040888963407ull;
            return static_cast<double>(noise_state >> 11) / 9007199254740992.0;
        };
        // Fixed per-pixel pattern (lens-cap darks): the same pixel has the same
        // offset, read noise and hot level in every frame, so a dark stack
        // reduces to a real-looking offset map and read-noise map.
        const bool pattern = !hw && bin == 1 && best->temporal_std > 0;
        if (pattern) sigma = best->temporal_std;
        const std::size_t n = static_cast<std::size_t>(width) * height;
        for (std::size_t i = 0; i < n; ++i) {
            double u = 0;  // Irwin-Hall(4): mean 2, variance 1/3
            for (int k = 0; k < 4; ++k) u += uniform();
            double level;
            if (pattern) {
                const int sx = start_x + static_cast<int>(i % static_cast<std::size_t>(width));
                const int sy = start_y + static_cast<int>(i / static_cast<std::size_t>(width));
                const PixelDraw d = pixel_draw(sx, sy);
                double extra = best->fpn_std * d.gauss;
                if (d.u_hot < best->hot_fraction && best->hot_excess.size() == 3)
                    extra += lerp3(best->hot_excess, d.u_level);
                const double r = best->ratio.empty() ? 1.0 : ratio_at(*best, d.u_sigma * 100.0);
                level = mean + extra + (u - 2.0) * std::sqrt(3.0) * sigma * r;
            } else {
                level = mean + (u - 2.0) * std::sqrt(3.0) * sigma;
            }
            if (tail) {
                const double r = uniform();
                if (r < model.deep_fraction)
                    level = mean - (model.deep_depth_lo + uniform() * (model.deep_depth_hi - model.deep_depth_lo));
                else if (r < model.deep_fraction + model.tail_fraction)
                    level = mean - (model.tail_depth_lo + uniform() * (model.tail_depth_hi - model.tail_depth_lo));
            }
            if (stripe) {
                const double sv = stripe_value(stripe, start_x + static_cast<int>(i % static_cast<std::size_t>(width)), level);
                if (sv >= 0) level = sv;
            }
            const double v = std::clamp(level, 0.0, 65535.0);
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
        const Model::Stripe* stripe = hw_stripe();
        for (int row = 0; row < height; ++row) {
            const int sy = start_y + (fv ? (height - 1 - row) : row);
            for (int col = 0; col < width; ++col) {
                const int sx = start_x + (fh ? (width - 1 - col) : col);
                unsigned v = (base + static_cast<unsigned>(sx) + 7u * static_cast<unsigned>(sy)) & mask;
                if (stripe) {
                    const double sv = stripe_value(stripe, sx, static_cast<double>(v));
                    if (sv >= 0) v = static_cast<unsigned>(std::min(sv, static_cast<double>(mask)));
                }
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
std::vector<std::unique_ptr<MockCamera>> g_cameras;
bool g_loaded = false;
std::string g_env_key;  // environment the cameras were created from
std::string g_load_error;

std::string env_key() {
    std::string k;
    for (const char* name : {"ZWO_MOCK_FIXTURE", "ZWO_MOCK_MODEL", "ZWO_MOCK_NUM_CAMERAS", "ZWO_MOCK_TIME_SCALE", "ZWO_MOCK_CAP"}) {
        const char* v = std::getenv(name);
        k += name;
        k += '=';
        k += v ? v : "";
        k += ';';
    }
    return k;
}
char g_version[64] = "1.42 (mock)";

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
    int n = static_cast<int>(env_double("ZWO_MOCK_NUM_CAMERAS", 1));
    n = std::clamp(n, 0, 8);
    try {
        const Model m = load_model();
        std::strncpy(g_version, m.sdk_version.c_str(), sizeof(g_version) - 1);
        for (int k = 0; k < n; ++k) {
            auto cam = std::make_unique<MockCamera>();
            cam->model = m;
            cam->model.info.CameraID = k;
            cam->time_scale = std::max(1e-4, env_double("ZWO_MOCK_TIME_SCALE", 1.0));
            cam->cap_on = env_double("ZWO_MOCK_CAP", 0.0) != 0.0;
            if (ControlState* t = cam->control(ASI_TEMPERATURE)) cam->ambient_c = t->value / 10.0;
            if (!std::isnan(m.cooler_ambient_c)) cam->ambient_c = m.cooler_ambient_c;
            cam->ambient_c = env_double("ZWO_MOCK_AMBIENT_C", cam->ambient_c);
            cam->temperature_c = cam->ambient_c;
            cam->reset_format();
            g_cameras.push_back(std::move(cam));
        }
    } catch (const std::exception& e) {
        g_load_error = e.what();
        g_cameras.clear();
        std::fprintf(stderr, "mock ASI SDK: %s -> no cameras\n", e.what());
    }
}

MockCamera* find(int id) {
    std::lock_guard<std::mutex> lock(g_mutex);
    ensure_loaded();
    if (id < 0 || id >= static_cast<int>(g_cameras.size())) return nullptr;
    return g_cameras[static_cast<std::size_t>(id)].get();
}

// Common prologue: camera exists and is open.
#define MOCK_CAMERA_OR_RETURN(id, cam)                       \
    MockCamera* cam = find(id);                              \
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
    MockCamera* cam = find(iCameraIndex);
    if (!cam) return ASI_ERROR_INVALID_INDEX;
    *pASICameraInfo = cam->model.info;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetCameraPropertyByID(int iCameraID, ASI_CAMERA_INFO* pASICameraInfo) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!pASICameraInfo) return ASI_ERROR_GENERAL_ERROR;
    *pASICameraInfo = cam->model.info;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIOpenCamera(int iCameraID) {
    MockCamera* cam = find(iCameraID);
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
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state != State::Idle) {
        cam->violate("ASIInitCamera while capturing");
        return ASI_ERROR_INVALID_SEQUENCE;
    }
    // The real SDK keeps the last ROI format and control values across
    // close/open (measured 2026-12-18: a reopened ASI6200 came back in RAW8
    // with HighSpeedMode on), so ASIInitCamera does not reset them here.
    cam->initialized = true;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASICloseCamera(int iCameraID) {
    MockCamera* cam = find(iCameraID);
    if (!cam) return ASI_ERROR_INVALID_ID;
    std::lock_guard<std::mutex> lock(cam->mutex);
    if (cam->reads_in_flight.load() > 0) cam->violate("ASICloseCamera while ASIGetVideoData is pending");
    cam->video_stopped = true;
    cam->state = State::Idle;
    cam->open = false;
    // ASICloseCamera switches the TEC off (measured 2026-12-18); the sensor
    // then warms back to ambient.
    if (ControlState* c = cam->control(ASI_COOLER_ON)) {
        cam->update_temperature();
        c->value = 0;
    }
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetNumOfControls(int iCameraID, int* piNumberOfControls) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!piNumberOfControls) return ASI_ERROR_GENERAL_ERROR;
    *piNumberOfControls = static_cast<int>(cam->model.controls.size());
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetControlCaps(int iCameraID, int iControlIndex, ASI_CONTROL_CAPS* pControlCaps) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!pControlCaps) return ASI_ERROR_GENERAL_ERROR;
    if (iControlIndex < 0 || iControlIndex >= static_cast<int>(cam->model.controls.size()))
        return ASI_ERROR_INVALID_CONTROL_TYPE;
    *pControlCaps = cam->model.controls[static_cast<std::size_t>(iControlIndex)].caps;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetControlValue(int iCameraID, ASI_CONTROL_TYPE ControlType, long* plValue, ASI_BOOL* pbAuto) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (ControlType == ASI_TEMPERATURE || ControlType == ASI_COOLER_POWER_PERC) cam->update_temperature();
    ControlState* c = cam->control(ControlType);
    if (!c) return ASI_ERROR_INVALID_CONTROL_TYPE;
    if (plValue) *plValue = c->value;
    if (pbAuto) *pbAuto = c->is_auto ? ASI_TRUE : ASI_FALSE;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetControlValue(int iCameraID, ASI_CONTROL_TYPE ControlType, long lValue, ASI_BOOL bAuto) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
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
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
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
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (piWidth) *piWidth = cam->width;
    if (piHeight) *piHeight = cam->height;
    if (piBin) *piBin = cam->bin;
    if (pImg_type) *pImg_type = cam->img_type;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetStartPos(int iCameraID, int iStartX, int iStartY) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing) {
        cam->violate("ASISetStartPos during an exposure");
        return ASI_ERROR_EXPOSURE_IN_PROGRESS;
    }
    const auto ms = cam->max_size(cam->bin);
    if (iStartX < 0 || iStartY < 0 || iStartX + cam->width > ms.first || iStartY + cam->height > ms.second)
        return ASI_ERROR_OUTOF_BOUNDARY;
    cam->start_x = iStartX;
    cam->start_y = iStartY;
    // The SDK may silently move the start (measured at hardware bin 3:
    // 1592 -> 1589); callers must read it back.
    if (cam->control_value(ASI_HARDWARE_BIN, 0) != 0) {
        auto adj = cam->model.hw_start_x_adjust.find(cam->bin);
        if (adj != cam->model.hw_start_x_adjust.end() && iStartX > 0)
            cam->start_x = std::max(0, iStartX + adj->second);
    }
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetStartPos(int iCameraID, int* piStartX, int* piStartY) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (piStartX) *piStartX = cam->start_x;
    if (piStartY) *piStartY = cam->start_y;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetDroppedFrames(int iCameraID, int* piDropFrames) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (piDropFrames) *piDropFrames = cam->dropped;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIEnableDarkSubtract(int iCameraID, char* pcBMPPath) {
    (void)pcBMPPath;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_INVALID_PATH;
}

ASI_ERROR_CODE ASIDisableDarkSubtract(int iCameraID) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIStartVideoCapture(int iCameraID) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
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
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->reads_in_flight.load() > 0)
        cam->violate("ASIStopVideoCapture while ASIGetVideoData is pending (risk of USB hang)");
    cam->video_stopped = true;
    if (cam->state == State::Video) cam->state = State::Idle;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetVideoData(int iCameraID, unsigned char* pBuffer, long lBuffSize, int iWaitms) {
    MockCamera* cam = find(iCameraID);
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
        if (cam->hsm_broken()) {
            // RAW16 + HighSpeedMode at this bin: the camera never delivers
        } else if (cam->camera_mode == ASI_MODE_NORMAL) {
            // first frame after exposure + start-up latency, then one per period
            const double elapsed = std::chrono::duration<double, std::milli>(now - cam->video_start).count() -
                                   cam->first_frame_latency_ms() - cam->exposure_ms();
            const long long available = elapsed < 0 ? -1 : static_cast<long long>(elapsed / period);
            // The SDK queues a few frames; only older ones are dropped.
            constexpr long long kQueuedFrames = 4;
            if (available > cam->last_video_frame)
                frame = std::max(cam->last_video_frame + 1, available - kQueuedFrames + 1);
        } else if (cam->pending_soft_triggers > 0) {
            // trigger modes: one frame per ASISendSoftTrigger (hardware edges are never simulated)
            --cam->pending_soft_triggers;
            frame = cam->last_video_frame + 1;
        }
        if (frame >= 0) {
            if (frame > cam->last_video_frame + 1)
                cam->dropped += static_cast<int>(frame - cam->last_video_frame - 1);
            cam->last_video_frame = frame;
            if (!cam->cap_on || !cam->render_dark(pBuffer)) cam->render(pBuffer, static_cast<unsigned long long>(frame));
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
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_GPS_NOT_SUPPORTED;
}

ASI_ERROR_CODE ASIPulseGuideOn(int iCameraID, ASI_GUIDE_DIRECTION direction) {
    (void)direction;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return cam->model.info.ST4Port ? ASI_SUCCESS : ASI_ERROR_GENERAL_ERROR;
}

ASI_ERROR_CODE ASIPulseGuideOff(int iCameraID, ASI_GUIDE_DIRECTION direction) {
    return ASIPulseGuideOn(iCameraID, direction);
}

ASI_ERROR_CODE ASIStartExposure(int iCameraID, ASI_BOOL bIsDark) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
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
    cam->exp_total_ms = cam->exposure_ms() + cam->first_frame_latency_ms();
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIStopExposure(int iCameraID) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing) {
        cam->state = State::Idle;
        cam->exp_status = ASI_EXP_FAILED;
    }
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetExpStatus(int iCameraID, ASI_EXPOSURE_STATUS* pExpStatus) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state == State::Exposing && cam->exp_status == ASI_EXP_WORKING) {
        const double elapsed = std::chrono::duration<double, std::milli>(Clock::now() - cam->exp_start).count();
        if (elapsed >= cam->exp_total_ms) {
            cam->exp_status = cam->hsm_broken() ? ASI_EXP_FAILED : ASI_EXP_SUCCESS;
            if (cam->exp_status == ASI_EXP_FAILED) cam->state = State::Idle;
        }
    }
    if (pExpStatus) *pExpStatus = cam->exp_status;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetDataAfterExp(int iCameraID, unsigned char* pBuffer, long lBuffSize) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (cam->state != State::Exposing || cam->exp_status != ASI_EXP_SUCCESS) {
        cam->violate("ASIGetDataAfterExp without a finished exposure");
        return ASI_ERROR_GENERAL_ERROR;
    }
    if (!pBuffer || lBuffSize < cam->frame_bytes()) return ASI_ERROR_BUFFER_TOO_SMALL;
    if (!(cam->exposure_is_dark || cam->cap_on) || !cam->render_dark(pBuffer)) cam->render(pBuffer, cam->snap_counter);
    cam->snap_counter++;
    cam->state = State::Idle;
    cam->exp_status = ASI_EXP_IDLE;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetDataAfterExpGPS(int iCameraID, unsigned char* pBuffer, long lBuffSize, ASI_GPS_DATA* gpsData) {
    (void)pBuffer; (void)lBuffSize; (void)gpsData;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_GPS_NOT_SUPPORTED;
}

ASI_ERROR_CODE ASIGetID(int iCameraID, ASI_ID* pID) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (pID) std::memset(pID->id, 0, sizeof(pID->id));
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetID(int iCameraID, ASI_ID ID) {
    (void)ID;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetGainOffset(int iCameraID, int* pOffset_HighestDR, int* pOffset_UnityGain, int* pGain_LowestRN,
                                int* pOffset_LowestRN) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (pOffset_HighestDR) *pOffset_HighestDR = cam->model.offset_highest_dr;
    if (pOffset_UnityGain) *pOffset_UnityGain = cam->model.offset_unity_gain;
    if (pGain_LowestRN) *pGain_LowestRN = cam->model.gain_lowest_rn;
    if (pOffset_LowestRN) *pOffset_LowestRN = cam->model.offset_lowest_rn;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetLMHGainOffset(int iCameraID, int* pLGain, int* pMGain, int* pHGain, int* pHOffset) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (pLGain) *pLGain = 0;
    if (pMGain) *pMGain = cam->model.gain_lowest_rn;
    if (pHGain) *pHGain = static_cast<int>(cam->control(ASI_GAIN) ? cam->control(ASI_GAIN)->caps.MaxValue : 0);
    if (pHOffset) *pHOffset = cam->model.offset_lowest_rn;
    return ASI_SUCCESS;
}

char* ASIGetSDKVersion() { return g_version; }

ASI_ERROR_CODE ASIGetCameraSupportMode(int iCameraID, ASI_SUPPORTED_MODE* pSupportedMode) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (!pSupportedMode) return ASI_ERROR_GENERAL_ERROR;
    std::size_t k = 0;
    for (; k < cam->model.modes.size() && k < 15; ++k) pSupportedMode->SupportedCameraMode[k] = cam->model.modes[k];
    pSupportedMode->SupportedCameraMode[k] = ASI_MODE_END;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetCameraMode(int iCameraID, ASI_CAMERA_MODE* mode) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (mode) *mode = cam->camera_mode;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetCameraMode(int iCameraID, ASI_CAMERA_MODE mode) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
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
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (bStart == ASI_TRUE && cam->state == State::Video) cam->pending_soft_triggers++;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGetSerialNumber(int iCameraID, ASI_SN* pSN) {
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!pSN) return ASI_ERROR_GENERAL_ERROR;
    std::memset(pSN->id, 0, sizeof(pSN->id));
    const std::string& s = cam->model.serial;
    if (s.empty()) return ASI_ERROR_GENERAL_ERROR;  // the SDK: "camera does not have Serial Number"
    for (std::size_t k = 0; k < 8 && 2 * k + 1 < s.size(); ++k)
        pSN->id[k] = static_cast<unsigned char>(std::strtoul(s.substr(2 * k, 2).c_str(), nullptr, 16));
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASISetTriggerOutputIOConf(int iCameraID, ASI_TRIG_OUTPUT_PIN pin, ASI_BOOL bPinHigh, long lDelay,
                                         long lDuration) {
    (void)pin; (void)bPinHigh; (void)lDelay; (void)lDuration;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return cam->model.info.IsTriggerCam ? ASI_SUCCESS : ASI_ERROR_INVALID_MODE;
}

ASI_ERROR_CODE ASIGetTriggerOutputIOConf(int iCameraID, ASI_TRIG_OUTPUT_PIN pin, ASI_BOOL* bPinHigh, long* lDelay,
                                         long* lDuration) {
    (void)pin;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    if (!cam->model.info.IsTriggerCam) return ASI_ERROR_INVALID_MODE;
    if (bPinHigh) *bPinHigh = ASI_TRUE;
    if (lDelay) *lDelay = 0;
    if (lDuration) *lDuration = 0;
    return ASI_SUCCESS;
}

ASI_ERROR_CODE ASIGPSGetData(int iCameraID, ASI_GPS_DATA* startLineGPSData, ASI_GPS_DATA* endLineGPSData) {
    (void)startLineGPSData; (void)endLineGPSData;
    MOCK_CAMERA_OR_RETURN(iCameraID, cam);
    return ASI_ERROR_GPS_NOT_SUPPORTED;
}

// ===========================================================================
// mock-only test hooks (zwo_mock.h)
// ===========================================================================

int ZWOMock_IsMock(void) { return 1; }

int ZWOMock_Reset(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (any_open()) return -1;
    g_loaded = false;
    g_cameras.clear();
    return 0;
}

int ZWOMock_ViolationCount(int id) {
    MockCamera* cam = find(id);
    if (!cam) return -1;
    std::lock_guard<std::mutex> lock(cam->mutex);
    return cam->violations;
}

const char* ZWOMock_LastViolation(int id) {
    static thread_local std::string copy;
    MockCamera* cam = find(id);
    if (!cam) return "";
    std::lock_guard<std::mutex> lock(cam->mutex);
    copy = cam->last_violation;
    return copy.c_str();
}

int ZWOMock_LastVideoWaitMs(int id) {
    MockCamera* cam = find(id);
    if (!cam) return -1;
    std::lock_guard<std::mutex> lock(cam->mutex);
    return cam->last_wait_ms;
}

double ZWOMock_ReadoutMs(int id) {
    MockCamera* cam = find(id);
    if (!cam) return -1;
    std::lock_guard<std::mutex> lock(cam->mutex);
    return cam->readout_ms() / cam->time_scale;
}

// --8<-- [start:lesson02]
int ZWOMock_SetSerial(int id, const char* hex) {
    MockCamera* cam = find(id);
    if (!cam) return -1;
    std::lock_guard<std::mutex> lock(cam->mutex);
    cam->model.serial = mock_serial(hex);
    return 0;
}
// --8<-- [end:lesson02]

unsigned ZWOMock_PatternValue(int sx, int sy, unsigned long long frame, int offset, int bit_depth) {
    const int depth = std::clamp(bit_depth, 8, 16);
    const unsigned mask = (1u << depth) - 1u;
    return (static_cast<unsigned>(offset * 16 + 13 * frame) + static_cast<unsigned>(sx) + 7u * static_cast<unsigned>(sy)) &
           mask;
}

}  // extern "C"
