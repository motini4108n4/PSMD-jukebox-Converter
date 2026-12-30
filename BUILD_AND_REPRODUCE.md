# ビルド手順 (V1.2.1)

Windows x64、CPython 3.15.0、PyInstaller 6.22.3、Pillow 13.0.0、Mutagen 1.48.1 を使用しました。隔離した仮想環境に requirements-build.txt をインストールしてください。

対応する Git タグのソースを展開し、Windows_x64 の tools を含む展開先を RuntimeRoot に指定します。出力先と作業先は新規フォルダを指定してください。

```powershell
.\.venv\Scripts\python.exe .\build_release.py --runtime-root C:\path\to\Windows_x64 --destination C:\path\to\new-output --build-root C:\path\to\new-build
```

build_release.ps1 も同じ用途の手順です。この環境では PowerShell のスクリプト実行が無効だったため、実行ポリシーを変更せず Python 版を使用します。

音声ランタイムのソースと手順は Audio_Corresponding_Source.zip の AUDIO_BUILD_AND_LICENSES.md と audio_source/build_audio_ffmpeg.sh を参照してください。共通FFmpeg・ffprobe・LAMEのハッシュは RUNTIME_HASHES.json に記録しています。

Mutagen 1.48.1 は Python アプリケーション内で動作します。第三者 Python 対応ソース ZIP に Mutagen と各ランタイムのソースとライセンスを収録しています。

GTI 公開版で採用した診断用絶対パスの匿名化済み音声ランタイムを使用します。元の共通音声バイナリから再現する場合は次を実行し、新規の sanitized-bin を作成します。入出力の SHA-256 は source-audio-runtime.lock.json と audio-runtime.lock.json で検査されます。

```powershell
python tools/sanitize_audio_paths.py <original-bin> <new-sanitized-bin>
```

生成した3ファイルを RuntimeRoot/tools/ffmpeg/bin に配置してから build_release.py を実行してください。アプリケーションのバイト単位の完全再現は保証しません。

V1.1 の共通DLLは `NATIVE_CORE_BUILD.md` と `native/` を参照してください。`build_release.py` は正しいハッシュのDLLを `tools/` に配置します。

For V1.1 native core source/rebuilding, see `NATIVE_CORE_BUILD.md` and `native/`. The normal build copies the verified DLL prepared under `native/` to `tools/`.

Developer QA only: the frozen GUI supports an explicit noninteractive `--qa-self-test` option, requiring a separate `PSMD_SETTINGS_DIR`, existing locally supplied BCSTM folder, new destination, and report path. It exercises the actual GUI selection, command creation, bundled worker, progress and output flow without occupying the desktop. Example (run from the destination build directory):

```powershell
$env:PSMD_SETTINGS_DIR = 'C:\path\to\new-qa-settings'
.\PSMD-jukebox_Converter.exe --qa-self-test --input 'C:\path\to\local-bcstm' --output 'C:\path\to\new-output' --report 'C:\path\to\qa-report.json' --format ALAC --repeats 0
```

For specific tracks, repeat the `--track` option with a catalog internal name. Normal GUI behavior is unchanged.
