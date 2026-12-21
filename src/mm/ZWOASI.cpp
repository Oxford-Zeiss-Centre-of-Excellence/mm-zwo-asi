// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2023, ZWO Development Team
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// See ZWOASI.h. Property names follow the official ZWO adapter where one
// exists, so existing Micro-Manager configurations translate directly.

#include "ZWOASI.h"

#include "CameraImageMetadata.h"
#include "ModuleInterface.h"

#include <algorithm>
#include <chrono>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <sstream>

const char* g_CameraDeviceName = "ZWOASI-Camera";

namespace {

// --- property names (official adapter names kept where they exist) ---------
const char* const kPropCamera = "Camera";
const char* const kPropCameraID = "CameraID";
const char* const kPropSdkVersion = "SDKVersion";
const char* const kPropUsbHost = "USB Host";
const char* const kPropBitDepth = "BitDepth";
const char* const kPropPixelSize = "PixelSize (um)";
const char* const kPropFlip = "Flip";
const char* const kPropTriggerMode = "TriggerMode";
const char* const kPropSerial = "SerialNumber";
const char* const kPropDropped = "DroppedFrames";
const char* const kPropUsbfs = "usbfs_memory_mb";
const char* const kPropHighSpeed = "High Speed Mode";
const char* const kPropWarmUp = "Cooler warm-up on close (s)";
const char* const kOn = "on";
const char* const kOff = "off";
const char* const kNoCamera = "no ASI camera connected";

// Integer controls: property name, SDK control, read-only?
struct IntControlDef {
    const char* name;
    ASI_CONTROL_TYPE type;
    bool readOnly;
};
const IntControlDef kIntControls[] = {
    {MM::g_Keyword_Gain, ASI_GAIN, false},
    {MM::g_Keyword_Offset, ASI_OFFSET, false},
    {"USBTraffic", ASI_BANDWIDTHOVERLOAD, false},
    {"Gamma", ASI_GAMMA, false},
    {"Target Temperature", ASI_TARGET_TEMP, false},
    {"Cooler Power Percentage", ASI_COOLER_POWER_PERC, true},
    {"White Balance Red", ASI_WB_R, false},
    {"White Balance Blue", ASI_WB_B, false},
    {"Fan", ASI_FAN_ADJUST, false},  // fan speed 0-255 (e.g. ASI6200MM Pro: FanSpeedAdjust)
    {"Power LED Brightness", ASI_PWRLED_BRIGNT, false},
};

// on/off controls
struct SwitchControlDef {
    const char* name;
    ASI_CONTROL_TYPE type;
};
const SwitchControlDef kSwitchControls[] = {
    {"Cooler Switch", ASI_COOLER_ON},
    {"Anti-dew Switch", ASI_ANTI_DEW_HEATER},
    {"Fan", ASI_FAN_ON},  // only if the camera has no ASI_FAN_ADJUST (see CreateControlProperties)
    {"High Speed Mode", ASI_HIGH_SPEED_MODE},
    {"Hardware Bin", ASI_HARDWARE_BIN},
};

// "auto" flags of controls
const SwitchControlDef kAutoControls[] = {
    {"USBTraffic Auto", ASI_BANDWIDTHOVERLOAD},
    {"Exp Auto", ASI_EXPOSURE},
    {"Gain Auto", ASI_GAIN},
    {"White Balance Auto", ASI_WB_B},
};

const char* const kFlipNames[] = {"none", "horz", "vert", "both"};  // ASI_FLIP_STATUS order

struct TriggerModeName {
    ASI_CAMERA_MODE mode;
    const char* name;
};
const TriggerModeName kTriggerModes[] = {
    {ASI_MODE_NORMAL, "internal"},
    {ASI_MODE_TRIG_SOFT_EDGE, "software edge"},
    {ASI_MODE_TRIG_RISE_EDGE, "rising edge"},
    {ASI_MODE_TRIG_FALL_EDGE, "falling edge"},
    {ASI_MODE_TRIG_SOFT_LEVEL, "software level"},
    {ASI_MODE_TRIG_HIGH_LEVEL, "high level"},
    {ASI_MODE_TRIG_LOW_LEVEL, "low level"},
};

// --- error codes -------------------------------------------------------------
// SDK errors map to kErrSdkBase + ASI_ERROR_CODE so the text is specific.
constexpr int kErrSdkBase = 10100;
constexpr int kErrUsage = 10099;

bool IsColorFormat(zwo::PixelFormat f) { return f == zwo::PixelFormat::RGB24; }

}  // namespace

