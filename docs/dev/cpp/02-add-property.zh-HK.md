# C++ 02：由頭到尾加入一個屬性 {#c-02-add-a-property-end-to-end}

!!! info "你會學到／需要"
    **你會學到：**先寫測試，經過每一層（layer）加入一個相機屬性：一個失敗的測試，然後是模擬 SDK、核心（core）、轉接器、pytest，以及文件中的表格。
    **需要：**[01 串流](01-stream.md)。

這個屬性是 **`SerialNumber`**：相機的序號，唯讀，來自
`ASIGetSerialNumber`。當一部電腦連接兩部相同的相機時，它可告訴你開啟了
哪一部。下面每段程式碼都直接取自儲存庫（repository），所以本課展示的
就是程式碼的真實樣子。

| 步驟 | 層 | 檔案 | 證明方式 |
|---|---|---|---|
| 1 | 測試（紅燈） | `tests/core/test_camera_mock.cpp` | 編譯失敗 |
| 2 | 模擬 SDK | `src/mock_sdk/mock_asi.cpp`, `zwo_mock.h` | |
| 3 | 核心 | `src/core/camera.cpp`, `include/zwo/camera.hpp` | ctest 綠燈 |
| 4 | 轉接器 | `src/mm/ZWOASI.cpp` | pytest 紅燈 → 綠燈 |
| 5 | 文件 | `docs/dev/python/api.md` | 文件測試紅燈 → 綠燈 |

## 1. 先寫測試 {#1-write-the-test-first}

在動手實作之前，先在模擬 SDK（mock SDK）上寫明核心應該做甚麼：

```cpp title="tests/core/test_camera_mock.cpp"
--8<-- "tests/core/test_camera_mock.cpp:lesson02"
```

三個測試案例：來自型號檔案的序號、由測試設定的序號（SDK 給出 8 bytes；
核心把它印成 16 個大寫十六進位數字），以及一部沒有序號的相機。
`ZWOMock_SetSerial` 是一個模擬 SDK 測試接口（hook），它同樣尚未存在。

```powershell
pixi run build
```

紅燈（失敗）：方法及測試接口都不存在。

```text
test_camera_mock.cpp: error C2039: 'serial_number': is not a member of 'zwo::Camera'
test_camera_mock.cpp: error C3861: 'ZWOMock_SetSerial': identifier not found
```

## 2. 教模擬 SDK {#2-teach-the-mock-sdk}

模擬 SDK 本來已經以型號的 `"serial"` 欄位回應 `ASIGetSerialNumber`。
有兩個缺口：

- 擷取得來的 ASI6200 測量數據檔（fixture）寫的是 `"REDACTED"`（序號不會
  提交），模擬 SDK 把它當作十六進位解析成 `00DA0CED00000000`。現在任何
  不是 16 個十六進位數字的值都讀作 16 個零。
- **沒有**序號的相機（`"serial": null`）必須令 `ASIGetSerialNumber`
  以 `ASI_ERROR_GENERAL_ERROR` 失敗，正如 ZWO 的標頭檔所述。

```cpp title="src/mock_sdk/mock_asi.cpp (the new hook)"
--8<-- "src/mock_sdk/mock_asi.cpp:lesson02"
```

