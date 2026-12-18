# C++ 01：串流 {#c-01-stream}

!!! info "你會學到／需要"
    **你會學到：**影片模式（video mode）：經回呼（callback）串流 N 幀、乾淨地停止串流，以及串流途中有單幀拍攝（snap）時核心（core）會怎樣處理。
    **需要：**[00 Hello world](00-hello.md)。

## 範例 {#the-example}

```cpp title="examples/cpp/01_stream.cpp"
--8<-- "examples/cpp/01_stream.cpp:example"
```

## 執行 {#run-it}

```powershell
pixi run example cpp-01            # 20 frames
pixi run example cpp-01 -- 100     # 100 frames
```

在模擬 SDK（mock SDK）上的預期輸出（時間會有差異）：

```text
mode while streaming: video
frame 0 at 183 ms, 1024 x 1024
frame 5 at 443 ms, 1024 x 1024
frame 10 at 677 ms, 1024 x 1024
frame 15 at 918 ms, 1024 x 1024
20 frames in 1123 ms, SDK dropped 0, finish code 0, mode now: idle
snap during video: stream stopped after 8 frames, mode now: idle
```

模擬 SDK 以實時執行這個範例（`ZWO_MOCK_TIME_SCALE=1`），所以幀週期與
真實相機讀 1024 行時相同，約 50 ms。第一幀會遲到：感光元件（sensor）在
第一幀之前需要一次讀出
（[規則 3](../camera-rules.md#rule-3-video-wait)）。

## 逐步說明 {#step-by-step}

### 置中的感興趣區域 {#a-centre-roi}

```cpp
--8<-- "examples/cpp/01_stream.cpp:roi"
```

`Roi` 以合併後的像素為單位。`set_roi` 先套用合併像素（binning），把要求
向內對齊到 SDK 要求的倍數，寫入後傳回相機實際使用的值
（[規則 1](../camera-rules.md#rule-1-binning-first-align-read-back)）。
幀率隨讀出的行數而變
（[相機要點](../../user/camera-facts.md#speed)）。

### 經回呼取得 N 幀 {#n-frames-through-a-callback}

```cpp
--8<-- "examples/cpp/01_stream.cpp:stream"
```

- **`start_video(on_frame, max_frames, on_finished)`** 啟動
  `ASIStartVideoCapture` 及一條串流線程，然後立即返回。
- **`on_frame`** 在串流線程上為每一幀執行。`FrameView::data`
  只在呼叫期間有效：要保留的內容請自行複製。傳回 `false` 即結束
  串流。`index` 為幀的計數，`elapsed_ms` 為自開始起的時間，
  `sdk_dropped` 為自開始起的 `ASIGetDroppedFrames`。
- **`on_finished(code)`** 在 `ASIStopVideoCapture` 之後於串流線程上執行
  一次。正常結束時 `code` 為 `ASI_SUCCESS`（0），否則為令串流結束的
  SDK 錯誤。這裏它經條件變數喚醒主線程；互斥鎖（mutex）亦令之後讀取
  `last_ms` 及 `dropped` 是安全的。
- 串流結束後的 **`stop_video()`** 只會 join 已完成的線程。

### 串流期間單幀拍攝 {#a-snap-while-streaming}

```cpp
--8<-- "examples/cpp/01_stream.cpp:stop"
```

## 狀態機 {#the-state-machine}

`mode()` 為 `Idle`、`Snap` 或 `Video`，永遠不會同時處於兩種
（[規則 2](../camera-rules.md#rule-2-snap-and-video-never-overlap)）：

```mermaid
stateDiagram-v2
    Idle --> Snap: snap()
    Snap --> Idle: image downloaded
    Idle --> Video: start_video()
    Video --> Idle: max_frames reached, callback returns false, stop_video(), SDK error
    Video --> Snap: snap() stops the stream first
```

核心不讓兩個 SDK 操作重疊，而是這樣處理：

| 串流期間你呼叫 | 核心 |
|---|---|
| `snap()` | 停止串流，然後單幀拍攝（範例的最後一行） |
| `set_roi`, `set_pixel_format`, `set_control(ASI_HARDWARE_BIN / ASI_HIGH_SPEED_MODE, …)` | 停止串流，然後套用 |
| `set_exposure_us`、增益、偏置、冷卻器 | 在串流期間套用；下一次影片等待使用新的曝光 |
| 再次 `start_video` | 拋出 `zwo::UsageError` |
| 在 `on_frame` 內呼叫 `stop_video()` | 拋出 `zwo::UsageError`：請改為傳回 `false` |

在回呼中呼叫 `stop_video()` 會等待它自己所在的線程。
停止的做法永遠是：設定旗標，讓串流線程離開
`ASIGetVideoData`，再 join 它；`ASIStopVideoCapture` 由串流線程自己呼叫，
所以讀取進行中時永遠不會執行這個呼叫。
ctest 的 `rule2_*` 測試案例在模擬 SDK 上逐行檢查上表
（`ctest --preset win-mock -R rule2`）。

## 在真實相機上 {#on-the-real-camera}

```powershell
pixi run example cpp-01 --release
```

預期在 1024 行、RAW16 下約 20 fps，以及 `SDK dropped 0`。如有丟幀，
原因是 USB 或 CPU 負載（見[疑難排解](../../user/troubleshooting.md)）。

下一步：[02 加入一個屬性](02-add-property.md)