// ============================================================================
// module interface
// ============================================================================

MODULE_API void InitializeModuleData() {
    RegisterDevice(g_CameraDeviceName, MM::CameraDevice, "ZWO ASI camera (portable adapter, zwo-asi-microscopy)");
    // TODO(EFW): the ZWO EFW filter wheel is out of scope for now; see
    // docs/dev/roadmap.md. It would be a second device "ZWOASI-EFW" here.
}

MODULE_API MM::Device* CreateDevice(const char* deviceName) {
    if (deviceName && std::strcmp(deviceName, g_CameraDeviceName) == 0) return new ZwoAsiCamera();
    return nullptr;
}

MODULE_API void DeleteDevice(MM::Device* pDevice) { delete pDevice; }

// ============================================================================
// construction / initialisation
// ============================================================================

ZwoAsiCamera::ZwoAsiCamera() {
    InitializeDefaultErrorMessages();
    for (int code = ASI_SUCCESS + 1; code < ASI_ERROR_END; ++code)
        SetErrorText(kErrSdkBase + code, (std::string("ZWO SDK error: ") + zwo::error_name(code)).c_str());
    SetErrorText(kErrUsage, "Invalid request for this camera");

    CreateStringProperty(MM::g_Keyword_Description, "ZWO ASI camera (zwo-asi-microscopy portable adapter)", true);

    // Pre-init property: which camera to open. Enumeration does not open anything.
    const int n = zwo::camera_count();
    for (int i = 0; i < n; ++i) {
        try {
            const ASI_CAMERA_INFO info = zwo::camera_info(i);
            cameraChoices_.push_back(std::to_string(i) + ": " + info.Name);
        } catch (const std::exception&) {
        }
    }
    const std::string def = cameraChoices_.empty() ? kNoCamera : cameraChoices_.front();
    selectedIndex_ = cameraChoices_.empty() ? -1 : 0;
    CreateStringProperty(kPropCamera, def.c_str(), false, new CPropertyAction(this, &ZwoAsiCamera::OnCameraSelect),
                         true);
    if (!cameraChoices_.empty()) SetAllowedValues(kPropCamera, cameraChoices_);
}

ZwoAsiCamera::~ZwoAsiCamera() { Shutdown(); }

void ZwoAsiCamera::GetName(char* name) const { CDeviceUtils::CopyLimitedString(name, g_CameraDeviceName); }

int ZwoAsiCamera::Fail(const std::exception& e) {
    LogMessage(std::string("ZWOASI: ") + e.what(), false);
    if (const auto* sdk = dynamic_cast<const zwo::SdkError*>(&e)) return kErrSdkBase + sdk->code();
    SetErrorText(kErrUsage, e.what());
    return kErrUsage;
}

