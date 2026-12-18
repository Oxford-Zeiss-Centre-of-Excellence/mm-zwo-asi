# 用戶指南 {#user-guide}

!!! summary "請先閱讀"
    - **Windows：** 執行 `pixi run install-driver`（或自行安裝 ZWO 的驅動程式），
      然後把 `mm-zwo-asi-<version>-di75-win-64.zip` 解壓到你的 Micro-Manager
      資料夾。裝置是 **ZWOASI → ZWOASI-Camera**。
    - **Linux / macOS：** 不需要驅動程式。Linux 需要 ZWO 的 udev 規則及
      `usbfs_memory_mb ≥ 200`；兩者都需要 libusb。
    - 進行序列擷取（sequence）前，把循環緩衝區（circular buffer）設為 2–4 GB。
    - 相機冷卻期間請保持 Micro-Manager 開啟：關閉它會關掉冷卻器。
    - 增益（gain）0 需要偏置（offset）≥ 20。
    - 最重要的五項相機要點：[相機要點](camera-facts.md)。

## 安裝 {#install}

| 作業系統 | 頁面 |
|---|---|
| Windows x64 | [在 Windows 安裝](install-windows.md) |
| Linux x64 | [在 Linux 安裝](install-linux.md) |
| macOS arm64（盡力支援，未以相機測試） | [在 macOS 安裝](install-macos.md) |

## 使用 {#use}

- [Micro-Manager GUI](micro-manager.md)：硬件設定精靈（wizard）、第一次單幀拍攝。
- [pymmcore-plus](pymmcore-plus.md)：Python、序列擷取、緩衝區大小。

## 參考 {#reference}

- [相機要點](camera-facts.md)：實測速度、合併像素（binning）、暗場（dark frame）、特殊行為。
- [屬性](properties.md)：轉接器提供的每一項屬性。
- [預設方案](presets.md)：ASI6200 的增益／偏置選擇。
- [冷卻](cooling.md)：目標溫度、功率、關閉時回溫。
- [疑難排解](troubleshooting.md)。
