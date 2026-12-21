// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// zwo::Camera against the mock SDK. ctest runs this executable twice:
//   ZWO_MOCK_MODEL=asi6200mm   (16-bit, cooled, no trigger)
//   ZWO_MOCK_MODEL=synthetic12 (12-bit, trigger camera)
// with ZWO_MOCK_TIME_SCALE=0.01 so a "10 s" exposure takes 100 ms.
// Every test ends by asserting the mock saw zero protocol violations.

#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include "test_support.hpp"
#include "zwo/camera.hpp"
#include "zwo_mock.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

using zwo::Camera;
using zwo::Roi;

namespace {

void expect_no_violations(const Camera& cam) {
    const int n = ZWOMock_ViolationCount(cam.id());
    if (n != 0) std::printf("  mock SDK violation: %s\n", ZWOMock_LastViolation(cam.id()));
    CHECK_EQ(n, 0);
}

unsigned px16(const std::vector<std::uint8_t>& buf, int width, int col, int row) {
    std::uint16_t v;
    std::memcpy(&v, buf.data() + 2 * (static_cast<std::size_t>(row) * width + col), 2);
    return v;
}

void wait_until(const std::function<bool()>& done, int max_ms) {
    for (int i = 0; i < max_ms / 5 && !done(); ++i) std::this_thread::sleep_for(std::chrono::milliseconds(5));
}

}  // namespace

TEST_CASE("mock_is_linked") { CHECK_EQ(ZWOMock_IsMock(), 1); }

TEST_CASE("open_defaults") {
    CHECK(zwo::camera_count() >= 1);
    Camera cam(0);
    const Roi r = cam.roi();
    CHECK_EQ(r.bin, 1);
    CHECK_EQ(r.x, 0);
    CHECK_EQ(r.y, 0);
    CHECK_EQ(static_cast<long>(r.width), cam.info().MaxWidth - cam.info().MaxWidth % 8);
    CHECK(cam.pixel_format() == zwo::PixelFormat::RAW16);
    CHECK(cam.has_control(ASI_GAIN));
    expect_no_violations(cam);
}

// ---- Rule 1 -------------------------------------------------------------------

TEST_CASE("rule1_binning_then_aligned_roi") {
    Camera cam(0);
    const Roi applied = cam.set_roi(Roi{13, 9, 203, 101, 2});
    CHECK_EQ(applied.bin, 2);
    CHECK(applied.width % 8 == 0);
    CHECK(applied.height % 2 == 0);
    CHECK(applied == cam.roi());  // read back equals what was returned
    CHECK((applied.x >= 13 && applied.y >= 9));
    const Roi full = cam.clear_roi(2);
    CHECK_EQ(static_cast<long>(full.width), (cam.info().MaxWidth / 2) / 8 * 8);
    CHECK_THROWS_AS(cam.set_roi(Roi{13, 9, 203, 101, 2}, /*strict=*/true), zwo::UsageError);
    CHECK_THROWS_AS(cam.set_roi(Roi{0, 0, 0, 0, 7}), zwo::UsageError);  // unsupported bin
    expect_no_violations(cam);
}

TEST_CASE("rule1_full_frame_after_bin_round_trip") {
    // The official adapter rescales the old ROI on a bin change, so
    // bin 4 -> bin 1 on an ASI6200 ends at width 9568 instead of 9576.
    Camera cam(0);
    const auto bins = cam.supported_bins();
    const int big = bins.back();
    cam.clear_roi(big);
    const Roi back = cam.clear_roi(1);
    CHECK_EQ(static_cast<long>(back.width), cam.info().MaxWidth - cam.info().MaxWidth % 8);
    CHECK_EQ(static_cast<long>(back.height), cam.info().MaxHeight - cam.info().MaxHeight % 2);
    expect_no_violations(cam);
}

TEST_CASE("rule1_mock_rejects_illegal_roi") {
    Camera cam(0);
    CHECK_EQ(ASISetROIFormat(cam.id(), 100, 50, 1, ASI_IMG_RAW16), ASI_ERROR_INVALID_SIZE);  // 100 % 8
    CHECK_EQ(ASISetROIFormat(cam.id(), 96, 51, 1, ASI_IMG_RAW16), ASI_ERROR_INVALID_SIZE);   // 51 % 2
    CHECK_EQ(ASISetROIFormat(cam.id(), static_cast<int>(cam.info().MaxWidth) + 8, 50, 1, ASI_IMG_RAW16),
             ASI_ERROR_INVALID_SIZE);
    CHECK_EQ(ASISetROIFormat(cam.id(), 96, 50, 1, ASI_IMG_RAW16), ASI_SUCCESS);
    CHECK_EQ(ASISetStartPos(cam.id(), static_cast<int>(cam.info().MaxWidth), 0), ASI_ERROR_OUTOF_BOUNDARY);
}

TEST_CASE("roi_start_is_visible_in_pixels") {
    Camera cam(0);
    cam.set_exposure_us(1000);
    const Roi r = cam.set_roi(Roi{16, 10, 64, 8, 1});
    const auto& buf = cam.snap();
    CHECK_EQ(buf.size(), static_cast<std::size_t>(64 * 8 * 2));
    const long offset = cam.get_control(ASI_OFFSET);
    const int depth = cam.sensor_bit_depth();
    const unsigned expected = ZWOMock_PatternValue(r.x, r.y, 0, static_cast<int>(offset), depth) << (16 - depth);
    CHECK_EQ(px16(buf, r.width, 0, 0), expected);
    expect_no_violations(cam);
}