int ZwoAsiCamera::Initialize() {
    if (initialized_) return DEVICE_OK;
    if (selectedIndex_ < 0) return DEVICE_NOT_CONNECTED;
    try {
        cam_ = std::make_unique<zwo::Camera>(selectedIndex_);
        roi_ = cam_->roi();
        const ASI_CAMERA_INFO& info = cam_->info();

        CreateStringProperty(MM::g_Keyword_CameraName, info.Name, true);
        CreateIntegerProperty(kPropCameraID, info.CameraID, true);
        CreateStringProperty(kPropSdkVersion, zwo::sdk_version().c_str(), true);
        CreateStringProperty(kPropUsbHost, info.IsUSB3Host ? "USB3" : "USB2", true);
        // Rule 4: the sensor's real ADC depth, from CameraInfo.BitDepth.
        CreateIntegerProperty(kPropBitDepth, cam_->sensor_bit_depth(), true);
        CreateFloatProperty(kPropPixelSize, info.PixelSize, true);

        // Binning
        CreateIntegerProperty(MM::g_Keyword_Binning, roi_.bin, false,
                              new CPropertyAction(this, &ZwoAsiCamera::OnBinning));
        std::vector<std::string> bins;
        for (int b : cam_->supported_bins()) bins.push_back(std::to_string(b));
        SetAllowedValues(MM::g_Keyword_Binning, bins);

        // PixelType
        CreateStringProperty(MM::g_Keyword_PixelType, PixelTypeName(cam_->pixel_format()).c_str(), false,
                             new CPropertyAction(this, &ZwoAsiCamera::OnPixelType));
        std::vector<std::string> types;
        for (auto f : cam_->supported_formats()) types.push_back(PixelTypeName(f));
        SetAllowedValues(MM::g_Keyword_PixelType, types);

        // Exposure (ms in MM, us in the SDK)
        CreateFloatProperty(MM::g_Keyword_Exposure, cam_->exposure_us() / 1000.0, false,
                            new CPropertyAction(this, &ZwoAsiCamera::OnExposure));
        if (const ASI_CONTROL_CAPS* c = cam_->caps(ASI_EXPOSURE))
            SetPropertyLimits(MM::g_Keyword_Exposure, c->MinValue / 1000.0, c->MaxValue / 1000.0);

        if (cam_->has_control(ASI_TEMPERATURE))
            CreateFloatProperty(MM::g_Keyword_CCDTemperature, cam_->temperature_c(), true,
                                new CPropertyAction(this, &ZwoAsiCamera::OnTemperature));

        if (cam_->has_control(ASI_FLIP)) {
            CreateStringProperty(kPropFlip, kFlipNames[0], false, new CPropertyAction(this, &ZwoAsiCamera::OnFlip));
            std::vector<std::string> flips(std::begin(kFlipNames), std::end(kFlipNames));
            SetAllowedValues(kPropFlip, flips);
        }

        CreateControlProperties();

        // Rule 5: TriggerMode offers more than "internal" only on trigger cameras.
        CreateStringProperty(kPropTriggerMode, "internal", false,
                             new CPropertyAction(this, &ZwoAsiCamera::OnTriggerMode));
        std::vector<std::string> modes;
        for (ASI_CAMERA_MODE m : cam_->supported_modes())
            for (const auto& t : kTriggerModes)
                if (t.mode == m) modes.push_back(t.name);
        if (modes.empty()) modes.push_back("internal");
        SetAllowedValues(kPropTriggerMode, modes);

        // Gain/offset presets reported by the SDK (read-only reference values)
        try {
            const zwo::GainOffsetPresets p = cam_->gain_offset_presets();
            CreateIntegerProperty("Preset Gain LowestRN", p.gain_lowest_rn, true);
            CreateIntegerProperty("Preset Offset LowestRN", p.offset_lowest_rn, true);
            CreateIntegerProperty("Preset Offset HighestDR", p.offset_highest_dr, true);
            // No "UnityGain" preset: on the ASI6200 e-/ADU is 0.078 even at
            // gain 0, so unity gain is unreachable (docs/user/presets.md).
        } catch (const zwo::SdkError&) {
            // not all cameras implement ASIGetGainOffset
        }

        // --8<-- [start:lesson02]
        // Read-only, and only if the camera has a serial number. Never fail
        // the whole initialisation over it.
        try {
            if (const auto serial = cam_->serial_number()) CreateStringProperty(kPropSerial, serial->c_str(), true);
        } catch (const zwo::SdkError& e) {
            LogMessage(std::string("no SerialNumber property: ") + e.what(), true);
        }
        // --8<-- [end:lesson02]

        CreateIntegerProperty(kPropDropped, 0, true, new CPropertyAction(this, &ZwoAsiCamera::OnDroppedFrames));

        // ASICloseCamera switches the TEC off; Shutdown() warms up first.
        if (cam_->has_control(ASI_COOLER_ON)) {
            CreateIntegerProperty(kPropWarmUp, warmUpSeconds_, false,
                                  new MM::ActionLambda([this](MM::PropertyBase* p, MM::ActionType a) {
                                      if (a == MM::AfterSet) p->Get(warmUpSeconds_);
                                      else if (a == MM::BeforeGet) p->Set(warmUpSeconds_);
                                      return DEVICE_OK;
                                  }));
            SetPropertyLimits(kPropWarmUp, 0, 1800);
        }

        // Rule 6: Linux needs usbfs_memory_mb >= 200 for large frames.
        if (auto mb = zwo::usbfs_memory_mb()) {
            CreateIntegerProperty(kPropUsbfs, *mb, true);
            if (*mb < zwo::kRecommendedUsbfsMemoryMb) {
                std::ostringstream s;
                s << "WARNING: /sys/module/usbcore/parameters/usbfs_memory_mb is " << *mb << " MB; ZWO cameras need >= "
                  << zwo::kRecommendedUsbfsMemoryMb
                  << " MB or large frames will time out / drop. See docs/user/install-linux.md.";
                LogMessage(s.str(), false);
            }
        }
    } catch (const std::exception& e) {
        cam_.reset();
        return Fail(e);
    }

    const int ret = UpdateStatus();
    if (ret != DEVICE_OK) return ret;
    initialized_ = true;
    return DEVICE_OK;
}

