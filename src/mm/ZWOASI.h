// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2023, ZWO Development Team
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// Micro-Manager device adapter "ZWOASI", device "ZWOASI-Camera".
//
// Derived from the official ZWO adapter (mmCoreAndDevices/DeviceAdapters/ZWO,
// MyASICam2.h/.cpp, BSD-3-Clause). The device and module names differ from the
// official adapter ("ZWO" / "MM_ASICam") so both can be installed side by side.
//
// All SDK access goes through zwo::Camera (src/core); this file only maps
// Micro-Manager concepts (properties, ROI, sequence acquisition) onto it.

#pragma once

#include "DeviceBase.h"
#include "zwo/camera.hpp"

#include <memory>
#include <string>
#include <vector>

extern const char* g_CameraDeviceName;  // "ZWOASI-Camera"

class ZwoAsiCamera : public CCameraBase<ZwoAsiCamera> {
public:
    ZwoAsiCamera();
    ~ZwoAsiCamera() override;

    // MM::Device
    int Initialize() override;
    int Shutdown() override;
    void GetName(char* name) const override;
    bool Busy() override { return false; }

    // MM::Camera
    int SnapImage() override;
    const unsigned char* GetImageBuffer() override;
    unsigned GetImageWidth() const override;
    unsigned GetImageHeight() const override;
    unsigned GetImageBytesPerPixel() const override;
    unsigned GetNumberOfComponents() const override;
    unsigned GetBitDepth() const override;
    long GetImageBufferSize() const override;
    double GetExposure() const override;
    void SetExposure(double exp_ms) override;
    int SetROI(unsigned x, unsigned y, unsigned xSize, unsigned ySize) override;
    int GetROI(unsigned& x, unsigned& y, unsigned& xSize, unsigned& ySize) override;
    int ClearROI() override;
    int GetBinning() const override;
    int SetBinning(int binSize) override;
    int IsExposureSequenceable(bool& seq) const override {
        seq = false;
        return DEVICE_OK;
    }
    int StartSequenceAcquisition(long numImages, double unused, bool stopOnOverflow) override;
    int StartSequenceAcquisition(double unused) override;
    int StopSequenceAcquisition() override;
    bool IsCapturing() override;

private:
    // property handlers
    int OnCameraSelect(MM::PropertyBase* p, MM::ActionType a);
    int OnBinning(MM::PropertyBase* p, MM::ActionType a);
    int OnPixelType(MM::PropertyBase* p, MM::ActionType a);
    int OnExposure(MM::PropertyBase* p, MM::ActionType a);
    int OnTemperature(MM::PropertyBase* p, MM::ActionType a);
    int OnFlip(MM::PropertyBase* p, MM::ActionType a);
    int OnTriggerMode(MM::PropertyBase* p, MM::ActionType a);
    int OnDroppedFrames(MM::PropertyBase* p, MM::ActionType a);

    // generic SDK-control properties (see kIntControls / kSwitchControls / kAutoControls)
    void CreateControlProperties();
    int IntControl(MM::PropertyBase* p, MM::ActionType a, ASI_CONTROL_TYPE type);
    int SwitchControl(MM::PropertyBase* p, MM::ActionType a, ASI_CONTROL_TYPE type);
    int AutoControl(MM::PropertyBase* p, MM::ActionType a, ASI_CONTROL_TYPE type);

    int InsertFrame(const zwo::FrameView& frame);
    void OnStreamFinished(int sdkCode);
    const unsigned char* ToMMLayout(const std::uint8_t* data, std::size_t bytes);
    int ApplyRoi(const zwo::Roi& requested);
    int Fail(const std::exception& e);
    std::string PixelTypeName(zwo::PixelFormat f) const;

    std::unique_ptr<zwo::Camera> cam_;
    int selectedIndex_ = -1;
    std::vector<std::string> cameraChoices_;
    bool initialized_ = false;
    long warmUpSeconds_ = 180;
    bool seqHardwareBin_ = false;  // readout mode of the running sequence (metadata)
    bool seqHighSpeed_ = false;  // "Cooler warm-up on close (s)"
    zwo::Roi roi_{};                       // last applied ROI (binned, unflipped)
    std::vector<unsigned char> rgbaBuffer_;  // RGB24 -> BGRA conversion
    std::vector<unsigned char> snapCopy_;    // what GetImageBuffer() returns
};
