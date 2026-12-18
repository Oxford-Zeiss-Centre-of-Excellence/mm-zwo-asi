# C++ 00：Hello world {#c-00-hello-world}

!!! info "你會學到／需要"
    **你會學到：**用 `zwo::Camera` 編譯一個程式，開啟相機，單幀拍攝（snap）一幀並印出其大小。
    **需要：**已完成[由此開始](../index.md)：`pixi run ci` 已把所有內容編譯到 `build/<os>-mock`。

## 範例 {#the-example}

```cpp title="examples/cpp/00_hello.cpp"
--8<-- "examples/cpp/00_hello.cpp:example"
```

## 執行 {#run-it}

```powershell
pixi run build
pixi run example cpp-00
```

在模擬 SDK（mock SDK）上的預期輸出：

```text
ZWO ASI6200MM Pro, SDK 1, 42, 0, 0 (mock)
image: 9576 x 6388, RAW16, 122342976 bytes
```

122 342 976 bytes 即 9576 × 6388 像素 × 2 bytes：一幀完整的 RAW16 全幅。

## 逐步說明 {#step-by-step}

1. **`zwo::camera_count()`** 列出相機，但不會開啟任何一部。
2. **`zwo::Camera cam(0)`** 開啟相機 0，讀取其控制項，並明確設定每一個
   模式（[規則 10](../camera-rules.md#rule-10-set-everything-on-open)）：
   在 ASI6200 上為 RAW16、合併像素（binning）1、全幅、增益 0 / 偏置 20。
   上一次工作階段留下的任何狀態都不予信任。
3. **`set_exposure_us`** 以微秒為單位，與 SDK 相同（Micro-Manager
   用毫秒；由轉接器換算）。
4. **`snap()`** 執行 `ASIStartExposure`，輪詢 `ASIGetExpStatus`，然後
   `ASIGetDataAfterExp`。它會阻塞，並傳回一個內部緩衝區的參照，該參照在
   下一次單幀拍攝或格式改變之前一直有效。
5. **`roi()`** 從 SDK 讀回幾何資料；`to_string(pixel_format())`
   給出輸出格式的名稱。
6. **`~Camera`** 關閉相機。錯誤以例外表示：`zwo::SdkError`
   （某個 SDK 呼叫失敗，`code()` 為 `ASI_ERROR_CODE`）或
   `zwo::UsageError`（這部相機無法執行的要求）。

## 如何編譯 {#how-it-is-built}

`examples/cpp/CMakeLists.txt` 為每一課建立一個執行檔：

```cmake
add_executable(00_hello 00_hello.cpp)
target_link_libraries(00_hello PRIVATE zwo::core)
```

`zwo::core` 帶來 include 路徑、C++17 及 `ASICamera2` 程式庫：
`build/<os>-mock` 中的是模擬版本，`build/<os>-release` 中的是 ZWO 的版本。
兩者使用同一份範例原始碼。ctest 以 `example.cpp.00_hello` 的名稱在模擬
SDK 上執行它，並檢查 `image:` 一行。

## 在真實相機上 {#on-the-real-camera}

```powershell
pixi run build-release
pixi run example cpp-00 --release
```

`build-release` 會下載並核實 ZWO 的 SDK
（[各作業系統的編譯](../building.md)），而 `--release` 會從
`build/<os>-release/examples/cpp` 執行範例。請先關閉 Micro-Manager：同一時間
只有一個程式可以開啟相機。全幅單幀拍攝約需 0.8 秒。

下一步：[01 串流](01-stream.md)
