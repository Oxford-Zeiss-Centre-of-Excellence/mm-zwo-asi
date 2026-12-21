# CI、發佈及文件網站 {#ci-releases-and-the-docs-site}

!!! summary "請先閱讀"
    `.github/workflows/` 中有三個工作流程（workflow）。每個建置步驟都是一個 pixi 工作，
    呼叫一個 CMake 預設組態（preset），所以 CI 執行的指令與你在本機執行的相同。
    第一次推送之前，維護者必須上載一次 SDK 鏡像
    （見下文）。

| 工作流程 | 觸發條件 | 內容 |
|---|---|---|
| `ci.yml` | 推送到 `main`、pull request、手動 | **test**：在 Windows、Ubuntu 24.04、macOS 15（arm64）執行 `pixi run ci` + pytest（模擬 SDK（mock SDK））。**real-sdk**：`fetch-sdk` + `build-release`，檢查 `RPATH`/`otool -L`/簽署，把 zip 上載為 artifact |
| `release.yml` | 標籤（tag）`v*` | 先測試，然後在全部三個平台製作發佈壓縮檔，再以 `gh release create` 連同壓縮檔發佈 |
| `docs.yml` | pull request（只建置）、推送到 `main`（建置 + 部署） | `mkdocs build --strict`，部署到 GitHub Pages |

## 鎖定版本 {#pins}

- Actions 鎖定（pin）到發佈標籤，例如 `actions/checkout@v7.0.1`
  及 `prefix-dev/setup-pixi@v0.11.4`。
- pixi 版本由 `PIXI_VERSION` 設定。
- `locked: true` 令 `pixi.lock` 過時的時候 CI 失敗。
- 所有地方都是 `permissions: contents: read`。只有兩個 job 獲得更多權限：發佈 job
  （`contents: write`）及 Pages 部署（`pages: write`、`id-token: write`）。
- 較新的推送會取消同一 ref 上較舊的執行（`concurrency`）。
- SDK 下載以鎖定的 SHA256（工作流程中的 `ZWO_SDK_SHA256`）作為快取。
  請與 `third_party/fetch_sdk.py` 中的鎖定值一併更改。

模擬 SDK 的 job 從不從 ZWO 下載任何東西。

macOS job（`macos-15`，arm64）屬盡力支援：它們以
`continue-on-error` 執行，所以 macOS 失敗會在 job 上顯示，但不會令整個
執行失敗，也不會令徽章變紅；如果 macOS 的建置失敗，發佈時便不附
macOS zip。請人手檢查 macOS job。

## 第一次推送後的一次性設定 {#one-time-set-up-after-the-first-push}

1. **SDK 鏡像。** ZWO 的下載連結永遠提供*最新*的 SDK，所以 CI
   從本儲存庫（repository）的一個發佈下載鎖定的壓縮檔。請上載一次
   （`deps-asi-sdk-1.42` 已完成）：

    ```
    pixi run fetch-sdk                      # puts the verified zip in .cache/zwo/
    mkdir -p .cache/mirror
    cp .cache/zwo/1.42-ASI_Camera_SDK.zip .cache/mirror/ASI_Camera_SDK.zip
    gh release create deps-asi-sdk-1.42 .cache/mirror/ASI_Camera_SDK.zip \
        --title "Dependency: ZWO ASI Camera SDK 1.42" --notes "Unmodified ZWO SDK (MIT), mirrored for reproducible CI builds. Not a release of zwo-asi-microscopy." --latest=false
    ```

    資產的**名稱**必須正是 `ASI_Camera_SDK.zip`（`fetch_sdk.py`
    用它組成 URL）。相機驅動程式不作鏡像。

    **EFW SDK 鏡像是可選的，並保留**給濾鏡輪轉接器
    （[路線圖](roadmap.md)）。目前 CI 中沒有任何東西需要它；只有
    `pixi run -e hw fetch-sdk-efw`（用於官方轉接器）會使用它，而且它
    會退回使用 ZWO 的 URL。加入濾鏡輪時，以同樣方法上載：

    ```
    pixi run -e hw fetch-sdk-efw
    cp .cache/zwo/1.8.6-EFW_SDK.zip .cache/mirror/EFW_SDK.zip
    gh release create deps-efw-sdk-1.8.6 .cache/mirror/EFW_SDK.zip \
        --title "Dependency: ZWO EFW SDK 1.8.6" --notes "Unmodified ZWO SDK (MIT), mirrored for reproducible CI builds." --latest=false
    ```

2. **Pages。** Settings → Pages → Source：*GitHub Actions*。
3. **機構 URL。** `mkdocs.yml` 中的 `site_url`/`repo_url`、`README.md` 中的
   徽章、`docs/_links.md` 及 `CMakeLists.txt` 中的 `HOMEPAGE_URL` 都指向
   `github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy`。如果儲存庫搬遷，
   請全部更改；`tests/python/test_docs_snippets.py` 會檢查它們是否一致。

## 製作發佈 {#making-a-release}

1. 更新 `CMakeLists.txt`（`project(... VERSION x.y.z)`）及 `pixi.toml` 中的版本。
2. 把 `CHANGELOG.md` 中 `Unreleased` 的條目移到新版本之下。
3. 提交，然後 `git tag vX.Y.Z && git push origin vX.Y.Z`。
4. `release.yml` 檢查壓縮檔名稱與標籤相符，然後發佈
   `zwo-asi-microscopy-X.Y.Z-di75-{win-64,linux-64,osx-arm64}.zip`。

下一步：[版本編號](versioning.md)
