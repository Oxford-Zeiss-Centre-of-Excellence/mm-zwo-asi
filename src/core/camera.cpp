// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2023, ZWO Development Team
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// Ported from MyASICam2.cpp / SequenceThread.cpp of the official Micro-Manager
// ZWO adapter. Changes from the original:
//  * GetTickCount()/Sleep() replaced by std::chrono / std::this_thread;
//    no <Windows.h>, no _WINDOWS-only code paths (builds on Linux and macOS).
//  * Micro-Manager specifics moved to src/mm; this file only talks to the SDK.
//  * Snap/video state machine, binning-before-ROI alignment, the
//    readout-aware video wait, HighSpeedMode/HardwareBin quirks and BitDepth
//    handling are explicit rules
//    (docs/dev/camera-rules.md), tested against the mock SDK.

#include "zwo/camera.hpp"

#include <algorithm>
#include <chrono>
#include <climits>
#include <cstdio>
#include <cmath>
#include <fstream>
#include <sstream>

namespace zwo {

namespace {

using Clock = std::chrono::steady_clock;

int round_down(long v, int m) { return static_cast<int>(v - (v % m)); }
int round_up(long v, int m) { return static_cast<int>(((v + m - 1) / m) * m); }

std::string roi_str(const Roi& r) {
    std::ostringstream s;
    s << "x=" << r.x << " y=" << r.y << " w=" << r.width << " h=" << r.height << " bin=" << r.bin;
    return s.str();
}

}  // namespace

// ---------------------------------------------------------------------------
// errors
// ---------------------------------------------------------------------------

const char* error_name(int code) noexcept {
    switch (code) {
        case ASI_SUCCESS: return "ASI_SUCCESS";
        case ASI_ERROR_INVALID_INDEX: return "ASI_ERROR_INVALID_INDEX";
        case ASI_ERROR_INVALID_ID: return "ASI_ERROR_INVALID_ID";
        case ASI_ERROR_INVALID_CONTROL_TYPE: return "ASI_ERROR_INVALID_CONTROL_TYPE";
        case ASI_ERROR_CAMERA_CLOSED: return "ASI_ERROR_CAMERA_CLOSED";
        case ASI_ERROR_CAMERA_REMOVED: return "ASI_ERROR_CAMERA_REMOVED";
        case ASI_ERROR_INVALID_PATH: return "ASI_ERROR_INVALID_PATH";
        case ASI_ERROR_INVALID_FILEFORMAT: return "ASI_ERROR_INVALID_FILEFORMAT";
        case ASI_ERROR_INVALID_SIZE: return "ASI_ERROR_INVALID_SIZE";
        case ASI_ERROR_INVALID_IMGTYPE: return "ASI_ERROR_INVALID_IMGTYPE";
        case ASI_ERROR_OUTOF_BOUNDARY: return "ASI_ERROR_OUTOF_BOUNDARY";
        case ASI_ERROR_TIMEOUT: return "ASI_ERROR_TIMEOUT";
        case ASI_ERROR_INVALID_SEQUENCE: return "ASI_ERROR_INVALID_SEQUENCE";
        case ASI_ERROR_BUFFER_TOO_SMALL: return "ASI_ERROR_BUFFER_TOO_SMALL";
        case ASI_ERROR_VIDEO_MODE_ACTIVE: return "ASI_ERROR_VIDEO_MODE_ACTIVE";
        case ASI_ERROR_EXPOSURE_IN_PROGRESS: return "ASI_ERROR_EXPOSURE_IN_PROGRESS";
        case ASI_ERROR_GENERAL_ERROR: return "ASI_ERROR_GENERAL_ERROR";
        case ASI_ERROR_INVALID_MODE: return "ASI_ERROR_INVALID_MODE";
        default: return "ASI_ERROR_(unknown)";
    }
}

SdkError::SdkError(int code, const std::string& call)
    : std::runtime_error(call + " failed: " + error_name(code)), code_(code) {}

void Camera::check(int code, const char* call) const {
    if (code != ASI_SUCCESS) throw SdkError(code, call);
}

// ---------------------------------------------------------------------------
// pure helpers (unit-tested without a camera)
// ---------------------------------------------------------------------------

Roi align_roi(const Roi& req, long max_width, long max_height, bool strict) {
    if (req.bin < 1) throw UsageError("binning must be >= 1");
    // Rule 1: the legal frame depends on the binning, so compute it first.
    const long bw = max_width / req.bin;
    const long bh = max_height / req.bin;
    const int full_w = round_down(bw, kWidthMultiple);
    const int full_h = round_down(bh, kHeightMultiple);
    if (full_w < kWidthMultiple || full_h < kHeightMultiple)
        throw UsageError("sensor too small for binning " + std::to_string(req.bin));

    Roi out;
    out.bin = req.bin;
    if (req.width <= 0 || req.height <= 0) {
        // "full frame" request
        out.width = full_w;
        out.height = full_h;
        return out;
    }

    // Clip the request to the binned sensor, then round inward.
    long x0 = std::max(0, req.x);
    long y0 = std::max(0, req.y);
    long x1 = std::min<long>(static_cast<long>(req.x) + req.width, bw);
    long y1 = std::min<long>(static_cast<long>(req.y) + req.height, bh);
    x0 = round_up(x0, kStartMultiple);
    y0 = round_up(y0, kStartMultiple);
    long w = x1 > x0 ? round_down(x1 - x0, kWidthMultiple) : 0;
    long h = y1 > y0 ? round_down(y1 - y0, kHeightMultiple) : 0;

    if (w < kWidthMultiple || h < kHeightMultiple) {
        if (strict)
            throw UsageError("ROI " + roi_str(req) + " leaves no legal area (width must be a multiple of " +
                             std::to_string(kWidthMultiple) + ", height of " +
                             std::to_string(kHeightMultiple) + ")");
        // Grow to the smallest legal ROI, kept inside the sensor.
        w = std::max<long>(w, kWidthMultiple);
        h = std::max<long>(h, kHeightMultiple);
        x0 = std::min<long>(x0, round_down(bw - w, kStartMultiple));
        y0 = std::min<long>(y0, round_down(bh - h, kStartMultiple));
    }

    out.x = static_cast<int>(x0);
    out.y = static_cast<int>(y0);
    out.width = static_cast<int>(w);
    out.height = static_cast<int>(h);

    if (strict && out != req)
        throw UsageError("ROI " + roi_str(req) + " is not legal; nearest legal ROI is " + roi_str(out));
    return out;
}

Roi unflip_roi(const Roi& roi, int flip, long max_width, long max_height) {
    const long bw = max_width / std::max(1, roi.bin);
    const long bh = max_height / std::max(1, roi.bin);
    Roi out = roi;
    if (flip == ASI_FLIP_HORIZ || flip == ASI_FLIP_BOTH)
        out.x = static_cast<int>(std::max<long>(0, bw - roi.x - roi.width));
    if (flip == ASI_FLIP_VERT || flip == ASI_FLIP_BOTH)
        out.y = static_cast<int>(std::max<long>(0, bh - roi.y - roi.height));
    return out;
}

int video_timeout_ms(long exposure_us, int readout_ms) noexcept {
    // Rule 3: 2 * exposure + max(500, 2 * readout). ZWO's 2 * exposure + 500
    // timed out on the first frame of every ASI6200 burst (2026-12-18).
    const long long exp_ms = (static_cast<long long>(std::max(0L, exposure_us)) + 999) / 1000;
    const long long t = 2 * exp_ms + std::max<long long>(500, 2LL * std::max(0, readout_ms));
    return static_cast<int>(std::min<long long>(t, INT_MAX));
}

const char* to_string(PixelFormat f) noexcept {
    switch (f) {
        case PixelFormat::RAW8: return "RAW8";
        case PixelFormat::RAW16: return "RAW16";
        case PixelFormat::RAW16_LSB: return "RAW16_LSB";
        case PixelFormat::Y8: return "Y8";
        case PixelFormat::RGB24: return "RGB24";
    }
    return "?";
}

ASI_IMG_TYPE sdk_image_type(PixelFormat f) noexcept {
    switch (f) {
        case PixelFormat::RAW8: return ASI_IMG_RAW8;
        case PixelFormat::RAW16:
        case PixelFormat::RAW16_LSB: return ASI_IMG_RAW16;
        case PixelFormat::Y8: return ASI_IMG_Y8;
        case PixelFormat::RGB24: return ASI_IMG_RGB24;
    }
    return ASI_IMG_RAW8;
}

int bytes_per_pixel(PixelFormat f) noexcept {
    switch (f) {
        case PixelFormat::RAW16:
        case PixelFormat::RAW16_LSB: return 2;
        case PixelFormat::RGB24: return 3;
        default: return 1;
    }
}

void shift_raw16_to_lsb(std::uint16_t* data, std::size_t count, int bit_depth) noexcept {
    // Rule 4: only sensors with fewer than 16 bits deliver MSB-aligned data
    // that needs shifting. A native 16-bit ADC (ASI6200) is left untouched.
    if (bit_depth <= 0 || bit_depth >= 16) return;
    const int shift = 16 - bit_depth;
    for (std::size_t i = 0; i < count; ++i) data[i] = static_cast<std::uint16_t>(data[i] >> shift);
}

// ---------------------------------------------------------------------------
// enumeration / platform
// ---------------------------------------------------------------------------

int camera_count() { return ASIGetNumOfConnectedCameras(); }

ASI_CAMERA_INFO camera_info(int index) {
    ASI_CAMERA_INFO info{};
    const int rc = ASIGetCameraProperty(&info, index);
    if (rc != ASI_SUCCESS) throw SdkError(rc, "ASIGetCameraProperty");
    return info;
}

std::string sdk_version() {
    const char* v = ASIGetSDKVersion();
    return v ? std::string(v) : std::string();
}

std::optional<int> usbfs_memory_mb() {
#if defined(__linux__)
    std::ifstream f("/sys/module/usbcore/parameters/usbfs_memory_mb");
    int v = 0;
    if (f >> v) return v;
#endif
    return std::nullopt;
}

// ---------------------------------------------------------------------------
// Camera
// ---------------------------------------------------------------------------

bool is_16bit(PixelFormat f) noexcept { return f == PixelFormat::RAW16 || f == PixelFormat::RAW16_LSB; }

ModelQuirks quirks_for(const std::string& camera_name) {
    ModelQuirks q;
    // Measured 2026-12-18 (tests/fixtures/asi6200mm/speed_matrix.json).
    if (camera_name.find("ASI6200") != std::string::npos) {
        q.hw_bin_max_width = {{3, 3176}};
        q.default_gain = 0;     // highest dynamic range preset, validated on darks
        q.default_offset = 20;  // offset 10 (ZWO's HighestDR) clips; 20 leaves ~90 ADU
    }
    return q;
}

Camera::Camera(int index) {
    const int n = ASIGetNumOfConnectedCameras();
    if (index < 0 || index >= n)
        throw SdkError(ASI_ERROR_INVALID_INDEX, "camera index " + std::to_string(index));
    check(ASIGetCameraProperty(&info_, index), "ASIGetCameraProperty");
    check(ASIOpenCamera(info_.CameraID), "ASIOpenCamera");
    try {
        check(ASIInitCamera(info_.CameraID), "ASIInitCamera");
        int ncontrols = 0;
        check(ASIGetNumOfControls(info_.CameraID, &ncontrols), "ASIGetNumOfControls");
        caps_.resize(static_cast<std::size_t>(std::max(0, ncontrols)));
        for (int i = 0; i < ncontrols; ++i)
            check(ASIGetControlCaps(info_.CameraID, i, &caps_[static_cast<std::size_t>(i)]),
                  "ASIGetControlCaps");

        quirks_ = quirks_for(info_.Name);
        apply_safe_defaults();
        // The first ASI_TEMPERATURE reads after opening return 0 until the
        // camera has measured (ASI6200: 0.0, then 36.5 C 0.5 s later). Wait
        // briefly so the first value anybody sees is real.
        if (info_.IsCoolerCam && has_control(ASI_TEMPERATURE)) {
            const auto until = Clock::now() + std::chrono::milliseconds(1500);
            while (get_control(ASI_TEMPERATURE) == 0 && Clock::now() < until)
                std::this_thread::sleep_for(std::chrono::milliseconds(50));
        }
    } catch (...) {
        ASICloseCamera(info_.CameraID);
        throw;
    }
}

void Camera::apply_safe_defaults() {
    std::unique_lock<std::mutex> lock(mutex_);
    if (mode_.load() == Mode::Snap) throw UsageError("exposure in progress");
    stop_video_locked(lock);
    auto set = [&](ASI_CONTROL_TYPE type, long value) {
        const ASI_CONTROL_CAPS* c = caps(type);
        if (c && c->IsWritable) check(ASISetControlValue(info_.CameraID, type, value, ASI_FALSE), c->Name);
    };
    auto set_default = [&](ASI_CONTROL_TYPE type) {
        if (const ASI_CONTROL_CAPS* c = caps(type)) set(type, c->DefaultValue);
    };
    // Rule 10: the SDK remembers the previous session (RAW8 + HighSpeedMode
    // survived close/open on the ASI6200), so set everything explicitly.
    // Readout-format controls first, then the image format, then the rest.
    set(ASI_HIGH_SPEED_MODE, 0);
    set(ASI_HARDWARE_BIN, 0);
    if (is_trigger_camera()) check(ASISetCameraMode(info_.CameraID, ASI_MODE_NORMAL), "ASISetCameraMode");
    const auto formats = supported_formats();
    format_ = std::find(formats.begin(), formats.end(), PixelFormat::RAW16) != formats.end() ? PixelFormat::RAW16
                                                                                             : PixelFormat::RAW8;
    apply_format_locked(align_roi(Roi{0, 0, 0, 0, 1}, info_.MaxWidth, info_.MaxHeight));
    set(ASI_FLIP, ASI_FLIP_NONE);
    // USB bandwidth: the SDK default (50) halves the ASI6200's frame rate
    // (measured: 1.6 vs 3.2 fps full frame); use the maximum on a USB3 host.
    if (const ASI_CONTROL_CAPS* bw = caps(ASI_BANDWIDTHOVERLOAD))
        set(ASI_BANDWIDTHOVERLOAD, info_.IsUSB3Host ? bw->MaxValue : bw->DefaultValue);
    if (quirks_.default_gain >= 0 && caps(ASI_GAIN)) set(ASI_GAIN, quirks_.default_gain);
    else set_default(ASI_GAIN);
    if (quirks_.default_offset >= 0 && caps(ASI_OFFSET)) set(ASI_OFFSET, quirks_.default_offset);
    else set_default(ASI_OFFSET);
    set_default(ASI_EXPOSURE);
    long exp = 0;
    ASI_BOOL a = ASI_FALSE;
    check(ASIGetControlValue(info_.CameraID, ASI_EXPOSURE, &exp, &a), "ASIGetControlValue");
    exposure_us_ = exp;
    readout_ms_ = kFirstFrameReadoutMs;
    video_timeout_ms_ = video_timeout_ms(exp, kFirstFrameReadoutMs);
}

long Camera::control_locked(ASI_CONTROL_TYPE type) const {
    if (!caps(type)) return 0;
    long v = 0;
    ASI_BOOL a = ASI_FALSE;
    check(ASIGetControlValue(info_.CameraID, type, &v, &a), "ASIGetControlValue");
    return v;
}

long Camera::max_width_locked(int bin, bool hardware_bin) const {
    // Rule 9: a hardware bin with an edge artifact gets a narrower frame.
    if (hardware_bin) {
        auto it = quirks_.hw_bin_max_width.find(bin);
        if (it != quirks_.hw_bin_max_width.end())
            return std::min<long>(info_.MaxWidth, static_cast<long>(it->second) * bin);
    }
    return info_.MaxWidth;
}

int Camera::max_binned_width(int bin) const {
    std::lock_guard<std::mutex> lock(mutex_);
    return static_cast<int>(max_width_locked(bin, control_locked(ASI_HARDWARE_BIN) != 0) / std::max(1, bin));
}

bool Camera::warm_up_and_cooler_off(const WarmUpOptions& options,
                                    const std::function<void(double, double, int)>& progress) {
    if (!has_control(ASI_COOLER_ON) || get_control(ASI_COOLER_ON) == 0) return true;
    const auto start = Clock::now();
    const ASI_CONTROL_CAPS* tc = caps(ASI_TARGET_TEMP);
    double target = tc ? static_cast<double>(get_control(ASI_TARGET_TEMP)) : 0.0;
    bool done = false;
    for (;;) {
        const double temp = temperature_c();
        const int power = has_control(ASI_COOLER_POWER_PERC) ? static_cast<int>(get_control(ASI_COOLER_POWER_PERC)) : 0;
        if (progress) progress(target, temp, power);
        if (power <= options.idle_power_percent) {
            done = true;
            break;
        }
        const auto elapsed = Clock::now() - start;
        if (elapsed >= options.max_total || !tc) break;
        // Step from wherever the sensor is now, never downwards.
        target = std::max(target, std::floor(temp)) + options.step_c;
        target = std::min(target, static_cast<double>(tc->MaxValue));
        set_control(ASI_TARGET_TEMP, static_cast<long>(std::lround(target)));
        const auto wait = std::min<Clock::duration>(options.step_interval, options.max_total - elapsed);
        const auto until = Clock::now() + wait;
        while (Clock::now() < until) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    set_control(ASI_COOLER_ON, 0);
    return done;
}

Camera::~Camera() {
    try {
        stop_video();
        if (mode_.load() == Mode::Snap) ASIStopExposure(info_.CameraID);
    } catch (...) {
        // never throw from a destructor
    }
    // NOTE: ASICloseCamera switches the cooler off by itself (see header and
    // warm_up_and_cooler_off()).
    ASICloseCamera(info_.CameraID);
}

std::vector<int> Camera::supported_bins() const {
    std::vector<int> bins;
    for (int b : info_.SupportedBins) {
        if (b <= 0) break;
        bins.push_back(b);
    }
    if (bins.empty()) bins.push_back(1);
    return bins;
}

std::vector<PixelFormat> Camera::supported_formats() const {
    std::vector<PixelFormat> out;
    for (ASI_IMG_TYPE t : info_.SupportedVideoFormat) {
        if (t == ASI_IMG_END) break;
        switch (t) {
            case ASI_IMG_RAW8: out.push_back(PixelFormat::RAW8); break;
            case ASI_IMG_RAW16:
                out.push_back(PixelFormat::RAW16);
                if (info_.BitDepth > 0 && info_.BitDepth < 16) out.push_back(PixelFormat::RAW16_LSB);
                break;
            case ASI_IMG_Y8: out.push_back(PixelFormat::Y8); break;
            case ASI_IMG_RGB24: out.push_back(PixelFormat::RGB24); break;
            default: break;
        }
    }
    return out;
}

const ASI_CONTROL_CAPS* Camera::caps(ASI_CONTROL_TYPE type) const noexcept {
    for (const auto& c : caps_)
        if (c.ControlType == type) return &c;
    return nullptr;
}

GainOffsetPresets Camera::gain_offset_presets() const {
    GainOffsetPresets p;
    std::lock_guard<std::mutex> lock(mutex_);
    check(ASIGetGainOffset(info_.CameraID, &p.offset_highest_dr, &p.offset_unity_gain,
                           &p.gain_lowest_rn, &p.offset_lowest_rn),
          "ASIGetGainOffset");
    return p;
}

// --8<-- [start:lesson02]
std::optional<std::string> Camera::serial_number() const {
    ASI_SN sn{};
    int rc = ASI_SUCCESS;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        rc = ASIGetSerialNumber(info_.CameraID, &sn);
    }
    if (rc == ASI_ERROR_GENERAL_ERROR) return std::nullopt;  // the camera has no serial number
    check(rc, "ASIGetSerialNumber");
    char text[2 * sizeof(sn.id) + 1];
    for (std::size_t i = 0; i < sizeof(sn.id); ++i) std::snprintf(text + 2 * i, 3, "%02X", sn.id[i]);
    return std::string(text);
}
// --8<-- [end:lesson02]

long Camera::get_control(ASI_CONTROL_TYPE type, bool* is_auto) const {
    long value = 0;
    ASI_BOOL a = ASI_FALSE;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        check(ASIGetControlValue(info_.CameraID, type, &value, &a), "ASIGetControlValue");
    }
    if (is_auto) *is_auto = (a == ASI_TRUE);
    return value;
}

