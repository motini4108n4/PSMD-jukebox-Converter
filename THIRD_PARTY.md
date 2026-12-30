# 第三者ソフトウェアと素材

* FFmpeg 9.1 と LAME 3.100 は GTI 公開版と同じ診断用絶対パスの匿名化済み実ファイルです（USUM 共通自前ビルドから再現可能）。FFmpeg は LGPL-2.1-or-later、LAME は LGPL-2.0-or-later。LAME DLL は交換可能です。対応ソース、パッチ、ビルド手順は別添 Audio_Corresponding_Source を参照してください。
* GCC / MinGW-w64 / winpthreads の条件と例外は licenses/audio 内の個別通知と音声ソース資料を参照してください。
* Mutagen 1.48.1 は GPL-2.0-or-later。アプリ内でタグを書き込みます。通知とソースは licenses/audio/Mutagen-COPYING.txt および ThirdParty_Python_Source.zip。https://pypi.org/project/mutagen/
* BCSTM デコーダーには vgmstream r2168 の実装を参照しています。通知は licenses/vgmstream-COPYING.txt。
* CPython、Pillow、PyInstaller と同梱ランタイムの個別条件は licenses/audio および別添 Python ソース資料を参照してください。
* アプリケーションの自作部分は GPL-3.0-or-later です。ゲーム名、曲名、商標と画像の権利は各権利者に帰属します。曲名表にはユーザー提供の曲名、資料に基づく対応名、独自英訳が含まれます。独自英訳は公式名ではありません。ゲーム画像等の権利を許諾するものではありません。ユーザー自作のUIアイコンのみ同梱します。ゲーム画像とカバー画像は同梱しません。

* V1.1 の `tools/pmd_audio_core.dll` は、既存の vgmstream r2168 由来のDSP復号演算を C に移した共通コア（GPL-3.0-or-later）です。対応ソースは 対応する Git タグの `native/pmd_audio_core.c` と `.h`、ビルドスクリプトは `native/build_native.ps1`。ライセンスは `licenses/NATIVE_CORE_LICENSE.txt`、上流の著作権表示は `licenses/vgmstream-COPYING.txt`。WindowsシステムのKERNEL32/UCRTのみをインポートし、追加ランタイムDLLは同梱していません。ツールチェーンと再ビルドについては `NATIVE_CORE_BUILD.md` を参照してください。

* The V1.1 shared native DSP core is GPL-3.0-or-later and preserves the existing vgmstream r2168-derived recurrence. Corresponding C source/header/build script: `native/`; GPL notice and upstream copyright: `licenses/NATIVE_CORE_LICENSE.txt` and `licenses/vgmstream-COPYING.txt`. It imports Windows system KERNEL32/UCRT only. See `NATIVE_CORE_BUILD.md` for compiler and rebuild details.
