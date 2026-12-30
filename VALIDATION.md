# Validation (V1.2.1; V1.1 decoder measurements retained)

## Performance and output checks

Windows x64; CPython 3.15.0, PyInstaller 6.22.3. The same 227 local BCSTM tracks and ALAC settings were used on the same PC. Before adding the optional composer tag:

| Decoder | Parallel jobs | Time |
| --- | ---: | ---: |
| Python | 4 | 253.983 s |
| Native | 4 | 77.217 s |
| Native | 8 | 76.827 s |

All 227 files matched the preceding V1.0 output by SHA-256. The packaged GUI completed the same export with 4 jobs in 78.525 s. Timings are individual measurements, not a guarantee for other systems.

## Regression tests

- 192 synthetic DSP cases: bounds, stride, extrema, cancellation and PCM fallback.
- Three additional one-loop tests matched the original complete output files.
- Three representative tracks in WAV, FLAC, MP3 and ALAC (12 files) matched the earlier implementation before adding the composer tag, including loop expansion, non-looping and excluded tracks.
- A missing DLL and an invalid DLL hash each triggered Python fallback; 3/3 ALAC files remained identical in each case.
- With the composer setting added, the same four-format GUI tests and nine CLI English/custom/none tests (21 outputs) matched decoded PCM, file names and all other tags. Five UI languages, presets and saved settings passed.

No game data, test audio, keys or cover art is included. The bundled UI icon is retained; see THIRD_PARTY.md and the tagged repository source for licenses.

## Release year metadata regression

Twenty-two representative outputs (four GUI formats, three composer presets and one non-jukebox track) retained PCM, existing tags and names; Mutagen and ffprobe confirmed 2015.