// ---- Rule 2 -------------------------------------------------------------------

TEST_CASE("rule2_snap_while_streaming_stops_video_first") {
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 256, 128, 1});
    cam.set_exposure_us(5000);
    std::atomic<int> frames{0};
    cam.start_video([&](const zwo::FrameView&) {
        ++frames;
        return true;
    });
    CHECK(cam.is_streaming());
    wait_until([&] { return frames.load() > 0; }, 2000);
    cam.snap();  // live -> snap
    CHECK(!cam.is_streaming());
    CHECK(cam.mode() == zwo::Mode::Idle);
    CHECK(frames.load() > 0);
    expect_no_violations(cam);
}

TEST_CASE("rule2_format_change_while_streaming_stops_video_first") {
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 256, 128, 1});
    cam.set_exposure_us(2000);
    cam.start_video([](const zwo::FrameView&) { return true; });
    cam.set_roi(Roi{0, 0, 128, 64, 1});
    CHECK(!cam.is_streaming());
    cam.start_video([](const zwo::FrameView&) { return true; });
    cam.set_pixel_format(zwo::PixelFormat::RAW8);
    CHECK(!cam.is_streaming());
    expect_no_violations(cam);
}

TEST_CASE("rule2_mock_rejects_mode_mixing") {
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 64, 32, 1});
    CHECK_EQ(ASIStartVideoCapture(cam.id()), ASI_SUCCESS);
    CHECK_EQ(ASIStartExposure(cam.id(), ASI_FALSE), ASI_ERROR_VIDEO_MODE_ACTIVE);
    CHECK_EQ(ASISetROIFormat(cam.id(), 64, 32, 1, ASI_IMG_RAW16), ASI_ERROR_VIDEO_MODE_ACTIVE);
    CHECK_EQ(ASIStopVideoCapture(cam.id()), ASI_SUCCESS);
    CHECK(ZWOMock_ViolationCount(cam.id()) >= 2);  // the mock noticed
}

TEST_CASE("rule2_max_frames_and_restart") {
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 64, 32, 1});
    cam.set_exposure_us(1000);
    std::atomic<int> frames{0};
    std::atomic<int> finished{-1};
    cam.start_video(
        [&](const zwo::FrameView& f) {
            CHECK_EQ(f.width, 64);
            ++frames;
            return true;
        },
        5, [&](int code) { finished = code; });
    wait_until([&] { return finished.load() >= 0; }, 3000);
    CHECK_EQ(frames.load(), 5);
    CHECK_EQ(finished.load(), static_cast<int>(ASI_SUCCESS));
    CHECK(!cam.is_streaming());
    cam.start_video([](const zwo::FrameView&) { return true; });  // restart after a finished run
    cam.stop_video();
    expect_no_violations(cam);
}

TEST_CASE("rule2_stop_from_callback_is_refused") {
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 64, 32, 1});
    cam.set_exposure_us(1000);
    std::atomic<bool> threw{false};
    cam.start_video([&](const zwo::FrameView&) {
        try {
            cam.stop_video();
        } catch (const zwo::UsageError&) {
            threw = true;
        }
        return false;
    });
    wait_until([&] { return !cam.is_streaming(); }, 3000);
    cam.stop_video();
    CHECK(threw.load());
    expect_no_violations(cam);
}

// ---- Rule 3 -------------------------------------------------------------------

TEST_CASE("rule3_long_exposure_video_wait") {
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 64, 32, 1});
    cam.set_exposure_us(10000000L);  // "10 s" (100 ms with time scale 0.01)
    CHECK_EQ(cam.current_video_timeout_ms(), 22000);  // first frame: 2*10000 + 2*1000
    std::atomic<int> frames{0};
    cam.start_video([&](const zwo::FrameView&) {
        ++frames;
        return frames.load() < 3;
    });
    wait_until([&] { return !cam.is_streaming(); }, 5000);
    cam.stop_video();
    CHECK_EQ(frames.load(), 3);
    // The first wait carried the start-up allowance; later waits use the
    // measured readout, which never drops below ZWO's +500 floor.
    const int last = ZWOMock_LastVideoWaitMs(cam.id());
    CHECK(last >= 20500);
    CHECK(last <= 22000);
    cam.set_exposure_us(1000000L);
    CHECK(cam.current_video_timeout_ms() >= 2500);
    expect_no_violations(cam);
}

TEST_CASE("rule3_mock_times_out_with_a_too_short_wait") {
    // Shows the mock catches the classic bug (a fixed 1000 ms wait).
    Camera cam(0);
    cam.set_roi(Roi{0, 0, 64, 32, 1});
    cam.set_exposure_us(10000000L);
    std::vector<unsigned char> buf(64 * 32 * 2);
    CHECK_EQ(ASIStartVideoCapture(cam.id()), ASI_SUCCESS);
    CHECK_EQ(ASIGetVideoData(cam.id(), buf.data(), static_cast<long>(buf.size()), 1000), ASI_ERROR_TIMEOUT);
    CHECK_EQ(ASIStopVideoCapture(cam.id()), ASI_SUCCESS);
}

