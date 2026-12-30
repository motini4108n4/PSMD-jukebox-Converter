# PSMD-jukebox Converter V1.2.1

**V1.2.1:** 日本での初発売年（2015年）をWAV・FLAC・MP3・ALACの年タグに追加しました。既存タグや音声は変更していません。

- [Japanese / 日本語](README_ja.md)
- [English](README_en.md)
- [Third-party notices](THIRD_PARTY.md)
- [How to build](BUILD_AND_REPRODUCE.md)
- [License](LICENSE_GPL-3.0.txt)

ジャンルの初期値は、UI言語にかかわらずSoundtrackです。作曲者のプリセットは作品全体の作曲・編曲クレジット（[ノイジークローク](https://www.noisycroak.co.jp/works/product/pokemon_cho_dungeon.html)：いとうけいすけ,川越康弘,村上徳子）を使用します。個々の曲の担当者を示すものではありません。日本語・英語・自分で入力・なしから選択できます。

## 非ループ曲の音声処理

BCSTMの有効なループ情報がない曲には、フェードアウトを適用しません。非ループ曲の先頭・末尾に、全チャンネルのPCM16絶対値が32以下（約−60.2 dBFS）のフレームが1秒以上連続する場合だけ、それぞれ0.5秒を残してサンプル境界で短縮します。曲中の無音、短い余韻、全無音の曲はそのまま保持します。

ループ情報がある曲にはこの短縮処理を行いません。追加ループ回数0の場合もループ曲として扱います。音声処理は従来の変換前PCMに適用し、WAV/FLAC/MP3/ALACの出力・タグ・メタデータには従来のFFmpeg/Mutagenを使用します。

## V1.2 の変更点

- 入出力、メタデータ、曲一覧、変換設定、ログの配置を統一しました。
- 追加56曲のオプション名を「ジュークボックス未収録曲も追加」に変更しました。出力対象は同じです。
- Soundtrackの既定値と作曲者の選択を維持しています。

## V1.1 の変更点

- DSP-ADPCM の復号処理を共通の C 製 DLL に置き換え、高速化しました。デフォルト並列数は従来どおり4です。
- 曲名表、選曲、ループ・フェードアウト・非ループ無音短縮、音声出力設定は変更していません。タグには作曲者設定を追加しました。
- 同じPC・設定で227曲のALACを4並列で比較した結果、約254秒から約77秒に短縮（約3.3倍）。作曲者タグ追加前の比較では、従来の出力と227曲すべてのファイルSHA-256が完全一致しました。速度は環境・設定に依存します。
- DLLの対応ソース、ビルド手順、ライセンスはアプリケーションソース内の `native/` および `NATIVE_CORE_BUILD.md` を参照してください。配布版の `licenses/NATIVE_CORE_LICENSE.txt` と `licenses/vgmstream-COPYING.txt` にライセンスを収録しています。
- 同梱DLLが欠損・破損している場合は警告をログに表示し、従来のPython復号に自動で切り替わります。


[Build from source / 対応ソースとビルド手順](BUILD_FROM_REPOSITORY.md) · [v1.2.1 release](https://github.com/motini4108n4/PSMD-jukebox-Converter/releases/tag/v1.2.1)
