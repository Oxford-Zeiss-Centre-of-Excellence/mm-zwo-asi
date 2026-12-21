# 硬件測試記錄 {#hardware-sessions}

!!! summary "請先閱讀"
    每次用真實相機測試都有一份註明日期的報告：設定、每項檢查及其
    結果、量度數值，以及因此而作出的改變。[相機規則](../camera-rules.md)
    中的規則會連結回發現它們的那次測試記錄。

| 日期 | 相機 | 轉接器 | 報告 |
|---|---|---|---|
| 2026-12-18 | ASI6200MM Pro | 官方 `ZWO`（基線，Phase 0） | [官方轉接器基線](20261218-asi6200mm-official-baseline.md) |
| 2026-12-18 | ASI6200MM Pro | zwo-asi-microscopy 0.1.0（15/15 項硬件測試） | [轉接器在真實相機上](20261218-asi6200mm-adapter.md) |

## 撰寫報告 {#writing-a-report}

沿用上一份報告的結構：

1. **設定**：日期、主機、作業系統、USB 主控制器、電源、環境
   溫度、SDK / 驅動程式 / MMCore 版本、轉接器 commit（`build_info.json`）。
2. **結果表**：每項檢查一行：名稱、PASS/WARN/FAIL、量度數值。
   `test_hardware.py -s` 印出的 `HW-RESULT` 行放在這裏。
3. 與基線的**比較**（[差異](../differences-official.md)）。
4. **發現**：令你意外的地方，以及它變成的規則、修正或測量數據檔（fixture）。
5. **原始日誌**：pytest 日誌及 JUnit XML 的路徑。

把它命名為 `YYYYMMDD-<camera>-<topic>.md`，放在這個資料夾，並在上表加一行。

下一步：[2026-12-18 轉接器實機測試](20261218-asi6200mm-adapter.md)
