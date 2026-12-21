<!-- Included by the install pages: sections "intro", "windows", "unix", "common". -->
<!-- --8<-- [start:intro] -->
[pixi](https://pixi.sh) installs the pinned tools this repository needs
(Python, CMake, compilers, pymmcore-plus) into the repository folder,
without touching the rest of the system.
<!-- --8<-- [end:intro] -->

<!-- --8<-- [start:windows] -->
In PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -c "irm -useb https://pixi.sh/install.ps1 | iex"
```

(or `winget install prefix-dev.pixi`). Close and reopen the terminal, then:
<!-- --8<-- [end:windows] -->

<!-- --8<-- [start:unix] -->
In a terminal:

```bash
curl -fsSL https://pixi.sh/install.sh | sh
```

Close and reopen the terminal (or source your shell profile), then:
<!-- --8<-- [end:unix] -->

<!-- --8<-- [start:common] -->
```
pixi --version
git clone https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy.git
cd zwo-asi-microscopy
pixi install
```

`pixi install` downloads the default environment (about 300 MB:
Python, CMake, Ninja, the compiler packages). The other environments
(`-e hw` with pymmcore-plus and its `mmcore` command, `-e test`, `-e docs`)
are downloaded the first time you use them. All of it stays in `.pixi/`
inside the repository; deleting that folder removes it.

Every later step is a `pixi run <task>`; `pixi task list` shows them all.

!!! tip "Without pixi"
    You only need the release zip
    (`zwo-asi-microscopy-<version>-di75-<platform>.zip`) from the [releases page] and,
    on Windows, ZWO's camera driver from
    <https://www.zwoastro.com/software/camera-driver/>. Copy the files by
    hand as described below.
<!-- --8<-- [end:common] -->