void Camera::set_control(ASI_CONTROL_TYPE type, long value, bool is_auto) {
    std::unique_lock<std::mutex> lock(mutex_);
    const bool changes_readout = (type == ASI_HARDWARE_BIN || type == ASI_HIGH_SPEED_MODE);
    if (type == ASI_HIGH_SPEED_MODE && value != 0 && is_16bit(format_))
        throw UsageError(std::string("High Speed Mode is RAW8-only: with RAW16 the ") + info_.Name +
                         " times out or shifts the dark level (Rule 8)");
    if (changes_readout) {
        if (mode_.load() == Mode::Snap) throw UsageError("exposure in progress");
        stop_video_locked(lock);  // Rule 2
    }
    check(ASISetControlValue(info_.CameraID, type, value, is_auto ? ASI_TRUE : ASI_FALSE),
          "ASISetControlValue");
    if (type == ASI_HARDWARE_BIN && value != 0) {
        // Rule 9: keep the ROI inside the usable width of this hardware bin.
        Roi r;
        ASI_IMG_TYPE t = ASI_IMG_RAW8;
        check(ASIGetROIFormat(info_.CameraID, &r.width, &r.height, &r.bin, &t), "ASIGetROIFormat");
        check(ASIGetStartPos(info_.CameraID, &r.x, &r.y), "ASIGetStartPos");
        const long limit = max_width_locked(r.bin, true) / r.bin;
        if (r.x + r.width > limit) apply_format_locked(align_roi(r, limit * r.bin, info_.MaxHeight));
    }
    if (type == ASI_EXPOSURE) {
        long applied = value;
        ASI_BOOL a = ASI_FALSE;
        if (ASIGetControlValue(info_.CameraID, ASI_EXPOSURE, &applied, &a) != ASI_SUCCESS) applied = value;
        exposure_us_ = applied;
        video_timeout_ms_ = video_timeout_ms(applied, readout_ms_.load());  // Rule 3
    }
}

