// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// Pure-function tests: no camera, no SDK calls. Run in every build
// (real SDK or mock).

#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include "test_support.hpp"
#include "zwo/camera.hpp"

#include <cstdint>
#include <vector>

using zwo::Roi;

// ASI6200: 9576 x 6388
constexpr long W = 9576, H = 6388;

TEST_CASE("align_full_frame_bin1") {
    const Roi r = zwo::align_roi(Roi{0, 0, 0, 0, 1}, W, H);
    CHECK_EQ(r.width, 9576);
    CHECK_EQ(r.height, 6388);
    CHECK_EQ(r.x, 0);
    CHECK_EQ(r.y, 0);
}

TEST_CASE("align_full_frame_bin3_rounds_to_multiples") {
    // 9576/3 = 3192 (multiple of 8), 6388/3 = 2129 -> 2128
    const Roi r = zwo::align_roi(Roi{0, 0, 0, 0, 3}, W, H);
    CHECK_EQ(r.width, 3192);
    CHECK_EQ(r.height, 2128);
    CHECK_EQ(r.bin, 3);
}

TEST_CASE("align_rounds_inward") {
    const Roi r = zwo::align_roi(Roi{3, 5, 101, 51, 1}, W, H);
    // start rounded up to even: 4, 6; end 104/56 -> width 100 -> 96, height 50
    CHECK_EQ(r.x, 4);
    CHECK_EQ(r.y, 6);
    CHECK_EQ(r.width, 96);
    CHECK_EQ(r.height, 50);
    CHECK(r.width % zwo::kWidthMultiple == 0);
    CHECK(r.height % zwo::kHeightMultiple == 0);
    CHECK((r.x >= 3 && r.x + r.width <= 3 + 101));
    CHECK((r.y >= 5 && r.y + r.height <= 5 + 51));
}

TEST_CASE("align_clips_to_binned_sensor") {
    // bin 2: binned sensor is 4788 x 3194
    const Roi r = zwo::align_roi(Roi{4700, 3100, 400, 400, 2}, W, H);
    CHECK(r.x + r.width <= 4788);
    CHECK(r.y + r.height <= 3194);
    CHECK(r.width % 8 == 0);
    CHECK(r.height % 2 == 0);
}

TEST_CASE("align_tiny_roi_grows_to_minimum_non_strict") {
    const Roi r = zwo::align_roi(Roi{10, 10, 4, 1, 1}, W, H);
    CHECK_EQ(r.width, 8);
    CHECK_EQ(r.height, 2);
}

TEST_CASE("align_strict_rejects_illegal") {
    CHECK_THROWS_AS(zwo::align_roi(Roi{0, 0, 100, 50, 1}, W, H, true), zwo::UsageError);
    CHECK_THROWS_AS(zwo::align_roi(Roi{1, 0, 96, 50, 1}, W, H, true), zwo::UsageError);
    CHECK_THROWS_AS(zwo::align_roi(Roi{0, 0, 4, 2, 1}, W, H, true), zwo::UsageError);
    const Roi ok{8, 4, 96, 50, 1};
    CHECK(zwo::align_roi(ok, W, H, true) == ok);
}

TEST_CASE("align_bad_bin_throws") {
    CHECK_THROWS_AS(zwo::align_roi(Roi{0, 0, 0, 0, 0}, W, H), zwo::UsageError);
}

TEST_CASE("unflip_is_its_own_inverse") {
    const Roi r{100, 50, 200, 120, 2};
    for (int flip = 0; flip < 4; ++flip) {
        const Roi u = zwo::unflip_roi(r, flip, W, H);
        CHECK(zwo::unflip_roi(u, flip, W, H) == r);
    }
    const Roi h = zwo::unflip_roi(r, ASI_FLIP_HORIZ, W, H);
    CHECK_EQ(h.x, 4788 - 100 - 200);
    CHECK_EQ(h.y, 50);
}

TEST_CASE("video_timeout_rule3") {
    // 2 * exposure_ms + max(500, 2 * readout_ms); first frame assumes 1000 ms readout
    CHECK_EQ(zwo::kFirstFrameReadoutMs, 1000);
    CHECK_EQ(zwo::video_timeout_ms(0), 2000);
    CHECK_EQ(zwo::video_timeout_ms(1000), 2002);             // 1 ms
    CHECK_EQ(zwo::video_timeout_ms(1500), 2004);             // rounds up to 2 ms
    CHECK_EQ(zwo::video_timeout_ms(10000000L), 22000);       // 10 s
    CHECK_EQ(zwo::video_timeout_ms(1000, 0), 502);           // short readout: ZWO's +500 floor
    CHECK_EQ(zwo::video_timeout_ms(1000, 330), 662);         // ASI6200 steady state, ~3 fps
    CHECK_EQ(zwo::video_timeout_ms(10000000L, 0), 20500);
    CHECK_EQ(zwo::video_timeout_ms(2000000000L, 0), 4000500);
}

TEST_CASE("shift_only_below_16_bits") {
    std::vector<std::uint16_t> d{0xFFF0, 0x1230, 0x0010};
    auto copy = d;
    zwo::shift_raw16_to_lsb(copy.data(), copy.size(), 16);  // ASI6200: untouched
    CHECK(copy == d);
    zwo::shift_raw16_to_lsb(copy.data(), copy.size(), 12);
    CHECK_EQ(copy[0], 0x0FFF);
    CHECK_EQ(copy[1], 0x0123);
    CHECK_EQ(copy[2], 0x0001);
}

TEST_CASE("pixel_format_helpers") {
    CHECK_EQ(zwo::bytes_per_pixel(zwo::PixelFormat::RAW16), 2);
    CHECK_EQ(zwo::bytes_per_pixel(zwo::PixelFormat::RAW16_LSB), 2);
    CHECK_EQ(zwo::bytes_per_pixel(zwo::PixelFormat::RAW8), 1);
    CHECK_EQ(zwo::bytes_per_pixel(zwo::PixelFormat::RGB24), 3);
    CHECK_EQ(static_cast<int>(zwo::sdk_image_type(zwo::PixelFormat::RAW16_LSB)), static_cast<int>(ASI_IMG_RAW16));
}