void ZwoAsiCamera::CreateControlProperties() {
    for (const auto& d : kIntControls) {
        const ASI_CONTROL_CAPS* c = cam_->caps(d.type);
        if (!c) continue;
        const ASI_CONTROL_TYPE type = d.type;
        CreateIntegerProperty(d.name, c->DefaultValue, d.readOnly || !c->IsWritable,
                              new MM::ActionLambda([this, type](MM::PropertyBase* p, MM::ActionType a) {
                                  return IntControl(p, a, type);
                              }));
        if (!d.readOnly && c->IsWritable) SetPropertyLimits(d.name, c->MinValue, c->MaxValue);
    }
    std::vector<std::string> onOff{kOff, kOn};
    for (const auto& d : kSwitchControls) {
        const ASI_CONTROL_CAPS* c = cam_->caps(d.type);
        if (!c || !c->IsWritable) continue;
        if (d.type == ASI_FAN_ON && cam_->has_control(ASI_FAN_ADJUST)) continue;  // "Fan" is the speed then
        const ASI_CONTROL_TYPE type = d.type;
        CreateStringProperty(d.name, kOff, false,
                             new MM::ActionLambda([this, type](MM::PropertyBase* p, MM::ActionType a) {
                                 return SwitchControl(p, a, type);
                             }));
        SetAllowedValues(d.name, onOff);
    }
    for (const auto& d : kAutoControls) {
        const ASI_CONTROL_CAPS* c = cam_->caps(d.type);
        if (!c || !c->IsAutoSupported) continue;
        const ASI_CONTROL_TYPE type = d.type;
        CreateStringProperty(d.name, kOff, false,
                             new MM::ActionLambda([this, type](MM::PropertyBase* p, MM::ActionType a) {
                                 return AutoControl(p, a, type);
                             }));
        SetAllowedValues(d.name, onOff);
    }
}

int ZwoAsiCamera::Shutdown() {
    // ASICloseCamera switches the cooler off and the sensor then warms up
    // abruptly (measured: 1.6 C -> 40.7 C soak). Ramp the target up first,
    // bounded by "Cooler warm-up on close (s)" (0 = switch off at once).
    if (cam_) {
        try {
            if (IsCapturing()) cam_->stop_video();
            zwo::WarmUpOptions o;
            o.max_total = std::chrono::seconds(std::max(0L, warmUpSeconds_));
            const bool idle = cam_->warm_up_and_cooler_off(o, [this](double target, double temp, int power) {
                std::ostringstream s;
                s << "cooler warm-up: target " << target << " C, sensor " << temp << " C, power " << power << " %";
                LogMessage(s.str(), true);
            });
            if (!idle) LogMessage("cooler warm-up: time limit reached, switching the cooler off", false);
        } catch (const std::exception& e) {
            LogMessage(std::string("cooler warm-up failed: ") + e.what(), false);
        }
    }
    // zwo::Camera's destructor stops the stream (joining its thread) and
    // closes the camera.
    cam_.reset();
    initialized_ = false;
    return DEVICE_OK;
}

// ============================================================================
// snap
// ============================================================================

int ZwoAsiCamera::SnapImage() {
    if (!cam_) return DEVICE_NOT_CONNECTED;
    try {
        const auto& buf = cam_->snap();  // Rule 2: stops video first if needed
        roi_ = cam_->roi();
        const unsigned char* mm = ToMMLayout(buf.data(), buf.size());
        snapCopy_.assign(mm, mm + GetImageBufferSize());
        return DEVICE_OK;
    } catch (const std::exception& e) {
        Fail(e);
        return DEVICE_SNAP_IMAGE_FAILED;
    }
}

