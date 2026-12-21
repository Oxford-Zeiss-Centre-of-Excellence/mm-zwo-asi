/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026, the zwo-asi-microscopy contributors
 *
 * Extra functions exported by the MOCK ASICamera2 library only. The real SDK
 * does not have them; tests use them (directly in C++, via ctypes in Python)
 * to check that the code under test obeyed the camera rules.
 */
#ifndef ZWO_MOCK_H
#define ZWO_MOCK_H

#if defined(_WIN32)
#  define ZWOMOCK_API __declspec(dllexport)
#else
#  define ZWOMOCK_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/** Always 1. Lets a test confirm it is talking to the mock. */
ZWOMOCK_API int ZWOMock_IsMock(void);

/** Forget all cameras and re-read the environment (ZWO_MOCK_FIXTURE,
 *  ZWO_MOCK_MODEL, ZWO_MOCK_NUM_CAMERAS, ZWO_MOCK_TIME_SCALE) on the next
 *  ASIGetNumOfConnectedCameras(). Only allowed when no camera is open;
 *  returns 0 on success, -1 otherwise. */
ZWOMOCK_API int ZWOMock_Reset(void);

/** Number of protocol violations seen on camera `id` since it was opened
 *  (mode mixing, ROI change while streaming, ASIStopVideoCapture during a
 *  pending ASIGetVideoData, ...). Correct client code keeps this at 0. */
ZWOMOCK_API int ZWOMock_ViolationCount(int id);

/** Text of the most recent violation ("" if none). Valid until the next call. */
ZWOMOCK_API const char* ZWOMock_LastViolation(int id);

/** The iWaitms argument of the most recent ASIGetVideoData call (-1 if none). */
ZWOMOCK_API int ZWOMock_LastVideoWaitMs(int id);

/** Simulated readout time per frame in ms (not time-scaled) for the current
 *  format, HardwareBin and HighSpeedMode, i.e. the period of a video stream
 *  with a short exposure. -1 for an unknown id. */
ZWOMOCK_API double ZWOMock_ReadoutMs(int id);

/** Set what ASIGetSerialNumber reports for camera `id`: 16 hex digits, or
 *  NULL for a camera without a serial number (ASI_ERROR_GENERAL_ERROR). Any
 *  other string reads as 16 zeros. Returns 0, or -1 for an unknown id. */
ZWOMOCK_API int ZWOMock_SetSerial(int id, const char* hex);

/** The synthetic pixel value (native bit depth, before MSB alignment) at
 *  binned sensor coordinate (sx, sy) of frame `frame` with the Offset control
 *  at `offset`. Formula: (offset * 16 + sx + 7 * sy + 13 * frame) mod 2^bit_depth. */
ZWOMOCK_API unsigned ZWOMock_PatternValue(int sx, int sy, unsigned long long frame, int offset,
                                          int bit_depth);

#ifdef __cplusplus
}
#endif

#endif /* ZWO_MOCK_H */