long Camera::exposure_us() const { return get_control(ASI_EXPOSURE); }

void Camera::set_exposure_us(long us) { set_control(ASI_EXPOSURE, us, false); }

double Camera::temperature_c() const { return static_cast<double>(get_control(ASI_TEMPERATURE)) / 10.0; }

// ---- geometry --------------------------------------------------------------

void Camera::apply_format_locked(const Roi& roi) {
    // Order matters: ASISetROIFormat re-centres the start position, so the
    // start position is set afterwards.
    check(ASISetROIFormat(info_.CameraID, roi.width, roi.height, roi.bin, sdk_image_type(format_)),
          "ASISetROIFormat");
    check(ASISetStartPos(info_.CameraID, roi.x, roi.y), "ASISetStartPos");
    snap_buffer_.clear();
}

Roi Camera::set_roi(const Roi& requested, bool strict) {
    const auto bins = supported_bins();
    if (std::find(bins.begin(), bins.end(), requested.bin) == bins.end())
        throw UsageError("binning " + std::to_string(requested.bin) + " not supported by " + info_.Name);

    std::unique_lock<std::mutex> lock(mutex_);
    if (mode_.load() == Mode::Snap) throw UsageError("exposure in progress");
    stop_video_locked(lock);  // Rule 2: never change the format while streaming
    // Rule 1: binning first (it defines the legal range), then align, then apply.
    // Rule 9: a quirky hardware bin narrows the legal range.
    const long max_w = max_width_locked(requested.bin, control_locked(ASI_HARDWARE_BIN) != 0);
    Roi aligned = align_roi(requested, max_w, info_.MaxHeight, strict);
    // Some models accept slightly less than MaxWidth/bin at higher binnings
    // (the SDK has no query for the limit). Unless strict, step the size
    // down on ASI_ERROR_INVALID_SIZE; captured fixtures (roi_limits.json)
    // record the real limits for the mock SDK.
    for (int attempt = 0;; ++attempt) {
        try {
            apply_format_locked(aligned);
            break;
        } catch (const SdkError& e) {
            if (strict || e.code() != ASI_ERROR_INVALID_SIZE || attempt >= 8 ||
                aligned.width <= kWidthMultiple || aligned.height <= kHeightMultiple)
                throw;
            aligned.width -= kWidthMultiple;
            if (attempt % 2 == 1) aligned.height -= kHeightMultiple;
        }
    }
    lock.unlock();
    return roi();  // read back what the camera actually applied
}

