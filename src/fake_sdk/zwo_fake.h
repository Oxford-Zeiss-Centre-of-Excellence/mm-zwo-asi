/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026, the mm-zwo-asi contributors
 *
 * Extra functions exported by the FAKE ASICamera2 library only. The real SDK
 * does not have them; tests use them (directly in C++, via ctypes in Python)
 * to check that the code under test obeyed the camera rules.
 */
#ifndef ZWO_FAKE_H
#define ZWO_FAKE_H

#if defined(_WIN32)
#  define ZWOFAKE_API __declspec(dllexport)
#else
#  define ZWOFAKE_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/** Always 1. Lets a test confirm it is talking to the fake. */
ZWOFAKE_API int ZWOFake_IsFake(void);

/** Forget all cameras and re-read the environment (ZWO_FAKE_FIXTURE,
 *  ZWO_FAKE_MODEL, ZWO_FAKE_NUM_CAMERAS, ZWO_FAKE_TIME_SCALE) on the next
 *  ASIGetNumOfConnectedCameras(). Only allowed when no camera is open;
 *  returns 0 on success, -1 otherwise. */
ZWOFAKE_API int ZWOFake_Reset(void);

/** Number of protocol violations seen on camera `id` since it was opened
 *  (mode mixing, ROI change while streaming, ASIStopVideoCapture during a
 *  pending ASIGetVideoData, ...). Correct client code keeps this at 0. */
ZWOFAKE_API int ZWOFake_ViolationCount(int id);

/** Text of the most recent violation ("" if none). Valid until the next call. */
ZWOFAKE_API const char* ZWOFake_LastViolation(int id);

/** The iWaitms argument of the most recent ASIGetVideoData call (-1 if none). */
ZWOFAKE_API int ZWOFake_LastVideoWaitMs(int id);

/** Simulated readout time per frame in ms (not time-scaled) for the current
 *  format, HardwareBin and HighSpeedMode, i.e. the period of a video stream
 *  with a short exposure. -1 for an unknown id. */
ZWOFAKE_API double ZWOFake_ReadoutMs(int id);

/** The synthetic pixel value (native bit depth, before MSB alignment) at
 *  binned sensor coordinate (sx, sy) of frame `frame` with the Offset control
 *  at `offset`. Formula: (offset * 16 + sx + 7 * sy + 13 * frame) mod 2^bit_depth. */
ZWOFAKE_API unsigned ZWOFake_PatternValue(int sx, int sy, unsigned long long frame, int offset,
                                          int bit_depth);

#ifdef __cplusplus
}
#endif

#endif /* ZWO_FAKE_H */
