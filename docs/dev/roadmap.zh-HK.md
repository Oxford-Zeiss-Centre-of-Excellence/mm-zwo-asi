# 路線圖：留待日後 {#roadmap-reserved-for-later}

!!! summary "請先閱讀"
    以下項目已有計劃，但**不在目前階段**。程式碼為它們預留了空間；
    這裏的項目暫時都未編譯或測試。

| 項目 | 為何留待日後 | 已準備好的部分 |
|---|---|---|
| **EFW 濾鏡輪**（`ZWOASI-FilterWheel`） | 相機優先；濾鏡輪是另一個 SDK | EFW SDK 1.8.6 已鎖定（pin）版本並可取得（`pixi run -e hw fetch-sdk-efw`）；在此期間官方的 `MM_EFW` 可以使用 |
| **linux-aarch64 / Raspberry Pi** | 需要用 Pi + 相機測試；Pi 上的 USB 頻寬會限制全幅幀率 | 程式碼可移植；SDK 附帶 `armv8` 程式庫；在 `pixi.toml` 的 platforms 加入 `linux-aarch64` 並加一個 CMake 預設組態（preset） |
| **天文控制盒** | INDI（`indi-asi`）及 ASCOM Alpaca 已經服務該社群 | 核心（`zwo::core`）不依賴 Micro-Manager，可以作為其他前端的後端 |
| **Python 綁定**（nanobind）／純 Python 核心 | pymmcore-plus 已經透過轉接器提供 Python 存取 | 核心 API 細小，易於綁定 |
| **macOS 以相機驗證** | 暫時沒有連接該相機的 Mac | CI 會編譯並檢查 dylib；[安裝頁面](../user/install-macos.md)列出了步驟 |
| **硬件觸發** | ASI6200MM Pro 沒有觸發接口 | 規則 5 及 `synthetic12` 型號會測試觸發處理 |
| **以 SHA 鎖定 Actions** | 在設定階段，標籤（tag）較易閱讀 | 儲存庫公開後，把 `@vX.Y.Z` 換成 commit SHA |

下一步：[由此開始](index.md)