Roi Camera::clear_roi(int bin) { return set_roi(Roi{0, 0, 0, 0, bin}); }

Roi Camera::roi() const {
    Roi r;
    ASI_IMG_TYPE t = ASI_IMG_RAW8;
    std::lock_guard<std::mutex> lock(mutex_);
    check(ASIGetROIFormat(info_.CameraID, &r.width, &r.height, &r.bin, &t), "ASIGetROIFormat");
    check(ASIGetStartPos(info_.CameraID, &r.x, &r.y), "ASIGetStartPos");
    return r;
}

void Camera::set_pixel_format(PixelFormat f) {
    const auto formats = supported_formats();
    if (std::find(formats.begin(), formats.end(), f) == formats.end())
        throw UsageError(std::string("pixel format ") + to_string(f) + " not supported by " + info_.Name);
    const Roi current = roi();
    std::unique_lock<std::mutex> lock(mutex_);
    if (mode_.load() == Mode::Snap) throw UsageError("exposure in progress");
    stop_video_locked(lock);
    // Rule 8: RAW16 + HighSpeedMode times out (ASI6200, bin 1/3) — switch it off first.
    if (is_16bit(f) && control_locked(ASI_HIGH_SPEED_MODE) != 0)
        check(ASISetControlValue(info_.CameraID, ASI_HIGH_SPEED_MODE, 0, ASI_FALSE), "ASISetControlValue");
    format_ = f;
    apply_format_locked(current);
}

