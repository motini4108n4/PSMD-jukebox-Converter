# Metadata and packaging regression tests

- WAV, FLAC, MP3 and ALAC: two concurrent synthetic PCM fixtures per format. Title, artist, album, album artist, genre, track number/total, synthetic cover image and 1.75-second expanded duration were verified with Mutagen.
- Extra tracks have no fictitious jukebox track number. The default scope excludes them, and no cover is embedded by default.
- The shared sanitized audio runtime was reproduced from the matching original binaries. Eight encoded files matched the prior decoded PCM and tags; the audio corresponding-source archive was unchanged.
- Packaged GUI startup, clean close and bundled icon were verified. Catalog and configuration were unchanged.

See the top-level VALIDATION.md for V1.1 native decoder and GUI conversion checks.