其宣告在 `zwo_mock.h` 中，清單則在
[模擬硬件／SDK](../mock-sdk.md#test-hooks-zwo_mockh)。模擬 SDK 遵從 SDK
文件記載的行為，而不是核心碰巧需要的行為。

## 3. 在核心中實作 {#3-implement-it-in-the-core}

在 `camera.hpp` 中、`gain_offset_presets()` 旁邊宣告它：

```cpp
/// ASIGetSerialNumber as 16 upper-case hex digits ("1234ABCD5678EF90"), or
/// std::nullopt if the camera has none (the SDK returns
/// ASI_ERROR_GENERAL_ERROR). Other SDK errors throw SdkError.
std::optional<std::string> serial_number() const;
```

```cpp title="src/core/camera.cpp"
--8<-- "src/core/camera.cpp:lesson02"
```

每個 SDK 呼叫都會取得相機的互斥鎖（mutex）
（[架構](../architecture.md#threads)）；`check()` 把任何其他錯誤
轉為 `zwo::SdkError`。

```powershell
pixi run build
pixi run ctest --preset win-mock -R serial     # linux-mock / macos-mock elsewhere
```

綠燈（通過），兩個模擬型號皆是：

```text
1/2 Test #44: core.mock.asi6200mm.serial_number_reads_the_sdk .....   Passed    0.43 sec
2/2 Test #77: core.mock.synthetic12.serial_number_reads_the_sdk ...   Passed    0.49 sec

100% tests passed out of 2
```

## 4. 在轉接器中公開 {#4-expose-it-in-the-adapter}

同樣先寫測試，經 pymmcore-plus：

```python title="tests/python/test_adapter_mock.py"
--8<-- "tests/python/test_adapter_mock.py:lesson02"
```

```powershell
pixi run -e test python -m pytest tests/python/test_adapter_mock.py -k serial
```

紅燈：

```text
E       RuntimeError: Cannot get value of property "SerialNumber"
FAILED tests/python/test_adapter_mock.py::test_serial_number_is_read_only_hex
```

轉接器在 `Initialize()` 中、相機開啟之後建立這個屬性：

```cpp title="src/mm/ZWOASI.cpp, ZwoAsiCamera::Initialize"
--8<-- "src/mm/ZWOASI.cpp:lesson02"
```

這裏可見兩條轉接器規則。屬性只在相機支援時才存在，所以沒有序號的相機
就沒有 `SerialNumber`。可有可無的額外功能絕不能令 `initializeDevice`
失敗，所以 SDK 錯誤只會記錄到日誌。
這個值永遠不變，所以不需要 `CPropertyAction`：一個設定一次的唯讀屬性
已經足夠。會變的值（例如溫度）則需要一個在 `BeforeGet` 時讀取它的
action。

```powershell
pixi run build
pixi run -e test python -m pytest tests/python/test_adapter_mock.py -k serial
```

```text
1 passed, 32 deselected
```

## 5. 寫文件 {#5-document-it}

完整的測試套件還有一個紅燈：

```text
E       AssertionError: add to docs/dev/python/api.md: ['SerialNumber']
FAILED tests/python/test_docs_snippets.py::test_python_api_page_lists_every_property
```

`test_python_api_page_lists_every_property` 會載入轉接器，並檢查它建立的
每個屬性都在 [Python API](../python/api.md) 表格中。加入這一行：

```markdown
| `SerialNumber` | string | 16 hex digits; absent if the camera has none | `ASIGetSerialNumber` |
```

然後全部綠燈：

```powershell
pixi run ci
pixi run test
```

## 在真實相機上 {#on-the-real-camera}

```powershell
pixi run build-release
pixi run -e test python -c "from pymmcore_plus import CMMCorePlus; c = CMMCorePlus(mm_path='build/win-release/adapter'); c.loadDevice('Camera', 'ZWOASI', 'ZWOASI-Camera'); c.initializeDevice('Camera'); print(c.getProperty('Camera', 'SerialNumber'))"
```

這會印出你相機的真實序號。請不要把它貼到 issue、測量數據檔或測試報告中：
除非你加上 `--keep-serial`，否則 `tools/phase0/capture_fixtures.py` 會寫入
`"REDACTED"`。

## 任何屬性都是同樣步驟 {#the-same-steps-for-any-property}

1. 一個在模擬 SDK 上失敗的 doctest 測試案例。
2. 模擬 SDK 的行為與 ZWO 文件記載的一致（如測試需要預先設定某些東西，
   再加一個 `ZWOMock_*` 測試接口）。
3. 核心的方法，使用相機互斥鎖及 `check()`。
4. 一個失敗的 pytest，然後是轉接器屬性，只在支援時才建立。
5. [Python API](../python/api.md) 表格中的一行；文件測試會強制要求這一行。

可寫的屬性多一樣東西：一個在 `AfterSet` 時呼叫核心的 action 處理函式
（見 `src/mm/ZWOASI.cpp` 中的 `OnFlip`），以及一個設定值再讀回的 pytest。

下一步：[C++ API 參考](api.md)