int Camera::output_bit_depth() const noexcept {
    switch (format_) {
        case PixelFormat::RAW16: return 16;
        case PixelFormat::RAW16_LSB: return info_.BitDepth;
        default: return 8;
    }
}

std::size_t Camera::frame_bytes() const {
    const Roi r = roi();
    return static_cast<std::size_t>(r.width) * static_cast<std::size_t>(r.height) *
           static_cast<std::size_t>(bytes_per_pixel(format_));
}

void Camera::post_process(std::uint8_t* data, std::size_t bytes) const noexcept {
    if (format_ == PixelFormat::RAW16_LSB)
        shift_raw16_to_lsb(reinterpret_cast<std::uint16_t*>(data), bytes / 2, info_.BitDepth);
}

// ---- trigger (Rule 5) -------------------------------------------------------

std::vector<ASI_CAMERA_MODE> Camera::supported_modes() const {
    std::vector<ASI_CAMERA_MODE> out;
    if (!is_trigger_camera()) {
        out.push_back(ASI_MODE_NORMAL);
        return out;
    }
    ASI_SUPPORTED_MODE m{};
    {
        std::lock_guard<std::mutex> lock(mutex_);
        check(ASIGetCameraSupportMode(info_.CameraID, &m), "ASIGetCameraSupportMode");
    }
    for (ASI_CAMERA_MODE mode : m.SupportedCameraMode) {
        if (mode == ASI_MODE_END) break;
        out.push_back(mode);
    }
    if (out.empty()) out.push_back(ASI_MODE_NORMAL);
    return out;
}

