# PSMD-jukebox Converter V1.2.1

**V1.2.1:** Adds the original Japanese release year (2015) to WAV, FLAC, MP3 and ALAC metadata. Other tags and audio are unchanged.

A Windows tool to convert locally supplied, legally obtained, already-extracted BCSTM audio. No game, music or cover images are provided.

## Scope

The standard list contains 171 jukebox tracks. Enable “Include tracks not in the jukebox” to see 56 extra entries, for a total of 227. Not all extra entries are confirmed unused; some may be used in the story. Sound effects and jingles are excluded. The Japanese and English track and tag languages are independent of the UI (Japanese, English, Korean, Simplified Chinese and Traditional Chinese). The extra-track English names consist of 26 sampled GTI waveform matches, one name I entered, 22 GTI DLC name correspondences and seven descriptive translations. Some official PSMD titles have not been confirmed. Double-click an extra track to see the warning when its title or use is uncertain.

## Using the tool

Select the extracted BCSTM folder and a separate destination, rescan, and choose tracks. Select WAV, FLAC, MP3 or ALAC; set loops, common loop count or target minutes, fade, workers and metadata. Loops respect source loop information. Existing output files are protected. If desired, choose your own cover image that you have permission to use. No cover image is bundled. See the log after cancelling.

My hand-created UI icon (motiti) is included. The track-name table includes titles I entered, reference-based correspondences and independent translations. Independent translations are not official names. Game names, song titles, trademarks and other materials remain the rights of their respective owners. Audio conversion uses the shared bundled FFmpeg 9.1/LAME 3.100 build; tags use Mutagen 1.48.1. See THIRD_PARTY.md and the source archives for build and license information.

The default genre is Soundtrack, regardless of UI language. The composer presets use the game's overall music composition/arrangement credits: Keisuke Ito,Yasuhiro Kawagoe,Noriko Murakami ([noisycroak](https://www.noisycroak.co.jp/works/product/pokemon_cho_dungeon.html)). These are not individual track credits. Choose the Japanese or English preset, enter your own value, or leave the composer field empty.

## Non-looping audio processing

Tracks without valid BCSTM loop metadata are never faded out. Only contiguous leading or trailing PCM16 silence (absolute sample value at most 32 in every channel, approximately −60.2 dBFS) lasting at least one second is shortened, keeping 0.5 seconds at each affected edge on sample-frame boundaries. Internal silence, shorter tails, and entirely silent tracks are preserved.

Tracks with valid loop metadata are not trimmed, even when additional loop repeats are set to zero. Processing is performed on decoded PCM before the existing FFmpeg encoding and Mutagen tagging workflow for WAV, FLAC, MP3 and ALAC.

## Changes in V1.2

- Unified window layout: input/output, metadata, track selection, conversion settings and log.
- The option for 56 additional tracks is labelled “Include tracks not in the jukebox”. Track scope is unchanged.
- Work-wide composer presets and Soundtrack genre defaults are retained.

## Changes in V1.1

- Faster DSP-ADPCM decoding using a shared native C DLL; the default remains four parallel jobs.
- Track lists, selection, loop/fade/non-loop silence handling and output settings are unchanged. The composer field is an additional metadata setting.
- On the same test PC with four workers, the 227-track ALAC conversion fell from about 254 seconds to 77 seconds (about 3.3x), with identical SHA-256 file hashes for all 227 outputs before the composer-tag option was added. Actual speed depends on system and settings.
- Corresponding native DLL source, build instructions and licenses are in `native/` and `NATIVE_CORE_BUILD.md` in the tagged repository source. The distribution includes `licenses/NATIVE_CORE_LICENSE.txt` and `licenses/vgmstream-COPYING.txt`.
- A missing or invalid native DLL produces a warning in the log and automatically falls back to the original Python decoder.


[Build from source / 対応ソースとビルド手順](BUILD_FROM_REPOSITORY.md) · [v1.2.1 release](https://github.com/motini4108n4/PSMD-jukebox-Converter/releases/tag/v1.2.1)


