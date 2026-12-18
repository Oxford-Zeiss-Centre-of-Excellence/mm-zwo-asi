[pixi](https://pixi.sh) installs the pinned tools this repository needs
(Python, CMake, compilers, pymmcore-plus) into the repository folder,
without touching the rest of the system.

=== "Windows (PowerShell)"

    ```powershell
    powershell -ExecutionPolicy Bypass -c "irm -useb https://pixi.sh/install.ps1 | iex"
    # close and reopen the terminal, then:
    pixi --version
    git clone https://github.com/Oxford-Zeiss-Centre-of-Excellence/mm-zwo-asi.git
    cd mm-zwo-asi
    pixi install
    ```

    Alternative: `winget install prefix-dev.pixi`.

=== "Linux / macOS"

    ```bash
    curl -fsSL https://pixi.sh/install.sh | sh
    # close and reopen the terminal (or source your shell profile), then:
    pixi --version
    git clone https://github.com/Oxford-Zeiss-Centre-of-Excellence/mm-zwo-asi.git
    cd mm-zwo-asi
    pixi install
    ```

`pixi install` downloads the default environment (about 300 MB on Windows:
Python, CMake, Ninja, the compiler packages). The other environments
(`-e hw` with pymmcore-plus and its `mmcore` command, `-e test`, `-e docs`)
are downloaded the first time you use them. All of it stays in `.pixi/`
inside the repository; deleting that folder removes it.

Every later step is a `pixi run <task>`; `pixi task list` shows them all.

!!! tip "Without pixi"
    You only need the release zip
    (`mm-zwo-asi-<version>-di75-<platform>.zip`) from the releases page and,
    on Windows, ZWO's camera driver from
    <https://www.zwoastro.com/software/camera-driver/>. Copy the files by
    hand as described below.