namespace {
void set_env(const char* name, const char* value) {
#ifdef _WIN32
    _putenv_s(name, value);
#else
    setenv(name, value, 1);
#endif
}
}  // namespace

TEST_CASE("rule3_first_full_frame_needs_readout_allowance") {
    // Measured 2026-12-18 on the ASI6200MM Pro: the first full frame after
    // ASIStartVideoCapture arrives ~0.75 s later even at 1 ms exposure, so
    // ZWO's 2*exposure+500 wait times out. Real time (scale 1) for this test.
    const char* old = std::getenv("ZWO_MOCK_TIME_SCALE");
    const std::string saved = old ? old : "";
    set_env("ZWO_MOCK_TIME_SCALE", "1");
    ZWOMock_Reset();
    {
        Camera cam(0);
        if (cam.info().MaxHeight >= 4000) {  // the ASI6200 model; skip the small synthetic one
            cam.set_exposure_us(1000);
            const auto r = cam.roi();
            std::vector<unsigned char> buf(static_cast<size_t>(r.width) * r.height * 2);
            CHECK_EQ(ASIStartVideoCapture(cam.id()), ASI_SUCCESS);
            CHECK_EQ(ASIGetVideoData(cam.id(), buf.data(), static_cast<long>(buf.size()), 2 * 1 + 500),
                     ASI_ERROR_TIMEOUT);
            CHECK_EQ(ASIStopVideoCapture(cam.id()), ASI_SUCCESS);
            CHECK_EQ(ASIStartVideoCapture(cam.id()), ASI_SUCCESS);
            CHECK_EQ(ASIGetVideoData(cam.id(), buf.data(), static_cast<long>(buf.size()),
                                     zwo::video_timeout_ms(1000)),
                     ASI_SUCCESS);
            CHECK_EQ(ASIStopVideoCapture(cam.id()), ASI_SUCCESS);
        }
    }
    set_env("ZWO_MOCK_TIME_SCALE", saved.c_str());
    ZWOMock_Reset();
}

TEST_CASE("rule3_streaming_survives_the_first_frame_latency") {
    // Full frame, real time: the core's first wait (2*exp + 2000) must cover it.
    const char* old = std::getenv("ZWO_MOCK_TIME_SCALE");
    const std::string saved = old ? old : "";
    set_env("ZWO_MOCK_TIME_SCALE", "1");
    ZWOMock_Reset();
    {
        Camera cam(0);
        if (cam.info().MaxHeight >= 4000) {
            cam.set_exposure_us(1000);
            std::atomic<int> frames{0};
            cam.start_video([&](const zwo::FrameView&) { return ++frames < 2; });
            wait_until([&] { return !cam.is_streaming(); }, 10000);
            cam.stop_video();
            CHECK_EQ(frames.load(), 2);
            // The estimate adapts down from the first-frame allowance (~330 ms here).
            // WARN, not CHECK: it includes the mock's time to render 61 M pixels,
            // which on a loaded machine can exceed the allowance (seen once).
            CHECK(cam.readout_estimate_ms() > 0);
            WARN(cam.readout_estimate_ms() < zwo::kFirstFrameReadoutMs);
            expect_no_violations(cam);
        }
    }
    set_env("ZWO_MOCK_TIME_SCALE", saved.c_str());
    ZWOMock_Reset();
}

// ---- Rule 4 -------------------------------------------------------------------

TEST_CASE("rule4_bit_depth_reported_as_is") {
    Camera cam(0);
    cam.set_exposure_us(1000);
    cam.set_roi(Roi{0, 0, 64, 8, 1});
    const int depth = cam.sensor_bit_depth();
    CHECK_EQ(cam.output_bit_depth(), 16);  // RAW16 container
    const long offset = cam.get_control(ASI_OFFSET);
    const auto& raw = cam.snap();
    const unsigned v0 = px16(raw, 64, 5, 3);
    if (depth == 16) {
        // ASI6200: native 16-bit, nothing to shift, no RAW16_LSB format offered
        for (auto f : cam.supported_formats()) CHECK(f != zwo::PixelFormat::RAW16_LSB);
        CHECK_EQ(v0, ZWOMock_PatternValue(5, 3, 0, static_cast<int>(offset), 16));
    } else {
        // < 16-bit sensor: SDK data is MSB-aligned; RAW16_LSB shifts it down
        CHECK_EQ(v0 & ((1u << (16 - depth)) - 1u), 0u);
        cam.set_pixel_format(zwo::PixelFormat::RAW16_LSB);
        CHECK_EQ(cam.output_bit_depth(), depth);
        const auto& lsb = cam.snap();
        CHECK_EQ(px16(lsb, 64, 5, 3), ZWOMock_PatternValue(5, 3, 1, static_cast<int>(offset), depth));
        CHECK(px16(lsb, 64, 5, 3) < (1u << depth));
    }
    expect_no_violations(cam);
}

// ---- Rule 5 -------------------------------------------------------------------

