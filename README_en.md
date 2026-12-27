# PSMD-jukebox Converter

A Windows tool to convert locally supplied, legally obtained, already-extracted BCSTM audio. No game, music or cover images are provided.

## Scope

The standard list contains 171 jukebox tracks. Enable the additional-track option to see 56 extra entries, for a total of 227. Not all extra entries are confirmed unused; some may be used in the story. Sound effects and jingles are excluded. The Japanese and English track and tag languages are independent of the UI (Japanese, English, Korean, Simplified Chinese and Traditional Chinese). The extra-track English names consist of 26 sampled GTI waveform matches, one user-provided name, 22 GTI DLC name correspondences and seven descriptive translations. These are not a proof of official PSMD titles. Double-click a row to see provenance.

## Using the tool

Select the extracted BCSTM folder and a separate destination, rescan, and choose tracks. Select WAV, FLAC, MP3 or ALAC; set loops, common loop count or target minutes, fade, workers and metadata. Loops respect source loop information. Existing output files are protected. If desired, choose your own cover image that you have permission to use. No cover image is bundled. See the log after cancelling.

The user-created UI icon is included. The track-name table includes user-provided titles, reference-based correspondences and independent translations. Independent translations are not official names. Game names, song titles, trademarks and other materials remain the rights of their respective owners. Audio conversion uses the shared bundled FFmpeg 9.1/LAME 3.100 build; tags use Mutagen 1.48.1. See THIRD_PARTY.md and the source archives for build and license information.
