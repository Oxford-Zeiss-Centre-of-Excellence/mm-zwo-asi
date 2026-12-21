# 由此開始 {#start-here}

!!! info "你會學到／需要"
    **你會學到：** 如何在沒有相機的情況下，在你的電腦上編譯及測試轉接器，以及接下來該走哪條路線。
    **需要：** git 及 [pixi](https://pixi.sh)（安裝步驟：[在 Windows 安裝](../user/install-windows.md#3-install-the-zwoasi-adapter)）。在 Windows 上編譯還需要 Visual Studio 2022 Build Tools。

## 1. 以模擬 SDK 編譯及測試 {#1-build-and-test-on-the-mock-sdk}

```
git clone https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy.git
cd zwo-asi-microscopy
pixi run ci
```

`pixi run ci` 會設定、編譯，並以[模擬 SDK（mock SDK）](mock-sdk.md)執行 C++ 測試。
模擬 SDK 是 ZWO 程式庫的替身，重現真實相機的實測行為。最後會顯示：

```
100% tests passed out of 79
```

然後在 pymmcore-plus 中載入轉接器，同樣不需要相機：

```
pixi run -e test pytest tests/python
```

```
66 passed, 17 skipped
```

那 17 個略過的測試需要真實相機（[測試](testing.md)）。

## 2. 經轉接器拍攝一幀 {#2-snap-a-frame-through-the-adapter}

```
pixi run -e test python examples/quickstart.py build/win-mock/adapter
```

（其他系統用 `linux-mock` / `macos-mock`。）

```
snap: (6388, 9576) uint16 mean 27462.0
```

這幅影像是模擬 SDK 的測試圖案。如有相機，請傳入你的 Micro-Manager 資料夾，
而不是模擬編譯的資料夾。

## 3. 選擇路線 {#3-pick-a-track}

| 路線（track） | 適合你，如果… | 由此開始 |
|---|---|---|
| Python | 你用 pymmcore-plus 編寫顯微鏡腳本 | [00 Hello world](python/00-hello.md) |
| C++ | 你要修改轉接器或其核心（core） | [00 Hello world](cpp/00-hello.md) |

每一課（lesson）都是 `examples/` 中一個可執行的檔案，在 CI 中以模擬 SDK 執行，
並以改用真實相機所需的唯一改動作結。

| # | Python 課 | 執行 | C++ 課 | 執行 |
|---|---|---|---|---|
| 00 | [Hello world](python/00-hello.md) | `pixi run example py-00` | [Hello world](cpp/00-hello.md) | `pixi run example cpp-00` |
| 01 | [設定](python/01-settings.md) | `pixi run example py-01` | [串流](cpp/01-stream.md) | `pixi run example cpp-01` |
| 02 | [序列擷取](python/02-sequence.md) | `pixi run example py-02` | [由頭到尾加入一個屬性](cpp/02-add-property.md) | 先寫測試：ctest、pytest |
| 03 | [冷卻](python/03-cooling.md) | `pixi run example py-03` | | |
| 04 | [暗場校準](python/04-dark-calibration.md) | `pixi run example py-04` | | |
| API | [Python API 參考](python/api.md) | | [C++ API 參考](cpp/api.md) | |

## 4. 先寫測試的循環 {#4-the-test-first-loop}

對轉接器的每項改動都遵循同一個循環，在模擬 SDK 上進行，不需要相機：

1. 寫一個說明應該發生甚麼的測試；執行它，看着它失敗（紅燈）。
2. 如模擬 SDK 尚未按 ZWO 文件的描述運作，先讓它這樣運作。
3. 修改核心或轉接器，直至測試通過（綠燈）。
4. 提交（commit）前執行 `pixi run ci` 及 `pixi run test`。

| 層 | 測試 | 執行單一測試 |
|---|---|---|
| 核心 | `tests/core/` 中的 doctest 測試案例 | `pixi run ctest --preset win-mock -R <name>` |
| 轉接器 | `tests/python/` 中的 pytest | `pixi run -e test python -m pytest tests/python -k <name>` |
| 文件 | 屬性表及 API 表 | `pixi run -e test python -m pytest tests/python/test_docs_snippets.py` |

[C++ 02 由頭到尾加入一個屬性](cpp/02-add-property.md)會完整走一次這個循環，
並附上真實的紅燈及綠燈輸出。[測試](testing.md)列出所有測試。

## 下一步去哪裏 {#where-next}

| 我想… | 頁面 |
|---|---|
| 在 Python 中使用相機 | [Python 課程](python/00-hello.md)，然後是 [Python API 參考](python/api.md) |
| 修改轉接器 | [C++ 課程](cpp/00-hello.md)，然後是 [C++ API 參考](cpp/api.md) |
| 理解某項行為 | [相機規則](camera-rules.md)、[架構](architecture.md) |
| 發佈新版本 | [CI 及發佈](ci-release.md) |
| 加入新裝置 | [範本指南](template.md)（先完成 C++ 課 00–02） |

下一步：[Python 00 Hello world](python/00-hello.md) 或 [C++ 00 Hello world](cpp/00-hello.md)。