TEST_CASE("rule5_trigger_only_on_trigger_cameras") {
    Camera cam(0);
    if (!cam.is_trigger_camera()) {
        CHECK(cam.supported_modes().size() == 1);
        CHECK(cam.camera_mode() == ASI_MODE_NORMAL);
        cam.set_camera_mode(ASI_MODE_NORMAL);  // no-op, allowed
        CHECK_THROWS_AS(cam.set_camera_mode(ASI_MODE_TRIG_RISE_EDGE), zwo::UsageError);
    } else {
        CHECK(cam.supported_modes().size() > 1);
        cam.set_roi(Roi{0, 0, 64, 32, 1});
        cam.set_exposure_us(1000);
        cam.set_camera_mode(ASI_MODE_TRIG_SOFT_EDGE);
        CHECK(cam.camera_mode() == ASI_MODE_TRIG_SOFT_EDGE);
        std::atomic<int> frames{0};
        cam.start_video([&](const zwo::FrameView&) {
            ++frames;
            return true;
        });
        CHECK_EQ(ASISendSoftTrigger(cam.id(), ASI_TRUE), ASI_SUCCESS);
        wait_until([&] { return frames.load() > 0; }, 2000);
        cam.stop_video();
        CHECK_EQ(frames.load(), 1);
        cam.set_camera_mode(ASI_MODE_NORMAL);
    }
    expect_no_violations(cam);
}

// ---- cooling --------------------------------------------------------------------

namespace {
// Runs a test with another ZWO_MOCK_TIME_SCALE (re-scans the mock cameras).
struct ScopedTimeScale {
    std::string saved;
    explicit ScopedTimeScale(const char* scale) {
        const char* old = std::getenv("ZWO_MOCK_TIME_SCALE");
        saved = old ? old : "";
        set_env("ZWO_MOCK_TIME_SCALE", scale);
        ZWOMock_Reset();
    }
    ~ScopedTimeScale() {
        set_env("ZWO_MOCK_TIME_SCALE", saved.c_str());
        ZWOMock_Reset();
    }
};
bool is_asi6200(const Camera& cam) { return std::string(cam.info().Name).find("ASI6200") != std::string::npos; }
}  // namespace

TEST_CASE("cooler_drifts_towards_target") {
    Camera cam(0);
    if (!cam.info().IsCoolerCam) SKIP("not a cooled camera");
    const double t0 = cam.temperature_c();
    cam.set_control(ASI_TARGET_TEMP, -10);
    cam.set_control(ASI_COOLER_ON, 1);
    std::this_thread::sleep_for(std::chrono::milliseconds(1000));  // 100 s simulated
    const double t1 = cam.temperature_c();
    CHECK(t1 < t0 - 5.0);
    CHECK(cam.get_control(ASI_COOLER_POWER_PERC) > 0);
    cam.set_control(ASI_COOLER_ON, 0);
    expect_no_violations(cam);
}

TEST_CASE("cooler_cannot_reach_beyond_max_delta") {
    // Measured: from 28.5 C the ASI6200 reached 1.6 C at 100 % power (dT ~27 C).
    ScopedTimeScale fast("0.0005");
    Camera cam(0);
    if (!cam.info().IsCoolerCam || !is_asi6200(cam)) SKIP("ASI6200 cooler model");
    const double ambient = cam.temperature_c();
    CHECK(std::fabs(ambient - 28.5) < 0.2);
    cam.set_control(ASI_TARGET_TEMP, -10);
    cam.set_control(ASI_COOLER_ON, 1);
    std::this_thread::sleep_for(std::chrono::milliseconds(800));  // ~27 min simulated
    const double t = cam.temperature_c();
    CHECK(t > ambient - 27.5);
    CHECK(t < ambient - 25.0);
    CHECK(cam.get_control(ASI_COOLER_POWER_PERC) >= 95);
    cam.set_control(ASI_COOLER_ON, 0);
}

TEST_CASE("close_switches_the_cooler_off") {
    // Measured: ASICloseCamera turns the TEC off (CoolerOn = 0 after reopen).
    {
        Camera cam(0);
        if (!cam.info().IsCoolerCam) SKIP("not a cooled camera");
        cam.set_control(ASI_COOLER_ON, 1);
    }
    Camera again(0);
    CHECK_EQ(again.get_control(ASI_COOLER_ON), 0);
}

TEST_CASE("warm_up_ramps_target_then_switches_off") {
    ScopedTimeScale fast("0.0005");
    Camera cam(0);
    if (!cam.info().IsCoolerCam) SKIP("not a cooled camera");
    const double ambient = cam.temperature_c();
    cam.set_control(ASI_TARGET_TEMP, static_cast<long>(ambient - 20));
    cam.set_control(ASI_COOLER_ON, 1);
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
    CHECK(cam.get_control(ASI_COOLER_POWER_PERC) > 50);
    zwo::WarmUpOptions o;
    o.max_total = std::chrono::seconds(5);
    o.step_interval = std::chrono::milliseconds(40);  // 80 s simulated per step
    std::vector<double> targets;
    const bool idle = cam.warm_up_and_cooler_off(o, [&](double target, double, int) { targets.push_back(target); });
    CHECK(idle);
    CHECK(targets.size() >= 3);
    for (std::size_t i = 1; i < targets.size(); ++i) CHECK(targets[i] >= targets[i - 1]);
    CHECK_EQ(cam.get_control(ASI_COOLER_ON), 0);
    CHECK(cam.temperature_c() > ambient - 5);
    expect_no_violations(cam);
}