const unsigned char* ZwoAsiCamera::ToMMLayout(const std::uint8_t* data, std::size_t bytes) {
    if (!IsColorFormat(cam_->pixel_format())) return data;
    // SDK RGB24 is B,G,R per pixel; MM wants BGRA (4 bytes).
    const std::size_t pixels = bytes / 3;
    rgbaBuffer_.resize(pixels * 4);
    for (std::size_t i = 0; i < pixels; ++i) {
        rgbaBuffer_[4 * i + 0] = data[3 * i + 0];
        rgbaBuffer_[4 * i + 1] = data[3 * i + 1];
        rgbaBuffer_[4 * i + 2] = data[3 * i + 2];
        rgbaBuffer_[4 * i + 3] = 0;
    }
    return rgbaBuffer_.data();
}

const unsigned char* ZwoAsiCamera::GetImageBuffer() { return snapCopy_.empty() ? nullptr : snapCopy_.data(); }

unsigned ZwoAsiCamera::GetImageWidth() const { return static_cast<unsigned>(roi_.width); }
unsigned ZwoAsiCamera::GetImageHeight() const { return static_cast<unsigned>(roi_.height); }

unsigned ZwoAsiCamera::GetImageBytesPerPixel() const {
    if (!cam_) return 1;
    return IsColorFormat(cam_->pixel_format()) ? 4u : static_cast<unsigned>(cam_->output_bytes_per_pixel());
}

unsigned ZwoAsiCamera::GetNumberOfComponents() const {
    return (cam_ && IsColorFormat(cam_->pixel_format())) ? 4u : 1u;
}

unsigned ZwoAsiCamera::GetBitDepth() const {
    // Rule 4: 16 for RAW16 (incl. native 16-bit ASI6200), BitDepth for RAWnn.
    return cam_ ? static_cast<unsigned>(cam_->output_bit_depth()) : 16u;
}

long ZwoAsiCamera::GetImageBufferSize() const {
    return static_cast<long>(GetImageWidth()) * static_cast<long>(GetImageHeight()) *
           static_cast<long>(GetImageBytesPerPixel());
}

// ============================================================================
// exposure
// ============================================================================

double ZwoAsiCamera::GetExposure() const {
    if (!cam_) return 0.0;
    try {
        return cam_->exposure_us() / 1000.0;
    } catch (const std::exception&) {
        return 0.0;
    }
}

void ZwoAsiCamera::SetExposure(double exp_ms) {
    // Talk to the camera directly: going through SetProperty() would format
    // the value with CDeviceUtils::ConvertToString(double), i.e. 2 decimals,
    // and lose microsecond precision (the official adapter truncated to ms).
    if (!cam_) return;
    try {
        cam_->set_exposure_us(static_cast<long>(std::llround(exp_ms * 1000.0)));  // Rule 3: core recomputes the video wait
        const double applied = cam_->exposure_us() / 1000.0;
        char buf[64];
        std::snprintf(buf, sizeof(buf), "%.3f", applied);
        OnPropertyChanged(MM::g_Keyword_Exposure, buf);
        GetCoreCallback()->OnExposureChanged(this, applied);
    } catch (const std::exception& e) {
        Fail(e);
    }
}

