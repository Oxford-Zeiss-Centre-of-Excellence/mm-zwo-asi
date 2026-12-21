# Micro-Manager GUI {#micro-manager-gui}

!!! summary "操作重點一覽"
    前往 *Devices → Hardware Configuration Wizard*，加入 **ZWOASI → ZWOASI-Camera**。
    接著到 *Tools → Options* 把 *Sequence buffer size* 調高至 **2048–4096 MB**，並套用建議的增益／偏置預設方案（**Gain = 0、Offset = 20**）。

以下螢幕截圖使用漸變測試圖案示範；連接實體相機時，操作步驟完全相同。

開始前，請先關閉其他正在使用相機的程式（如 ASIStudio、SharpCap、另一個 Micro-Manager 視窗或 Python 腳本），同一時間只有一個程式可以開啟相機。

## 1. 啟動 Micro-Manager {#1-start-micro-manager}

選擇現有的設定檔，或選 *(none)* 在下一步建立新的設定檔。

![Micro-Manager 啟動對話框及設定檔選擇器](../assets/img/mm-gui/01-startup.png)

## 2. 在 Hardware Configuration Wizard 中加入相機 {#2-add-the-camera-in-the-hardware-configuration-wizard}

前往 *Devices → Hardware Configuration Wizard → Create new configuration → Next*。
展開 **ZWOASI**，選取 **ZWOASI-Camera**，然後按 **Add…**。

*小提示：* 在清單內點一下並輸入 `ZWOA`，即可快速跳到該項目；可用的轉接器會排在「(unavailable)」之前。

![精靈第 2 步：已展開 ZWOASI 並選取 ZWOASI-Camera](../assets/img/mm-gui/02-wizard-add-zwoasi.png)

## 3. 選擇要開啟的相機 {#3-choose-which-camera}

啟動前設定 **Camera** 會列出已連接的相機編號與型號，例如 `0: ZWO ASI6200MM Pro`。選擇你的相機後按 **OK**。

![初始化前對話框及 Camera 屬性](../assets/img/mm-gui/03-wizard-camera-picker.png)

## 4. 完成精靈設定 {#4-finish-the-wizard}

確認 **ZWOASI-Camera** 的狀態顯示為 **OK**，按 **Next** 完成餘下步驟並儲存 `.cfg` 設定檔。

![精靈中已安裝 ZWOASI-Camera，狀態 OK](../assets/img/mm-gui/04-wizard-installed.png)

## 5. 主視窗 {#5-main-window}

載入設定後，狀態列會顯示完整感光元件（sensor）尺寸：
**9576 × 6388 × 2 bytes, 16 bits**。

![載入設定後的 Micro-Manager 主視窗](../assets/img/mm-gui/05-main-window.png)

開始拍攝前，請先確認兩項設定：

- 前往 *Tools → Options*，將序列緩衝區設為至少 **2048 MB**（ASI6200 全幅影像每幀約 122 MB）。
- 參考[預設方案](presets.md)設定 **Gain** 及 **Offset**（例如 Gain = 0、Offset = 20），避免偏置太低導致暗部像素截斷為 0。

## 6. 拍攝單張影像 {#6-snap-an-image}

按 **Snap** 即可拍攝一幀影像。下圖為縮放至 12.5 % 的漸變測試圖案示範。

![以模擬 SDK 單幀拍攝：漸變測試圖案](../assets/img/mm-gui/06-snap-mock.png)

## 7. Device Property Browser {#7-device-property-browser}

開啟 *Devices → Device Property Browser*，即可調整各項 `Camera-*` 屬性：

- **Gain**、**Offset** 及唯讀的 **Preset …** 建議值：見[預設方案](presets.md)。
  *（注意：`Preset Offset HighestDR` 顯示 ZWO 的預設值 10，在 Gain 0 時會出現截斷；請改用 **20**。）*
- **Cooler Switch**、**Target Temperature**、**Cooler warm-up on close (s)**、**Fan**：見[冷卻](cooling.md)。
- **Hardware Bin**、**High Speed Mode**、**Binning**、**PixelType**：見[相機屬性](properties.md)。

![Device Property Browser 及 Camera 屬性](../assets/img/mm-gui/07-property-browser.png)

## 最簡設定檔範例（.cfg） {#configuration-file}

以下是最簡 `.cfg` 範例，並會在啟動時自動套用建議的 Gain / Offset：

```
Device,Camera,ZWOASI,ZWOASI-Camera
Property,Camera,Camera,0: ZWO ASI6200MM Pro
Property,Core,Initialize,1
Property,Core,Camera,Camera
ConfigGroup,System,Startup,Camera,Gain,0
ConfigGroup,System,Startup,Camera,Offset,20
```

關閉 Micro-Manager（或卸載設定檔）時，轉接器會先逐步回溫，再關閉冷卻器；詳情見[冷卻](cooling.md)。

下一步：[pymmcore-plus](pymmcore-plus.md)
