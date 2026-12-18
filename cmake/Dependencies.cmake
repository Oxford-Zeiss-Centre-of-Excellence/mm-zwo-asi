# Third-party C++ dependencies.
#
# Pattern used throughout this repo: find_package() first (pixi installs the
# pinned conda-forge package into $CONDA_PREFIX, which the presets put on
# CMAKE_PREFIX_PATH); if that fails, FetchContent downloads an exact release
# verified by SHA256. Never a floating branch.

FetchContent_Declare(nlohmann_json
    URL      https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
    URL_HASH SHA256=42f6e95cad6ec532fd372391373363b62a14af6d771056dbfc86160e6dfff7aa
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE
    FIND_PACKAGE_ARGS 3.11 CONFIG)
FetchContent_MakeAvailable(nlohmann_json)