TEST_CASE("warm_up_is_bounded") {
    ScopedTimeScale fast("0.0005");
    Camera cam(0);
    if (!cam.info().IsCoolerCam) SKIP("not a cooled camera");
    cam.set_control(ASI_TARGET_TEMP, -40);
    cam.set_control(ASI_COOLER_ON, 1);
    std::this_thread::sleep_for(std::chrono::milliseconds(300));
    zwo::WarmUpOptions o;
    o.max_total = std::chrono::milliseconds(100);
    o.step_interval = std::chrono::milliseconds(50);
    const auto t0 = std::chrono::steady_clock::now();
    CHECK(!cam.warm_up_and_cooler_off(o));
    CHECK(std::chrono::steady_clock::now() - t0 < std::chrono::seconds(2));
    CHECK_EQ(cam.get_control(ASI_COOLER_ON), 0);
}

// ---- Rule 8: HighSpeedMode is RAW8-only ------------------------------------------

TEST_CASE("rule8_high_speed_refused_in_raw16") {
    Camera cam(0);
    if (!cam.has_control(ASI_HIGH_SPEED_MODE)) SKIP("no HighSpeedMode");
    CHECK(zwo::is_16bit(cam.pixel_format()));
    CHECK_THROWS_AS(cam.set_control(ASI_HIGH_SPEED_MODE, 1), zwo::UsageError);
    CHECK_EQ(cam.get_control(ASI_HIGH_SPEED_MODE), 0);
    cam.set_pixel_format(zwo::PixelFormat::RAW8);
    cam.set_control(ASI_HIGH_SPEED_MODE, 1);
    CHECK_EQ(cam.get_control(ASI_HIGH_SPEED_MODE), 1);
    cam.set_pixel_format(zwo::PixelFormat::RAW16);  // auto-off
    CHECK_EQ(cam.get_control(ASI_HIGH_SPEED_MODE), 0);
    expect_no_violations(cam);
}

TEST_CASE("rule8_mock_reproduces_raw16_high_speed_timeout") {
    // Measured: RAW16 + HighSpeedMode never delivers at bin 1 and 3 (rc 11);
    // bin 2/4 work. The mock reproduces it, so Rule 8 is enforceable.
    Camera cam(0);
    if (!is_asi6200(cam)) SKIP("ASI6200 quirk");
    const int id = cam.id();
    std::vector<unsigned char> buf(64 * 32 * 2);
    for (int bin : {1, 2}) {
        CHECK_EQ(ASISetROIFormat(id, 64, 32, bin, ASI_IMG_RAW16), ASI_SUCCESS);
        CHECK_EQ(ASISetControlValue(id, ASI_HIGH_SPEED_MODE, 1, ASI_FALSE), ASI_SUCCESS);
        CHECK_EQ(ASISetControlValue(id, ASI_EXPOSURE, 1000, ASI_FALSE), ASI_SUCCESS);
        CHECK_EQ(ASIStartVideoCapture(id), ASI_SUCCESS);
        const int rc = ASIGetVideoData(id, buf.data(), static_cast<long>(buf.size()), 3000);
        CHECK_EQ(ASIStopVideoCapture(id), ASI_SUCCESS);
        CHECK_EQ(ASISetControlValue(id, ASI_HIGH_SPEED_MODE, 0, ASI_FALSE), ASI_SUCCESS);
        CHECK_EQ(rc, bin == 1 ? ASI_ERROR_TIMEOUT : ASI_SUCCESS);
    }
}

// ---- Rule 9: hardware bin 3 is experimental on the ASI6200 -----------------------

TEST_CASE("rule9_hw_bin3_width_is_limited") {
    // ASI6200 hardware bin 3: binned columns 3184-3191 are a ~24600 ADU
    // stripe, so the usable frame is 3176 wide (hwbin_quirks.json).
    Camera cam(0);
    if (cam.quirks().hw_bin_max_width.empty()) SKIP("no hardware-bin quirk");
    CHECK_EQ(cam.set_roi(Roi{0, 0, 0, 0, 3}).width, 3192);  // software bin 3: full width
    CHECK_EQ(cam.max_binned_width(3), 3192);
    cam.set_control(ASI_HARDWARE_BIN, 1);                   // narrows the current ROI
    CHECK_EQ(cam.roi().width, 3176);
    CHECK_EQ(cam.max_binned_width(3), 3176);
    CHECK_EQ(cam.set_roi(Roi{0, 0, 0, 0, 3}).width, 3176);
    CHECK_THROWS_AS(cam.set_roi(Roi{1600, 0, 1600, 2128, 3}, true), zwo::UsageError);
    const Roi r = cam.set_roi(Roi{1600, 0, 1600, 2128, 3});
    CHECK(r.x + r.width <= 3176);
    // pixels: the stripe never reaches the image
    cam.set_exposure_us(1000);
    cam.set_roi(Roi{0, 0, 0, 0, 3});
    const auto& img = cam.snap();
    const Roi full = cam.roi();
    unsigned mx = 0;
    for (int y = 0; y < full.height; y += 97)
        for (int x = full.width - 16; x < full.width; ++x) mx = std::max(mx, px16(img, full.width, x, y));
    CHECK(mx < 20000);
    // hardware bin 2 is not limited
    CHECK_EQ(cam.set_roi(Roi{0, 0, 0, 0, 2}).width, 4784);
    cam.set_control(ASI_HARDWARE_BIN, 0);
    expect_no_violations(cam);
}