ASI_CAMERA_MODE Camera::camera_mode() const {
    if (!is_trigger_camera()) return ASI_MODE_NORMAL;
    ASI_CAMERA_MODE m = ASI_MODE_NORMAL;
    std::lock_guard<std::mutex> lock(mutex_);
    check(ASIGetCameraMode(info_.CameraID, &m), "ASIGetCameraMode");
    return m;
}

void Camera::set_camera_mode(ASI_CAMERA_MODE mode) {
    if (!is_trigger_camera()) {
        if (mode == ASI_MODE_NORMAL) return;
        throw UsageError(std::string(info_.Name) + " is not a trigger camera");
    }
    const auto modes = supported_modes();
    if (std::find(modes.begin(), modes.end(), mode) == modes.end())
        throw UsageError("camera mode " + std::to_string(static_cast<int>(mode)) + " not supported");
    std::unique_lock<std::mutex> lock(mutex_);
    if (mode_.load() == Mode::Snap) throw UsageError("exposure in progress");
    stop_video_locked(lock);
    check(ASISetCameraMode(info_.CameraID, mode), "ASISetCameraMode");
}

// ---- acquisition (Rule 2) ----------------------------------------------------

const std::vector<std::uint8_t>& Camera::snap() {
    const std::size_t bytes = frame_bytes();
    const long exp_us = exposure_us();
    std::unique_lock<std::mutex> lock(mutex_);
    if (mode_.load() == Mode::Snap) throw UsageError("exposure already in progress");
    stop_video_locked(lock);  // live -> snap: stream fully stopped first

    snap_buffer_.resize(bytes);
    check(ASIStartExposure(info_.CameraID, ASI_FALSE), "ASIStartExposure");
    mode_ = Mode::Snap;

    // Same give-up policy as the official adapter: at least 10 s, and at
    // least 3x the exposure.
    const long long exp_ms = exp_us / 1000;
    const auto deadline = Clock::now() + std::chrono::milliseconds(std::max<long long>(10000, 3 * exp_ms));
    ASI_EXPOSURE_STATUS status = ASI_EXP_WORKING;
    bool timed_out = false;

    lock.unlock();  // let other threads read temperature etc. during long exposures
    for (;;) {
        if (ASIGetExpStatus(info_.CameraID, &status) != ASI_SUCCESS) status = ASI_EXP_FAILED;
        if (status != ASI_EXP_WORKING) break;
        const auto now = Clock::now();
        if (now > deadline) {
            timed_out = true;
            break;
        }
        const auto remaining = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - now);
        std::this_thread::sleep_for(std::clamp(remaining / 50, std::chrono::milliseconds(1),
                                               std::chrono::milliseconds(20)));
    }
    lock.lock();

    if (timed_out) {
        ASIStopExposure(info_.CameraID);
        mode_ = Mode::Idle;
        throw SdkError(ASI_ERROR_TIMEOUT, "ASIGetExpStatus (snap)");
    }
    if (status != ASI_EXP_SUCCESS) {
        mode_ = Mode::Idle;
        throw SdkError(ASI_ERROR_GENERAL_ERROR, "exposure (status " + std::to_string(status) + ")");
    }
    const int rc = ASIGetDataAfterExp(info_.CameraID, snap_buffer_.data(), static_cast<long>(snap_buffer_.size()));
    mode_ = Mode::Idle;
    check(rc, "ASIGetDataAfterExp");
    post_process(snap_buffer_.data(), snap_buffer_.size());
    return snap_buffer_;
}

