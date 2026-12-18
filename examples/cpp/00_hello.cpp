// SPDX-License-Identifier: BSD-3-Clause
// C++ 00: open the first ZWO camera with zwo::Camera, snap one frame, print its size.
//
//     pixi run build && pixi run example cpp-00      (mock SDK, no camera)
// --8<-- [start:example]
#include "zwo/camera.hpp"

#include <cstdio>
#include <exception>

int main() try {
    if (zwo::camera_count() == 0) {
        std::puts("no ZWO camera found");
        return 1;
    }
    zwo::Camera cam(0);  // opens camera 0 and sets every mode explicitly (Rule 10)
    std::printf("%s, SDK %s\n", cam.info().Name, zwo::sdk_version().c_str());

    cam.set_exposure_us(10'000);                       // 10 ms
    const std::vector<std::uint8_t>& image = cam.snap();  // blocks until downloaded
    const zwo::Roi r = cam.roi();
    std::printf("image: %d x %d, %s, %zu bytes\n", r.width, r.height, zwo::to_string(cam.pixel_format()),
                image.size());
    return 0;  // ~Camera closes the camera
} catch (const std::exception& e) {
    std::fprintf(stderr, "error: %s\n", e.what());
    return 1;
}
// --8<-- [end:example]
