// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2023, ZWO Development Team
// Copyright (c) 2026, the mm-zwo-asi contributors
//
// zwo::Camera — a portable C++17 RAII wrapper over the ZWO ASICamera2 C SDK.
//
// Ported from the official Micro-Manager ZWO adapter (MyASICam2.cpp /
// SequenceThread.cpp in mmCoreAndDevices/DeviceAdapters/ZWO, BSD-3-Clause,
// Copyright (c) 2023, ZWO Development Team). The Micro-Manager specific parts
// were moved to src/mm; this layer only knows about the SDK, so it can be
// unit-tested against the fake SDK and reused outside Micro-Manager.
//
// The camera rules this class enforces are documented in docs/dev/camera-rules.md.
// Each rule is tagged in the code as "Rule N".

#pragma once

#include "ASICamera2.h"

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace zwo {

/// Human-readable name of an ASI_ERROR_CODE ("ASI_ERROR_INVALID_SIZE", ...).
const char* error_name(int code) noexcept;

/// Thrown when an SDK call fails. `code()` is the raw ASI_ERROR_CODE.
class SdkError : public std::runtime_error {
public:
    SdkError(int code, const std::string& call);
    int code() const noexcept { return code_; }

private:
    int code_;
};

/// Thrown for requests the camera cannot honour (illegal ROI in strict mode,
/// unsupported binning, trigger mode on a non-trigger camera, ...).
class UsageError : public std::invalid_argument {
public:
    using std::invalid_argument::invalid_argument;
};

/// Region of interest. All values are in *binned* pixels, as the SDK uses them
/// (ASISetROIFormat / ASISetStartPos).
struct Roi {
    int x = 0;
    int y = 0;
    int width = 0;
    int height = 0;
    int bin = 1;

    friend bool operator==(const Roi& a, const Roi& b) {
        return a.x == b.x && a.y == b.y && a.width == b.width && a.height == b.height &&
               a.bin == b.bin;
    }
    friend bool operator!=(const Roi& a, const Roi& b) { return !(a == b); }
};

/// SDK alignment constraints (ASICamera2.h: width % 8 == 0, height % 2 == 0).
inline constexpr int kWidthMultiple = 8;
inline constexpr int kHeightMultiple = 2;
/// Start positions are kept even (conservative; keeps the Bayer phase on
/// colour sensors). Confirm against captured fixtures, see camera-rules.md.
inline constexpr int kStartMultiple = 2;

/// Rule 1 — pure function, no SDK access: clamp and align a requested ROI for
/// a sensor of `max_width` x `max_height` unbinned pixels at binning `roi.bin`.
/// Rounds *inward* (the result always lies inside the request where possible).
/// Width/height of 0 mean "full frame". Throws UsageError if `strict` is set and
/// any adjustment was necessary, or if nothing legal remains.
Roi align_roi(const Roi& requested, long max_width, long max_height, bool strict = false);

/// Convert an ROI expressed in a flipped image (what the user sees) into
/// unflipped sensor coordinates (what ASISetStartPos expects), and back —
/// the mapping is its own inverse. `flip` is an ASI_FLIP_STATUS value.
Roi unflip_roi(const Roi& roi, int flip, long max_width, long max_height);

/// Rule 3 — the ASIGetVideoData wait time for a given exposure.
/// ZWO recommends 2 * exposure + 500 ms.
int video_timeout_ms(long exposure_us) noexcept;

/// Output pixel formats offered by the core. RAW16_LSB is RAW16 shifted right
/// so values are 0..2^BitDepth-1; it only exists for sensors with BitDepth < 16
/// (Rule 4).
enum class PixelFormat { RAW8, RAW16, RAW16_LSB, Y8, RGB24 };

const char* to_string(PixelFormat f) noexcept;
ASI_IMG_TYPE sdk_image_type(PixelFormat f) noexcept;
int bytes_per_pixel(PixelFormat f) noexcept;

/// Rule 4 — in-place right shift of RAW16 data delivered MSB-aligned by the
/// SDK. No-op when bit_depth >= 16 (e.g. ASI6200, native 16-bit ADC).
void shift_raw16_to_lsb(std::uint16_t* data, std::size_t count, int bit_depth) noexcept;

/// What the camera is doing. Snap and video are never active at the same time
/// (Rule 2).
enum class Mode { Idle, Snap, Video };

/// A frame handed to the video callback. `data` is only valid during the call.
struct FrameView {
    const std::uint8_t* data = nullptr;
    std::size_t size_bytes = 0;
    int width = 0;
    int height = 0;
    int bytes_per_pixel = 0;
    int bit_depth = 0;
    PixelFormat format = PixelFormat::RAW16;
    std::uint64_t index = 0;   ///< 0-based count of frames delivered this run
};

/// Return false from the callback to stop the stream.
using FrameCallback = std::function<bool(const FrameView&)>;
/// Called once from the stream thread when it exits. `sdk_code` is ASI_SUCCESS
/// for a normal stop, otherwise the error that ended the stream.
using StreamFinishedCallback = std::function<void(int sdk_code)>;

struct GainOffsetPresets {
    int offset_highest_dr = 0;
    int offset_unity_gain = 0;
    int gain_lowest_rn = 0;
    int offset_lowest_rn = 0;
};

/// Enumerate connected cameras without opening them.
int camera_count();
ASI_CAMERA_INFO camera_info(int index);
std::string sdk_version();

/// Linux only: value of /sys/module/usbcore/parameters/usbfs_memory_mb, or
/// std::nullopt elsewhere / if unreadable. ZWO needs >= 200 for large frames.
std::optional<int> usbfs_memory_mb();
inline constexpr int kRecommendedUsbfsMemoryMb = 200;

class Camera {
public:
    /// Open and initialise the camera at enumeration `index`. Sets the format
    /// to full frame, bin 1, RAW16 if the camera supports it (else RAW8).
    explicit Camera(int index);
    /// Stops any stream (joins the thread), stops any exposure, closes the
    /// camera. Deliberately does NOT switch the cooler off: an abrupt stop
    /// stresses the TEC and can cause condensation. See docs/user/cooling.md.
    ~Camera();

    Camera(const Camera&) = delete;
    Camera& operator=(const Camera&) = delete;

    // ---- static description -------------------------------------------
    const ASI_CAMERA_INFO& info() const noexcept { return info_; }
    int id() const noexcept { return info_.CameraID; }
    /// Rule 4 — CameraInfo.BitDepth, reported as-is.
    int sensor_bit_depth() const noexcept { return info_.BitDepth; }
    std::vector<int> supported_bins() const;
    std::vector<PixelFormat> supported_formats() const;
    const std::vector<ASI_CONTROL_CAPS>& controls() const noexcept { return caps_; }
    const ASI_CONTROL_CAPS* caps(ASI_CONTROL_TYPE type) const noexcept;
    bool has_control(ASI_CONTROL_TYPE type) const noexcept { return caps(type) != nullptr; }
    GainOffsetPresets gain_offset_presets() const;

    // ---- controls ---------------------------------------------------------
    long get_control(ASI_CONTROL_TYPE type, bool* is_auto = nullptr) const;
    /// Scalar controls (gain, offset, cooler, ...) may change while streaming,
    /// as the SDK supports. Controls that change the readout format
    /// (ASI_HARDWARE_BIN, ASI_HIGH_SPEED_MODE) stop the stream first (Rule 2).
    void set_control(ASI_CONTROL_TYPE type, long value, bool is_auto = false);

    /// Exposure in microseconds. Changing it recomputes the video wait (Rule 3).
    long exposure_us() const;
    void set_exposure_us(long us);
    int current_video_timeout_ms() const noexcept { return video_timeout_ms_.load(); }

    /// Sensor temperature in degrees C (ASI_TEMPERATURE / 10).
    double temperature_c() const;

    // ---- geometry / format ----------------------------------------------
    /// Rule 1 — binning first, then align the ROI in the new binned frame,
    /// then ASISetROIFormat + ASISetStartPos, then read back. Returns the ROI
    /// actually applied. Stops a running stream first (Rule 2).
    Roi set_roi(const Roi& requested, bool strict = false);
    /// Full frame at the given binning.
    Roi clear_roi(int bin);
    /// Read back from the SDK.
    Roi roi() const;

    PixelFormat pixel_format() const noexcept { return format_; }
    void set_pixel_format(PixelFormat f);
    /// Bit depth of the *output* data in the current pixel format (Rule 4).
    int output_bit_depth() const noexcept;
    int output_bytes_per_pixel() const noexcept { return bytes_per_pixel(format_); }
    std::size_t frame_bytes() const;

    // ---- trigger (Rule 5) -------------------------------------------------
    bool is_trigger_camera() const noexcept { return info_.IsTriggerCam == ASI_TRUE; }
    std::vector<ASI_CAMERA_MODE> supported_modes() const;
    ASI_CAMERA_MODE camera_mode() const;
    void set_camera_mode(ASI_CAMERA_MODE mode);

    // ---- acquisition (Rule 2) ---------------------------------------------
    Mode mode() const noexcept { return mode_.load(); }

    /// Single exposure (ASIStartExposure / ASIGetExpStatus / ASIGetDataAfterExp).
    /// Blocks until the image is downloaded. Stops a running stream first.
    /// Returns a reference to an internal buffer valid until the next snap or
    /// format change.
    const std::vector<std::uint8_t>& snap();
    const std::vector<std::uint8_t>& last_snap() const noexcept { return snap_buffer_; }

    /// Start video mode on an internal thread. `max_frames` <= 0 means
    /// "until stopped". Throws if already streaming.
    void start_video(FrameCallback on_frame, long max_frames = 0,
                     StreamFinishedCallback on_finished = {});
    /// Ask the stream to end, join the thread, then ASIStopVideoCapture —
    /// in that order, so ASIStopVideoCapture never runs while ASIGetVideoData
    /// is in flight. Safe to call when not streaming. Must not be called from
    /// inside the frame callback (return false there instead).
    void stop_video();
    bool is_streaming() const noexcept { return mode_.load() == Mode::Video; }
    int dropped_frames() const;

private:
    void stop_video_locked(std::unique_lock<std::mutex>& lock);
    void apply_format_locked(const Roi& roi);
    void stream_loop(FrameCallback on_frame, long max_frames, StreamFinishedCallback on_finished);
    void post_process(std::uint8_t* data, std::size_t bytes) const noexcept;
    void check(int code, const char* call) const;

    ASI_CAMERA_INFO info_{};
    std::vector<ASI_CONTROL_CAPS> caps_;
    PixelFormat format_ = PixelFormat::RAW16;
    std::atomic<Mode> mode_{Mode::Idle};
    std::atomic<int> video_timeout_ms_{500};
    std::atomic<bool> stop_requested_{false};

    // Guards every SDK call that changes state or mode. The stream thread
    // takes it only for bookkeeping, never while blocked in ASIGetVideoData.
    mutable std::mutex mutex_;
    std::thread stream_thread_;
    std::thread::id stream_thread_id_{};
    std::vector<std::uint8_t> snap_buffer_;
};

}  // namespace zwo
