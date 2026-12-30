# PSMD-jukebox Converter

V1.1: Shared native decoder; 227 ALAC tracks took about 77 s instead of 254 s (four jobs, same PC).

A Windows application for converting BCSTM audio from Pokémon Super Mystery Dungeon into common audio formats with track names and metadata.

## System requirements

- Windows 10 or later, 64-bit

## How to use

1. Extract the RomFS from your own dumped copy of Pokémon Super Mystery Dungeon using Azahar or a Nintendo 3DS. Copy the `.bcstm` files from `(Title ID)\sound\stream` to a folder of your choice.
   - Japanese title ID: `0004000000149B00`
2. Keep `PSMD-jukebox_Converter.exe` and the `_internal` folder together, then launch the EXE.
3. Select the folder containing the source `.bcstm` files.
4. Set the output format, GUI language, track-name language, track selection, loop options, target playback duration, crossfade, parallel worker count, metadata, and cover art.
5. Start conversion. You can stop a batch in progress from the application.

## Conversion and metadata

- WAV, MP3, ALAC, and FLAC output
- Five GUI languages and Japanese and English track names
- Manual loop count or automatic loop count based on a target duration
- Loop crossfade and parallel conversion
- Title, artist, album, composer, genre, and track number tags
- Cover art embedding from a usable image

The GUI supports five languages (Japanese, English, Korean, Simplified Chinese, and Traditional Chinese), while track names are available in Japanese and English. The standard list has 171 tracks; enabling the option to include tracks not listed in the jukebox adds 56 candidate tracks, for 227 total. Some additional entries may be used in the story, and some English names are matched titles or independent translations. Sound effects and music effects are excluded.

## Output location

The application creates an `output` folder in the selected output parent folder and saves converted files there. By default, the parent is the folder containing the EXE. You can select another parent folder using the GUI button. Logs are saved in the `logs` folder beside the EXE.

## Additional notes

- In the public v1.1 release, enable the option labelled “Include unused tracks” to add tracks not listed in the jukebox. This does not mean that all added tracks are unused in the game.
- Input BCSTM files are always retained. The application removes temporary conversion files.
- When you select a usable cover image, it is embedded in the metadata. If the image is unavailable, the output has no cover. Cover images are not included.
- The application contains no game data or converted music. Provide your own files that you are authorized to use.
- If the application does not start, install the [Microsoft Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).

## Credits

Code: Codex

Track naming, configuration, fixes, and other adjustments: もちち (motiti)

## Licenses

The original application code is licensed under GPL-3.0-or-later. Third-party software and materials are subject to their respective licenses.

- [LICENSE](LICENSE): application license text
- [LICENSE_SCOPE.md](LICENSE_SCOPE.md): license scope
- [THIRD_PARTY.md](THIRD_PARTY.md): third-party license notices and credits
- [BUILD_AND_REPRODUCE.md](BUILD_AND_REPRODUCE.md): build and reproduction instructions
- Inside the Windows x64 distribution ZIP: license texts and notices are included in `LICENSE_GPL-3.0.txt`, `THIRD_PARTY.md`, and `licenses/`.
- [Corresponding sources](https://github.com/motini4108n4/PSMD-jukebox-Converter/releases/tag/v1.1-source): application and third-party component sources and build materials.

Rights to game names, trademarks, music and images remain with their respective owners. This is an unofficial fan-made tool.