TEST_CASE("rule9_mock_paints_the_hw_bin3_stripe") {
    // Without the limit the stripe is there (so a regression is caught).
    Camera cam(0);
    if (cam.quirks().hw_bin_max_width.empty()) SKIP("no hardware-bin quirk");
    const int id = cam.id();
    ASISetControlValue(id, ASI_HARDWARE_BIN, 1, ASI_FALSE);
    std::vector<unsigned char> buf(static_cast<std::size_t>(3192) * 4 * 2);
    CHECK_EQ(ASISetROIFormat(id, 3192, 4, 3, ASI_IMG_RAW16), ASI_SUCCESS);
    ASISetControlValue(id, ASI_EXPOSURE, 1000, ASI_FALSE);
    CHECK_EQ(ASIStartExposure(id, ASI_FALSE), ASI_SUCCESS);
    ASI_EXPOSURE_STATUS st = ASI_EXP_WORKING;
    while (ASIGetExpStatus(id, &st) == ASI_SUCCESS && st == ASI_EXP_WORKING)
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    CHECK_EQ(ASIGetDataAfterExp(id, buf.data(), static_cast<long>(buf.size())), ASI_SUCCESS);
    CHECK(px16(buf, 3192, 3184, 1) > 20000);
    CHECK(px16(buf, 3192, 3191, 1) > 20000);
    CHECK(px16(buf, 3192, 3100, 1) < 20000);
    ASISetControlValue(id, ASI_HARDWARE_BIN, 0, ASI_FALSE);
}

TEST_CASE("rule1_start_position_is_read_back") {
    // Measured: at hardware bin 3 the SDK moved start x 1592 -> 1589.
    Camera cam(0);
    if (cam.quirks().hw_bin_max_width.empty()) SKIP("no hardware-bin quirk");
    cam.set_control(ASI_HARDWARE_BIN, 1);
    const Roi r = cam.set_roi(Roi{1592, 0, 1576, 2128, 3});
    CHECK_EQ(r.x, 1589);  // what the SDK applied, not what was asked
    CHECK_EQ(r.width, 1576);
    CHECK_EQ(cam.roi().x, 1589);
    cam.set_control(ASI_HARDWARE_BIN, 0);
    expect_no_violations(cam);
}

namespace {
struct DarkStats {
    double mean = 0;
    unsigned min = 65535, max = 0;
    std::size_t zeros = 0;
};
DarkStats dark_snap(int id, int w, int h, int bin) {
    std::vector<unsigned char> buf(static_cast<std::size_t>(w) * h * 2);
    ASISetROIFormat(id, w, h, bin, ASI_IMG_RAW16);
    ASISetControlValue(id, ASI_EXPOSURE, 10000, ASI_FALSE);
    ASIStartExposure(id, ASI_TRUE);
    ASI_EXPOSURE_STATUS st = ASI_EXP_WORKING;
    while (ASIGetExpStatus(id, &st) == ASI_SUCCESS && st == ASI_EXP_WORKING)
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    DarkStats d;
    if (st != ASI_EXP_SUCCESS || ASIGetDataAfterExp(id, buf.data(), static_cast<long>(buf.size())) != ASI_SUCCESS)
        return d;
    double sum = 0;
    const std::size_t n = buf.size() / 2;
    for (std::size_t i = 0; i < n; ++i) {
        std::uint16_t v;
        std::memcpy(&v, buf.data() + 2 * i, 2);
        sum += v;
        d.min = std::min<unsigned>(d.min, v);
        d.max = std::max<unsigned>(d.max, v);
        if (v == 0) ++d.zeros;
    }
    d.mean = sum / static_cast<double>(n);
    return d;
}
}  // namespace

TEST_CASE("mock_darks_match_measurements") {
    Camera cam(0);
    if (!is_asi6200(cam)) SKIP("ASI6200 dark model");
    const int id = cam.id();
    ASISetControlValue(id, ASI_GAIN, 0, ASI_FALSE);
    // offset 10 (SDK HighestDR) clips a few bin-1 pixels to 0; offset 20 does not
    ASISetControlValue(id, ASI_OFFSET, 10, ASI_FALSE);
    const DarkStats o10 = dark_snap(id, 9576, 6388, 1);
    CHECK(std::fabs(o10.mean - 102.7) < 1.0);
    CHECK(o10.zeros > 0);
    ASISetControlValue(id, ASI_OFFSET, 20, ASI_FALSE);
    const DarkStats o20 = dark_snap(id, 9576, 6388, 1);
    CHECK(std::fabs(o20.mean - 202.7) < 2.0);
    CHECK_EQ(o20.zeros, static_cast<std::size_t>(0));
    // hardware bin 2: lower dark level (94.7 vs 102.3 ADU); bin 3: artifact
    ASISetControlValue(id, ASI_OFFSET, 10, ASI_FALSE);
    ASISetControlValue(id, ASI_HARDWARE_BIN, 1, ASI_FALSE);
    const DarkStats hw2 = dark_snap(id, 4784, 3194, 2);
    CHECK(std::fabs(hw2.mean - 94.7) < 1.0);
    CHECK(hw2.max > 112);  // noisier than software bin 2 (std 7.4 vs 2.4; sw max <= 102+8)
    const DarkStats hw3 = dark_snap(id, 3192, 2128, 3);
    CHECK(hw3.max >= 24000);  // right-edge stripe
    const DarkStats hw3c = dark_snap(id, 3176, 2128, 3);
    CHECK(hw3c.max < 1000);
    ASISetControlValue(id, ASI_HARDWARE_BIN, 0, ASI_FALSE);
    const DarkStats sw3 = dark_snap(id, 3192, 2128, 3);
    CHECK(sw3.max < 1000);
}

