// SPDX-License-Identifier: BSD-3-Clause
// C++ 01: video mode. Stream N frames through a callback, then a run stopped
// from the main thread, and what the core refuses while streaming.
//
//     pixi run build && pixi run example cpp-01 [-- N]   (mock SDK, no camera)
// --8<-- [start:example]
#include "zwo/camera.hpp"

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <mutex>
#include <thread>

namespace {
const char* mode_name(zwo::Mode m) {
    return m == zwo::Mode::Idle ? "idle" : m == zwo::Mode::Snap ? "snap" : "video";
}
}  // namespace

int main(int argc, char** argv) try {
    const long n = argc > 1 ? std::atol(argv[1]) : 20;
    zwo::Camera cam(0);
    cam.set_exposure_us(10'000);
    // --8<-- [start:roi]
    const zwo::Roi full = cam.roi();  // centre 1024 x 1024: fewer rows, higher frame rate
    cam.set_roi({(full.width - 1024) / 2, (full.height - 1024) / 2, 1024, 1024, 1});
    // --8<-- [end:roi]

    // --8<-- [start:stream]
    std::mutex m;
    std::condition_variable cv;
    bool finished = false;
    int finish_code = 0;
    double last_ms = 0;
    int dropped = 0;
    cam.start_video(
        [&](const zwo::FrameView& f) {  // runs on the stream thread; f.data is valid only here
            if (f.index % 5 == 0)
                std::printf("frame %llu at %.0f ms, %d x %d\n", static_cast<unsigned long long>(f.index),
                            f.elapsed_ms, f.width, f.height);
            last_ms = f.elapsed_ms;
            dropped = f.sdk_dropped;
            return true;  // false would end the stream
        },
        n,  // stop by itself after n frames
        [&](int code) {  // once, from the stream thread, after ASIStopVideoCapture
            std::lock_guard<std::mutex> lock(m);
            finished = true;
            finish_code = code;
            cv.notify_one();
        });
    std::printf("mode while streaming: %s\n", mode_name(cam.mode()));
    {
        std::unique_lock<std::mutex> lock(m);
        cv.wait(lock, [&] { return finished; });
    }
    cam.stop_video();  // joins the finished thread
    std::printf("%ld frames in %.0f ms, SDK dropped %d, finish code %d, mode now: %s\n", n, last_ms, dropped,
                finish_code, mode_name(cam.mode()));
    // --8<-- [end:stream]

    // --8<-- [start:stop]
    std::atomic<long> frames{0};
    cam.start_video([&](const zwo::FrameView&) { ++frames; return true; });  // until stopped
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
    cam.snap();  // Rule 2: a snap while streaming stops the stream first
    std::printf("snap during video: stream stopped after %ld frames, mode now: %s\n", frames.load(),
                mode_name(cam.mode()));
    // --8<-- [end:stop]
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr, "error: %s\n", e.what());
    return 1;
}
// --8<-- [end:example]
