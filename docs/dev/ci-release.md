# CI, releases and the docs site

!!! summary "Read this first"
    Three workflows in `.github/workflows/`. Each build step is a pixi task
    that calls a CMake preset, so CI runs the same commands you run locally.
    Before the first push, a maintainer has to upload the SDK mirror once
    (below).

| Workflow | Trigger | Does |
|---|---|---|
| `ci.yml` | push to `main`, pull request, manual | **test**: `pixi run ci` + pytest (mock SDK) on Windows, Ubuntu 24.04, macOS 15 (arm64). **real-sdk**: `fetch-sdk` + `build-release`, check `RPATH`/`otool -L`/signature, upload the zip as an artifact |
| `release.yml` | tag `v*` | tests, then release zips on all three platforms, then `gh release create` with the zips |
| `docs.yml` | pull request (build only), push to `main` (build + deploy) | `mkdocs build --strict`, deploy to GitHub Pages |

## Pins

- Actions are pinned to release tags, for example `actions/checkout@v7.0.1`
  and `prefix-dev/setup-pixi@v0.11.4`.
- The pixi version is set by `PIXI_VERSION`.
- `locked: true` makes CI fail if `pixi.lock` is out of date.
- `permissions: contents: read` everywhere. Two jobs get more: the publish job
  (`contents: write`) and the Pages deploy (`pages: write`, `id-token: write`).
- A newer push cancels older runs on the same ref (`concurrency`).
- The SDK download is cached under the pinned SHA256 (`ZWO_SDK_SHA256` in the
  workflows). Change it together with the pin in `third_party/fetch_sdk.py`.

The mock-SDK job never downloads anything from ZWO.

macOS jobs (`macos-15`, arm64) are best-effort: they run with
`continue-on-error`, so a macOS failure shows on the job but does not fail
the run or turn the badge red, and a release is published without the
macOS zip if its build fails. Check the macOS jobs by hand.

## One-time set-up after the first push

1. **SDK mirror.** ZWO's download links always serve the *latest* SDK, so CI
   downloads the pinned archive from a release of this repository. Upload it once
   (done for `deps-asi-sdk-1.42`):

    ```
    pixi run fetch-sdk                      # puts the verified zip in .cache/zwo/
    mkdir -p .cache/mirror
    cp .cache/zwo/1.42-ASI_Camera_SDK.zip .cache/mirror/ASI_Camera_SDK.zip
    gh release create deps-asi-sdk-1.42 .cache/mirror/ASI_Camera_SDK.zip \
        --title "Dependency: ZWO ASI Camera SDK 1.42" --notes "Unmodified ZWO SDK (MIT), mirrored for reproducible CI builds. Not a release of zwo-asi-microscopy." --latest=false
    ```

    The asset **name** must be exactly `ASI_Camera_SDK.zip` (`fetch_sdk.py`
    builds the URL from it). The camera driver is not mirrored.

    The **EFW SDK mirror is optional and reserved** for the filter-wheel adapter
    ([Roadmap](roadmap.md)). Nothing in CI needs it today; only
    `pixi run -e hw fetch-sdk-efw` (for the official adapter) uses it, and that
    falls back to ZWO's URL. When the filter wheel is added, upload it the same way:

    ```
    pixi run -e hw fetch-sdk-efw
    cp .cache/zwo/1.8.6-EFW_SDK.zip .cache/mirror/EFW_SDK.zip
    gh release create deps-efw-sdk-1.8.6 .cache/mirror/EFW_SDK.zip \
        --title "Dependency: ZWO EFW SDK 1.8.6" --notes "Unmodified ZWO SDK (MIT), mirrored for reproducible CI builds." --latest=false
    ```

2. **Pages.** Settings → Pages → Source: *GitHub Actions*.
3. **Organisation URLs.** `site_url`/`repo_url` in `mkdocs.yml`, the badge in
   `README.md`, `docs/_links.md` and `HOMEPAGE_URL` in `CMakeLists.txt` point at
   `github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy`. Change all of them
   if the repository moves; `tests/python/test_docs_snippets.py` checks they agree.

## Making a release

1. Bump the version in `CMakeLists.txt` (`project(... VERSION x.y.z)`) and `pixi.toml`.
2. Move the `Unreleased` notes in `CHANGELOG.md` under the new version.
3. Commit, then `git tag vX.Y.Z && git push origin vX.Y.Z`.
4. `release.yml` checks that the zip name matches the tag, then publishes
   `zwo-asi-microscopy-X.Y.Z-di75-{win-64,linux-64,osx-arm64}.zip`.

Next: [Versioning](versioning.md)