namespace {
std::vector<std::uint16_t> dark_frame(int id, int w, int h) {
    std::vector<std::uint16_t> px(static_cast<std::size_t>(w) * h);
    ASISetROIFormat(id, w, h, 1, ASI_IMG_RAW16);
    ASISetControlValue(id, ASI_EXPOSURE, 10000, ASI_FALSE);
    ASIStartExposure(id, ASI_TRUE);
    ASI_EXPOSURE_STATUS st = ASI_EXP_WORKING;
    while (ASIGetExpStatus(id, &st) == ASI_SUCCESS && st == ASI_EXP_WORKING)
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    if (st == ASI_EXP_SUCCESS)
        ASIGetDataAfterExp(id, reinterpret_cast<unsigned char*>(px.data()), static_cast<long>(px.size() * 2));
    return px;
}
// Per-pixel sigma over n dark frames (two-pass; small ROI).
std::vector<double> pixel_sigma(int id, int w, int h, int n) {
    std::vector<std::vector<std::uint16_t>> f;
    for (int k = 0; k < n; ++k) f.push_back(dark_frame(id, w, h));
    std::vector<double> sig(f[0].size());
    for (std::size_t i = 0; i < sig.size(); ++i) {
        double m = 0, v = 0;
        for (const auto& fr : f) m += fr[i];
        m /= n;
        for (const auto& fr : f) v += (fr[i] - m) * (fr[i] - m);
        sig[i] = std::sqrt(v / (n - 1));
    }
    return sig;
}
}  // namespace

TEST_CASE("mock_darks_have_a_fixed_pixel_pattern") {
    // 32-frame dark stacks of the real ASI6200 (dark_views.json, 2026-12-18):
    // gain 0 / offset 20: median read noise 3.84 ADU, 0.33 % of pixels above 5 x.
    // The mock gives each pixel its own noise level, the same in every frame.
    Camera cam(0);
    if (!is_asi6200(cam)) SKIP("ASI6200 dark model");
    const int id = cam.id();
    ASISetControlValue(id, ASI_GAIN, 0, ASI_FALSE);
    ASISetControlValue(id, ASI_OFFSET, 20, ASI_FALSE);
    const int w = 256, h = 256, n = 16;
    const std::vector<double> a = pixel_sigma(id, w, h, n);
    const std::vector<double> b = pixel_sigma(id, w, h, n);
    std::vector<double> sorted = a;
    std::nth_element(sorted.begin(), sorted.begin() + sorted.size() / 2, sorted.end());
    const double med = sorted[sorted.size() / 2];
    CHECK(std::fabs(med - 3.84) < 0.3);
    std::size_t noisy_a = 0, both = 0;
    for (std::size_t i = 0; i < a.size(); ++i) {
        const bool na = a[i] > 5 * med, nb = b[i] > 5 * med;
        noisy_a += na;
        both += na && nb;
    }
    const double frac = static_cast<double>(noisy_a) / static_cast<double>(a.size());
    CHECK((frac > 0.001 && frac < 0.02));
    CHECK(both * 2 > noisy_a);  // the same pixels are noisy in an independent stack
}

TEST_CASE("mock_frame_rates_match_measurements") {
    // speed_matrix.json (2026-12-18): readout, not exposure, limits the rate;
    // software binning does not help, hardware binning and fewer rows do.
    Camera cam(0);
    if (!is_asi6200(cam)) SKIP("ASI6200 timing model");
    const int id = cam.id();
    auto readout = [&](int w, int h, int bin, ASI_IMG_TYPE t, int hw, int hs) {
        ASISetControlValue(id, ASI_HARDWARE_BIN, hw, ASI_FALSE);
        ASISetControlValue(id, ASI_HIGH_SPEED_MODE, hs, ASI_FALSE);
        ASISetROIFormat(id, w, h, bin, t);
        return ZWOMock_ReadoutMs(id);
    };
    auto close_to = [](double v, double fps) { return std::fabs(v - 1000.0 / fps) < 0.05 * 1000.0 / fps; };
    CHECK(close_to(readout(9576, 6388, 1, ASI_IMG_RAW16, 0, 0), 3.271));
    CHECK(close_to(readout(4784, 3194, 2, ASI_IMG_RAW16, 0, 0), 3.173));
    CHECK(close_to(readout(2392, 1596, 4, ASI_IMG_RAW16, 0, 0), 3.276));
    CHECK(close_to(readout(4784, 3194, 2, ASI_IMG_RAW16, 1, 0), 13.144));
    CHECK(close_to(readout(3192, 2128, 3, ASI_IMG_RAW16, 1, 0), 29.076));
    CHECK(close_to(readout(9576, 6388, 1, ASI_IMG_RAW8, 0, 0), 3.526));
    CHECK(close_to(readout(9576, 6388, 1, ASI_IMG_RAW8, 0, 1), 6.131));
    // 1000 rows at bin 1: measured 20.2 fps; the linear model gives ~20.9
    CHECK(std::fabs(readout(9576, 1000, 1, ASI_IMG_RAW16, 0, 0) - 1000.0 / 20.227) < 5.0);
    ASISetControlValue(id, ASI_HARDWARE_BIN, 0, ASI_FALSE);
    ASISetControlValue(id, ASI_HIGH_SPEED_MODE, 0, ASI_FALSE);
}