void Camera::start_video(FrameCallback on_frame, long max_frames, StreamFinishedCallback on_finished) {
    if (!on_frame) throw UsageError("start_video needs a frame callback");
    std::unique_lock<std::mutex> lock(mutex_);
    if (mode_.load() == Mode::Video) throw UsageError("already streaming");
    if (mode_.load() == Mode::Snap) throw UsageError("exposure in progress");
    if (stream_thread_.joinable()) {
        // previous stream ended on its own; reap the thread
        std::thread old = std::move(stream_thread_);
        lock.unlock();
        old.join();
        lock.lock();
    }
    check(ASIStartVideoCapture(info_.CameraID), "ASIStartVideoCapture");
    mode_ = Mode::Video;
    // Rule 3: the first frame needs the start-up readout allowance.
    readout_ms_ = kFirstFrameReadoutMs;
    video_timeout_ms_ = video_timeout_ms(exposure_us_.load(), kFirstFrameReadoutMs);
    stop_requested_ = false;
    // The new thread blocks on mutex_ (in frame_bytes()/roi()) until this
    // function returns, so stream_thread_id_ is set before it can matter.
    stream_thread_ = std::thread([this, max_frames, cb = std::move(on_frame),
                                  fin = std::move(on_finished)]() mutable {
        stream_loop(std::move(cb), max_frames, std::move(fin));
    });
    stream_thread_id_ = stream_thread_.get_id();
}

