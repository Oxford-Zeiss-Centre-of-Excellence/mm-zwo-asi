# Micro-Manager GUI {#micro-manager-gui}

!!! summary "請先閱讀"
    *Devices → Hardware Configuration Wizard → Add* **ZWOASI → ZWOASI-Camera**。
    然後把 *Tools → Options → Sequence buffer size* 提高到 2048–4096 MB，並
    設定一個增益／偏置預設方案（preset）（gain 0 / offset 20）。

以下螢幕截圖使用[模擬 SDK（mock SDK）](../dev/mock-sdk.md)版本拍攝，所以
相機影像是測試圖案；用真實相機時步驟完全相同。

請先關閉所有其他使用相機的程式（ASIStudio、SharpCap、第二個
Micro-Manager、Python 程式）。同一時間只有一個程序可以開啟相機。

## 1. 啟動 Micro-Manager {#1-start-micro-manager}

選擇現有的設定檔，或選 *(none)* 在下一步建立新設定檔。

![Micro-Manager 啟動對話框及設定檔選擇器](../assets/img/mm-gui/01-startup.png)

## 2. 在 Hardware Configuration Wizard 中加入相機 {#2-add-the-camera-in-the-hardware-configuration-wizard}

*Devices → Hardware Configuration Wizard → Create new configuration → Next*。
在可用裝置清單中展開 **ZWOASI**，選取
**ZWOASI-Camera**，然後按 **Add…**。提示：在清單內點一下再輸入 `ZWOA`
即可跳到該處；可用的轉接器會排在「(unavailable)」之前。

![精靈第 2 步：已展開 ZWOASI 並選取 ZWOASI-Camera](../assets/img/mm-gui/02-wizard-add-zwoasi.png)

## 3. 選擇相機 {#3-choose-which-camera}

初始化前屬性（pre-initialisation property）**Camera** 會按編號及名稱列出已連接的相機，例如
`0: ZWO ASI6200MM Pro`。選擇一部並按 **OK**。

![初始化前對話框及 Camera 屬性](../assets/img/mm-gui/03-wizard-camera-picker.png)

## 4. 完成精靈 {#4-finish-the-wizard}

**ZWOASI-Camera** 已列出，狀態為 **OK**。按 **Next** 完成
餘下步驟，並儲存 `.cfg` 檔案。

![精靈中已安裝 ZWOASI-Camera，狀態 OK](../assets/img/mm-gui/04-wizard-installed.png)

## 5. 主視窗 {#5-main-window}

載入後，狀態列會顯示完整感光元件（sensor）尺寸：
**9576 × 6388 × 2 bytes, 16 bits**。

![載入設定後的 Micro-Manager 主視窗](../assets/img/mm-gui/05-main-window.png)

開始取數據之前：

- *Tools → Options*：把序列緩衝區設為至少 **2048 MB**
  （一幅 ASI6200 全幅影像為 122 MB）。
- 按[預設方案](presets.md)設定 **Gain** 及 **Offset**，例如 gain 0 /
  offset 20。偏置太低會把暗像素截斷（clip）為 0。

## 6. 單幀拍攝 {#6-snap}

**Snap** 會顯示一幀。下圖是模擬 SDK 的漸變測試圖案，縮放
12.5 %，並非真實影像。

![以模擬 SDK 單幀拍攝：漸變測試圖案](../assets/img/mm-gui/06-snap-mock.png)

## 7. Device Property Browser {#7-device-property-browser}

*Devices → Device Property Browser* 會列出每一項 `Camera-*` 屬性：

- *Gain*、*Offset* 及唯讀的 *Preset …* 數值：見[預設方案](presets.md)。
  *Preset Offset HighestDR* 是 ZWO 的建議值（10），在 gain 0 時會截斷；請用 20。
- *Cooler Switch*、*Target Temperature*、*Cooler warm-up on close (s)*、*Fan*：
  見[冷卻](cooling.md)。
- *Hardware Bin*、*High Speed Mode*、*Binning*、*PixelType*：見[相機屬性](properties.md)。

![Device Property Browser 及 Camera 屬性](../assets/img/mm-gui/07-property-browser.png)

## 設定檔 {#configuration-file}

一個最簡的 `.cfg`，並會在啟動時套用預設方案：

```
Device,Camera,ZWOASI,ZWOASI-Camera
Property,Camera,Camera,0: ZWO ASI6200MM Pro
Property,Core,Initialize,1
Property,Core,Camera,Camera
ConfigGroup,System,Startup,Camera,Gain,0
ConfigGroup,System,Startup,Camera,Offset,20
```

關閉 Micro-Manager（或卸載設定）會在回溫過程後
關掉冷卻器：見[冷卻](cooling.md)。

下一步：[pymmcore-plus](pymmcore-plus.md)