int ZwoAsiCamera::OnExposure(MM::PropertyBase* p, MM::ActionType a) {
    if (!cam_) return DEVICE_OK;
    try {
        if (a == MM::AfterSet) {
            double ms = 0;
            p->Get(ms);
            cam_->set_exposure_us(static_cast<long>(std::llround(ms * 1000.0)));  // Rule 3: core recomputes the video wait
            const double applied = cam_->exposure_us() / 1000.0;
            p->Set(applied);
            GetCoreCallback()->OnExposureChanged(this, applied);
        } else if (a == MM::BeforeGet) {
            p->Set(cam_->exposure_us() / 1000.0);
        }
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

// ============================================================================
// ROI and binning (Rule 1)
// ============================================================================

int ZwoAsiCamera::ApplyRoi(const zwo::Roi& requested) {
    if (IsCapturing()) return DEVICE_CAMERA_BUSY_ACQUIRING;
    try {
        roi_ = cam_->set_roi(requested);
        snapCopy_.clear();
        return DEVICE_OK;
    } catch (const std::exception& e) {
        return Fail(e);
    }
}

namespace {
int CurrentFlip(const zwo::Camera& cam) {
    return cam.has_control(ASI_FLIP) ? static_cast<int>(cam.get_control(ASI_FLIP)) : ASI_FLIP_NONE;
}
}  // namespace

int ZwoAsiCamera::SetROI(unsigned x, unsigned y, unsigned xSize, unsigned ySize) {
    if (!cam_) return DEVICE_NOT_CONNECTED;
    if (xSize == 0 || ySize == 0) return ClearROI();
    try {
        // MM gives coordinates in the (possibly flipped) image it displays.
        zwo::Roi r{static_cast<int>(x), static_cast<int>(y), static_cast<int>(xSize), static_cast<int>(ySize),
                   roi_.bin};
        r = zwo::unflip_roi(r, CurrentFlip(*cam_), cam_->info().MaxWidth, cam_->info().MaxHeight);
        return ApplyRoi(r);
    } catch (const std::exception& e) {
        return Fail(e);
    }
}

int ZwoAsiCamera::GetROI(unsigned& x, unsigned& y, unsigned& xSize, unsigned& ySize) {
    if (!cam_) return DEVICE_NOT_CONNECTED;
    try {
        const zwo::Roi shown =
            zwo::unflip_roi(cam_->roi(), CurrentFlip(*cam_), cam_->info().MaxWidth, cam_->info().MaxHeight);
        x = static_cast<unsigned>(shown.x);
        y = static_cast<unsigned>(shown.y);
        xSize = static_cast<unsigned>(shown.width);
        ySize = static_cast<unsigned>(shown.height);
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::ClearROI() {
    if (!cam_) return DEVICE_NOT_CONNECTED;
    return ApplyRoi(zwo::Roi{0, 0, 0, 0, roi_.bin});
}

int ZwoAsiCamera::GetBinning() const { return roi_.bin; }

int ZwoAsiCamera::SetBinning(int binSize) {
    return SetProperty(MM::g_Keyword_Binning, CDeviceUtils::ConvertToString(binSize));
}

int ZwoAsiCamera::OnBinning(MM::PropertyBase* p, MM::ActionType a) {
    if (!cam_) return DEVICE_OK;
    if (a == MM::AfterSet) {
        long newBin = 1;
        p->Get(newBin);
        // Rule 1: binning first. A bin change resets to the full frame at the
        // new binning (the legal grid is different); the client then sets
        // its ROI in the new binned coordinates. The official adapter instead
        // rescales the old ROI, which accumulates rounding loss
        // (ASI6200: bin 4 -> bin 1 gave width 9568 instead of 9576).
        const int ret = ApplyRoi(zwo::Roi{0, 0, 0, 0, static_cast<int>(newBin)});
        if (ret != DEVICE_OK) return ret;
        p->Set(static_cast<long>(roi_.bin));
    } else if (a == MM::BeforeGet) {
        p->Set(static_cast<long>(roi_.bin));
    }
    return DEVICE_OK;
}

// ============================================================================
// pixel type (Rule 4)
// ============================================================================

std::string ZwoAsiCamera::PixelTypeName(zwo::PixelFormat f) const {
    if (f == zwo::PixelFormat::RAW16_LSB && cam_)
        return "RAW" + std::to_string(cam_->sensor_bit_depth());  // e.g. RAW12 on a 12-bit sensor
    return zwo::to_string(f);
}

int ZwoAsiCamera::OnPixelType(MM::PropertyBase* p, MM::ActionType a) {
    if (!cam_) return DEVICE_OK;
    if (a == MM::AfterSet) {
        if (IsCapturing()) return DEVICE_CAMERA_BUSY_ACQUIRING;
        std::string v;
        p->Get(v);
        try {
            for (auto f : cam_->supported_formats())
                if (PixelTypeName(f) == v) {
                    cam_->set_pixel_format(f);  // Rule 8: RAW16 switches High Speed Mode off
                    roi_ = cam_->roi();
                    snapCopy_.clear();
                    if (HasProperty(kPropHighSpeed))
                        OnPropertyChanged(kPropHighSpeed, cam_->get_control(ASI_HIGH_SPEED_MODE) ? kOn : kOff);
                    return DEVICE_OK;
                }
        } catch (const std::exception& e) {
            return Fail(e);
        }
        return DEVICE_INVALID_PROPERTY_VALUE;
    }
    if (a == MM::BeforeGet) p->Set(PixelTypeName(cam_->pixel_format()).c_str());
    return DEVICE_OK;
}

// ============================================================================
// other handlers
// ============================================================================

int ZwoAsiCamera::OnCameraSelect(MM::PropertyBase* p, MM::ActionType a) {
    if (a == MM::AfterSet) {
        if (initialized_) return DEVICE_OK;  // pre-init only
        std::string v;
        p->Get(v);
        auto it = std::find(cameraChoices_.begin(), cameraChoices_.end(), v);
        selectedIndex_ = it == cameraChoices_.end() ? -1 : static_cast<int>(it - cameraChoices_.begin());
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::OnTemperature(MM::PropertyBase* p, MM::ActionType a) {
    if (a == MM::BeforeGet && cam_) {
        try {
            p->Set(cam_->temperature_c());
        } catch (const std::exception& e) {
            return Fail(e);
        }
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::OnFlip(MM::PropertyBase* p, MM::ActionType a) {
    if (!cam_) return DEVICE_OK;
    try {
        if (a == MM::AfterSet) {
            std::string v;
            p->Get(v);
            for (long i = 0; i < 4; ++i)
                if (v == kFlipNames[i]) cam_->set_control(ASI_FLIP, i);
        } else if (a == MM::BeforeGet) {
            const long f = cam_->get_control(ASI_FLIP);
            p->Set(kFlipNames[std::clamp(f, 0L, 3L)]);
        }
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::OnTriggerMode(MM::PropertyBase* p, MM::ActionType a) {
    if (!cam_) return DEVICE_OK;
    try {
        if (a == MM::AfterSet) {
            if (IsCapturing()) return DEVICE_CAMERA_BUSY_ACQUIRING;
            std::string v;
            p->Get(v);
            for (const auto& t : kTriggerModes)
                if (v == t.name) {
                    cam_->set_camera_mode(t.mode);
                    return DEVICE_OK;
                }
            return DEVICE_INVALID_PROPERTY_VALUE;
        }
        if (a == MM::BeforeGet) {
            const ASI_CAMERA_MODE m = cam_->camera_mode();
            for (const auto& t : kTriggerModes)
                if (t.mode == m) p->Set(t.name);
        }
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::OnDroppedFrames(MM::PropertyBase* p, MM::ActionType a) {
    if (a == MM::BeforeGet && cam_) {
        try {
            p->Set(static_cast<long>(cam_->dropped_frames()));
        } catch (const std::exception&) {
            p->Set(0L);
        }
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::IntControl(MM::PropertyBase* p, MM::ActionType a, ASI_CONTROL_TYPE type) {
    if (!cam_) return DEVICE_OK;
    try {
        if (a == MM::AfterSet) {
            long v = 0;
            p->Get(v);
            bool isAuto = false;
            cam_->get_control(type, &isAuto);
            cam_->set_control(type, v, isAuto);
        } else if (a == MM::BeforeGet) {
            p->Set(cam_->get_control(type));
        }
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::SwitchControl(MM::PropertyBase* p, MM::ActionType a, ASI_CONTROL_TYPE type) {
    if (!cam_) return DEVICE_OK;
    try {
        if (a == MM::AfterSet) {
            if ((type == ASI_HARDWARE_BIN || type == ASI_HIGH_SPEED_MODE) && IsCapturing())
                return DEVICE_CAMERA_BUSY_ACQUIRING;
            std::string v;
            p->Get(v);
            cam_->set_control(type, v == kOn ? 1 : 0);
            if (type == ASI_HARDWARE_BIN) {
                // Rule 9: hardware bin can narrow the ROI (ASI6200 bin 3: 3176 wide)
                roi_ = cam_->roi();
                snapCopy_.clear();
            }
        } else if (a == MM::BeforeGet) {
            p->Set(cam_->get_control(type) ? kOn : kOff);
        }
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::AutoControl(MM::PropertyBase* p, MM::ActionType a, ASI_CONTROL_TYPE type) {
    if (!cam_) return DEVICE_OK;
    try {
        bool isAuto = false;
        const long value = cam_->get_control(type, &isAuto);
        if (a == MM::AfterSet) {
            std::string v;
            p->Get(v);
            cam_->set_control(type, value, v == kOn);
        } else if (a == MM::BeforeGet) {
            p->Set(isAuto ? kOn : kOff);
        }
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

// ============================================================================
// sequence acquisition (Rule 2: video mode, thread owned by zwo::Camera)
// ============================================================================

int ZwoAsiCamera::StartSequenceAcquisition(double /*unused*/) {
    return StartSequenceAcquisition(LONG_MAX, 0.0, false);
}

int ZwoAsiCamera::StartSequenceAcquisition(long numImages, double /*unused*/, bool /*stopOnOverflow*/) {
    if (!cam_) return DEVICE_NOT_CONNECTED;
    if (IsCapturing()) return DEVICE_CAMERA_BUSY_ACQUIRING;
    const int ret = GetCoreCallback()->PrepareForAcq(this);
    if (ret != DEVICE_OK) return ret;
    try {
        roi_ = cam_->roi();
        seqHardwareBin_ = cam_->has_control(ASI_HARDWARE_BIN) && cam_->get_control(ASI_HARDWARE_BIN) != 0;
        seqHighSpeed_ = cam_->has_control(ASI_HIGH_SPEED_MODE) && cam_->get_control(ASI_HIGH_SPEED_MODE) != 0;
        const long maxFrames = (numImages <= 0 || numImages == LONG_MAX) ? 0 : numImages;
        cam_->start_video([this](const zwo::FrameView& f) { return InsertFrame(f) == DEVICE_OK; }, maxFrames,
                          [this](int code) { OnStreamFinished(code); });
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

int ZwoAsiCamera::InsertFrame(const zwo::FrameView& f) {
    char label[MM::MaxStrLength];
    GetLabel(label);
    MM::CameraImageMetadata md;
    md.AddTag(MM::g_Keyword_Metadata_CameraLabel, label);
    md.AddTag(MM::g_Keyword_Binning, std::to_string(roi_.bin).c_str());
    md.AddTag(MM::g_Keyword_Metadata_ImageNumber, std::to_string(f.index).c_str());
    md.AddTag("ZWOASI-FrameIndex", std::to_string(f.index).c_str());
    // SDK-reported drops since the start of this sequence: count them, don't
    // guess from arrival-time gaps.
    md.AddTag("ZWOASI-SDKDroppedFrames", std::to_string(f.sdk_dropped).c_str());
    md.AddTag("ZWOASI-ElapsedMs", std::to_string(f.elapsed_ms).c_str());
    // The readout mode is explicit and recorded (the official adapter changes
    // hardware-bin/speed settings at bin 4 on its own).
    md.AddTag("ZWOASI-HardwareBin", seqHardwareBin_ ? "1" : "0");
    md.AddTag("ZWOASI-HighSpeedMode", seqHighSpeed_ ? "1" : "0");
    md.AddTag("ZWOASI-PixelType", PixelTypeName(cam_->pixel_format()).c_str());
    const unsigned char* data = ToMMLayout(f.data, f.size_bytes);
    // Any error (incl. buffer overflow) ends the acquisition, as MMDevice requires.
    return GetCoreCallback()->InsertImage(this, data, static_cast<unsigned>(f.width), static_cast<unsigned>(f.height),
                                          GetImageBytesPerPixel(), GetNumberOfComponents(), md.Serialize());
}

void ZwoAsiCamera::OnStreamFinished(int sdkCode) {
    if (sdkCode != ASI_SUCCESS)
        LogMessage(std::string("ZWOASI: video stream ended with ") + zwo::error_name(sdkCode), false);
    if (GetCoreCallback()) GetCoreCallback()->AcqFinished(this, sdkCode == ASI_SUCCESS ? DEVICE_OK : DEVICE_ERR);
}

int ZwoAsiCamera::StopSequenceAcquisition() {
    if (!cam_) return DEVICE_OK;
    try {
        cam_->stop_video();  // joins the thread, then ASIStopVideoCapture
    } catch (const std::exception& e) {
        return Fail(e);
    }
    return DEVICE_OK;
}

bool ZwoAsiCamera::IsCapturing() { return cam_ && cam_->is_streaming(); }