void Camera::stream_loop(FrameCallback on_frame, long max_frames, StreamFinishedCallback on_finished) {
    std::vector<std::uint8_t> buffer(frame_bytes());
    const Roi r = roi();
    int result = ASI_SUCCESS;
    std::uint64_t delivered = 0;

    Clock::time_point last_frame{};
    const auto started = Clock::now();
    int dropped_base = 0;
    if (ASIGetDroppedFrames(info_.CameraID, &dropped_base) != ASI_SUCCESS) dropped_base = 0;
    while (!stop_requested_.load()) {
        if (max_frames > 0 && delivered >= static_cast<std::uint64_t>(max_frames)) break;
        // Rule 3: re-read every iteration so exposure changes take effect.
        const int wait_ms = video_timeout_ms_.load();
        const int rc = ASIGetVideoData(info_.CameraID, buffer.data(), static_cast<long>(buffer.size()), wait_ms);
        // A timeout is not an error: the first frame can be late, and in
        // trigger modes frames only come when triggered. Just wait again.
        if (rc == ASI_ERROR_TIMEOUT) continue;
        if (rc != ASI_SUCCESS) {
            result = rc;
            break;
        }
        const auto now = Clock::now();
        if (delivered > 0) {
            // Measured readout = frame period - exposure (smoothed).
            const long long period_ms =
                std::chrono::duration_cast<std::chrono::milliseconds>(now - last_frame).count();
            const long long est = std::max<long long>(0, period_ms - exposure_us_.load() / 1000);
            const int prev = readout_ms_.load();
            const int next = delivered == 1 ? static_cast<int>(std::min<long long>(est, INT_MAX / 4))
                                            : static_cast<int>((3LL * prev + std::min<long long>(est, INT_MAX / 4)) / 4);
            readout_ms_ = next;
            video_timeout_ms_ = video_timeout_ms(exposure_us_.load(), next);
        }
        last_frame = now;
        post_process(buffer.data(), buffer.size());
        FrameView v;
        v.data = buffer.data();
        v.size_bytes = buffer.size();
        v.width = r.width;
        v.height = r.height;
        v.bytes_per_pixel = bytes_per_pixel(format_);
        v.bit_depth = output_bit_depth();
        v.format = format_;
        v.index = delivered;
        v.elapsed_ms = std::chrono::duration<double, std::milli>(now - started).count();
        int dropped = 0;
        v.sdk_dropped = ASIGetDroppedFrames(info_.CameraID, &dropped) == ASI_SUCCESS ? dropped - dropped_base : -1;
        bool keep_going = false;
        try {
            keep_going = on_frame(v);
        } catch (...) {
            result = ASI_ERROR_GENERAL_ERROR;
            keep_going = false;
        }
        ++delivered;
        if (!keep_going) break;
    }

    {
        // Only this thread ever calls ASIGetVideoData, and it is no longer
        // inside it, so stopping here can never race a pending read.
        std::lock_guard<std::mutex> lock(mutex_);
        ASIStopVideoCapture(info_.CameraID);
        mode_ = Mode::Idle;
    }
    if (on_finished) {
        try {
            on_finished(result);
        } catch (...) {
        }
    }
}

void Camera::stop_video_locked(std::unique_lock<std::mutex>& lock) {
    if (!stream_thread_.joinable()) return;
    if (std::this_thread::get_id() == stream_thread_id_)
        throw UsageError("stop_video() called from the frame callback; return false instead");
    stop_requested_ = true;
    std::thread t = std::move(stream_thread_);
    lock.unlock();
    t.join();  // the thread calls ASIStopVideoCapture before it exits
    lock.lock();
    stop_requested_ = false;
}

void Camera::stop_video() {
    std::unique_lock<std::mutex> lock(mutex_);
    stop_video_locked(lock);
}

int Camera::dropped_frames() const {
    int n = 0;
    std::lock_guard<std::mutex> lock(mutex_);
    check(ASIGetDroppedFrames(info_.CameraID, &n), "ASIGetDroppedFrames");
    return n;
}

}  // namespace zwo
