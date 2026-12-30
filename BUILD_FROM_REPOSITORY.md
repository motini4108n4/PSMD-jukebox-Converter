# Building from the v1.2.1 source tree

Use the Git tag [v1.2.1](https://github.com/motini4108n4/PSMD-jukebox-Converter/tree/v1.2.1) for the matching application. The corresponding Windows runtime and third-party sources are available in the [v1.2.1 release](https://github.com/motini4108n4/PSMD-jukebox-Converter/releases/tag/v1.2.1). Earlier release assets are unchanged.

## Obtain the matching assets

Download the ZIP files from that release, check each with SHA256SUMS.txt, or run the supplied verifier in a writable PowerShell checkout:

```powershell
.\fetch_release_assets.ps1 -Destination C:\path\to\new-assets
```

The SOURCE_LOCK.json file in the tagged repository records the filenames, fixed versioned URLs, hashes and sizes. The source tag contains the application code and title-table data; generated code and prebuilt dependencies are not checked into Git.

## Build

The repository root contains the application source, title tables, native C/header and license notices. The two identical generated copies of pmd_audio_core.dll have been omitted from Git. Extract the verified Windows runtime ZIP into a separate directory and copy its tools/pmd_audio_core.dll to native/pmd_audio_core.dll in a writable checkout. Verify SHA-256 9281b3562b6edf2448fe8296da28def9b47a5acce3492d29df0686912c6cd900 before reuse. Alternatively rebuild with native/build_native.ps1; if the hash changes, follow NATIVE_CORE_BUILD.md to validate and pin a separate build instead of bypassing checks. Run build_release.py with the extracted runtime directory and new destination/build directories as described in BUILD_AND_REPRODUCE.md. The separate audio and Python source ZIPs contain upstream/reproducible dependency sources.

The documented build is a functional reproduction. Compiler versions and build timestamps can cause different binary hashes; we do not claim byte-identical rebuilds on arbitrary toolchains. Never use an unchecked runtime binary or disable its integrity checks to force a build. The source/license notices and game-specific limitations in the README files apply.

## 対応ソース・ビルド

このタグは配布した v1.2.1 のアプリソースと曲名対応表に対応します。上記の版別リリースから実行版と第三者対応ソースを取得し、SOURCE_LOCK.json / SHA256SUMS.txt の SHA-256 を確認してから展開してください。ソフトウェアと曲名表の来歴・ライセンスは README、THIRD_PARTY.md と各依存先の同梱通知を参照してください。配布バイナリと任意の環境で再ビルドしたバイナリの完全一致を保証するものではありません。
