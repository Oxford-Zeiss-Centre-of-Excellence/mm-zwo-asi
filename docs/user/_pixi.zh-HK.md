<!-- Included by the install pages (zh-HK): sections "intro", "windows", "unix", "common". -->
<!-- --8<-- [start:intro] -->
[pixi](https://pixi.sh) 會把本儲存庫（repository）所需的固定版本工具
（Python、CMake、編譯器、pymmcore-plus）安裝到儲存庫資料夾內，
不會影響系統其他部分。
<!-- --8<-- [end:intro] -->

<!-- --8<-- [start:windows] -->
在 PowerShell 中：

```powershell
powershell -ExecutionPolicy Bypass -c "irm -useb https://pixi.sh/install.ps1 | iex"
```

（或 `winget install prefix-dev.pixi`）。關閉並重新開啟終端機，然後：
<!-- --8<-- [end:windows] -->

<!-- --8<-- [start:unix] -->
在終端機中：

```bash
curl -fsSL https://pixi.sh/install.sh | sh
```

關閉並重新開啟終端機（或重新載入你的 shell profile），然後：
<!-- --8<-- [end:unix] -->

<!-- --8<-- [start:common] -->
```
pixi --version
git clone https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy.git
cd zwo-asi-microscopy
pixi install
```

`pixi install` 會下載預設環境（約 300 MB：
Python、CMake、Ninja、編譯器套件）。其他環境
（`-e hw` 含 pymmcore-plus 及其 `mmcore` 指令、`-e test`、`-e docs`）
會在首次使用時才下載。全部內容都放在儲存庫內的 `.pixi/`；
刪除該資料夾即可移除。

之後每一步都是 `pixi run <task>`；`pixi task list` 會列出全部任務。

!!! tip "不使用 pixi"
    你只需要[發佈頁面][releases page]上的發佈壓縮檔
    （`zwo-asi-microscopy-<version>-di75-<platform>.zip`），以及
    （Windows 上）ZWO 的相機驅動程式：
    <https://www.zwoastro.com/software/camera-driver/>。然後按下文
    所述手動複製檔案。
<!-- --8<-- [end:common] -->