// ---- Rule 10: never trust the state left by the previous session ------------------

TEST_CASE("rule10_asi6200_opens_with_the_highest_dr_preset") {
    Camera cam(0);
    if (std::string(cam.info().Name).find("ASI6200") == std::string::npos) SKIP("ASI6200 only");
    // SDK defaults (gain 200, offset 1) clip dark pixels; open with gain 0 / offset 20.
    CHECK_EQ(cam.get_control(ASI_GAIN), 0L);
    CHECK_EQ(cam.get_control(ASI_OFFSET), 20L);
}

TEST_CASE("rule10_open_resets_leftover_state") {
    {
        Camera cam(0);
        const int id = cam.id();
        // leave the camera like the speed-matrix run did: RAW8 + HighSpeedMode
        ASISetROIFormat(id, 64, 32, 2, ASI_IMG_RAW8);
        if (cam.has_control(ASI_HIGH_SPEED_MODE)) ASISetControlValue(id, ASI_HIGH_SPEED_MODE, 1, ASI_FALSE);
        if (cam.has_control(ASI_HARDWARE_BIN)) ASISetControlValue(id, ASI_HARDWARE_BIN, 1, ASI_FALSE);
        ASISetControlValue(id, ASI_GAIN, 42, ASI_FALSE);
        ASISetControlValue(id, ASI_EXPOSURE, 1234, ASI_FALSE);
        if (cam.has_control(ASI_FLIP)) ASISetControlValue(id, ASI_FLIP, ASI_FLIP_BOTH, ASI_FALSE);
    }
    {
        // the mock keeps it across close/open, like the real SDK
        CHECK_EQ(ASIOpenCamera(0), ASI_SUCCESS);
        int w = 0, h = 0, bin = 0;
        ASI_IMG_TYPE t = ASI_IMG_RAW16;
        CHECK_EQ(ASIGetROIFormat(0, &w, &h, &bin, &t), ASI_SUCCESS);
        CHECK_EQ(static_cast<int>(t), static_cast<int>(ASI_IMG_RAW8));
        CHECK_EQ(ASICloseCamera(0), ASI_SUCCESS);
    }
    Camera cam(0);
    const auto r = cam.roi();
    CHECK_EQ(r.bin, 1);
    CHECK_EQ(r.width, static_cast<int>(cam.info().MaxWidth));
    CHECK((cam.pixel_format() == zwo::PixelFormat::RAW16 || cam.pixel_format() == zwo::PixelFormat::RAW8));
    if (cam.has_control(ASI_HIGH_SPEED_MODE)) CHECK_EQ(cam.get_control(ASI_HIGH_SPEED_MODE), 0);
    if (cam.has_control(ASI_HARDWARE_BIN)) CHECK_EQ(cam.get_control(ASI_HARDWARE_BIN), 0);
    if (cam.has_control(ASI_FLIP)) CHECK_EQ(cam.get_control(ASI_FLIP), 0);
    const zwo::ModelQuirks q = zwo::quirks_for(cam.info().Name);
    CHECK_EQ(cam.get_control(ASI_GAIN), q.default_gain >= 0 ? q.default_gain : cam.caps(ASI_GAIN)->DefaultValue);
    CHECK_EQ(cam.exposure_us(), cam.caps(ASI_EXPOSURE)->DefaultValue);
    expect_no_violations(cam);
}

// ---- serial number (C++ lesson 02: add a property end to end) ---------------------

// --8<-- [start:lesson02]
TEST_CASE("serial_number_reads_the_sdk") {
    Camera cam(0);
    // the fixtures carry no real serial: the mock reports 16 zeros for "REDACTED"
    const std::string expected = is_asi6200(cam) ? "0000000000000000" : "0000000000000012";
    CHECK_EQ(cam.serial_number().value_or("none"), expected);

    REQUIRE_EQ(ZWOMock_SetSerial(cam.id(), "1234abcd5678ef90"), 0);
    CHECK_EQ(cam.serial_number().value_or("none"), "1234ABCD5678EF90");  // upper-case hex

    REQUIRE_EQ(ZWOMock_SetSerial(cam.id(), nullptr), 0);  // a camera without a serial number
    CHECK_FALSE(cam.serial_number().has_value());
    expect_no_violations(cam);
}
// --8<-- [end:lesson02]
