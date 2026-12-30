# -*- coding: utf-8 -*-
"""BCSTM loop expansion -- rebuild tracks the way the game plays them.

A BCSTM stores ONE loop pass: samples[loop_start:num_samples]. The game plays
the intro once and then jumps back to loop_start forever; the hardware has no
fade-out. The shipped decoder caps num_samples at the frames the file can
actually supply (the final interleave block is short), so the loop region we
have is samples[loop_start:len(samples)] -- exactly what the console plays.

Seam handling (seam_ms):
  seam_ms == 0 (default) -- HARD CUT: each pass ends on its last sample and the
      next pass begins on its first sample, the same jump the game makes. No
      overlap, so audio is never doubled or time-shifted -> no flanging and no
      level dip at the loop point.
  seam_ms > 0            -- EQUAL-POWER crossfade: the last seam_ms samples of
      a pass overlap the first seam_ms samples of the next pass with cos/sin
      ramps (constant power instead of the linear ramp's ~-6 dB dip), which
      shortens the result by seam_ms per seam.

Fade-out: a multiplicative raised-cosine ramp over the last fade_seconds of the
result, capped to ONE loop pass so the loop phase is never shifted or cut.

Output modes ("出力構成" -- see OUTPUT_MODES):
  "original"  -- audio exactly as decoded (intro + one loop pass), untouched.
  "expand"    -- intro + loop x repeats (+ optional fade-out).
  "loop_only" -- loop region only (intro dropped) x repeats (+ optional fade-out).

EXCLUDED_TRACKS are special tracks whose loop region spans the whole file
(one-shot cues / jingles); the caller passes track_no and they are never
expanded. Sample values stay Python ints in [-32768, 32767].
"""
import math

DEFAULT_REPEATS = 4
DEFAULT_FADE_SECONDS = 5.0
DEFAULT_SEAM_MS = 0.0            # 0 ms = hard cut (game-identical seam)
MAX_REPEATS = 32
MAX_PASSES = MAX_REPEATS + 1  # initial loop pass plus up to 32 additional plays
MAX_SEAM_MS = 2000.0             # crossfade length ceiling, in ms
MAX_FADE_SECONDS = 60.0

# Special tracks that are never loop-expanded (track numbers from the title
# language files): their loop region covers the entire file, so repeating them
# would replay a one-shot cue and jump audibly at the seam.
EXCLUDED_TRACKS = frozenset((11, 12, 18, 19))

OUTPUT_MODES = (
    ("\u5143\u30d5\u30a1\u30a4\u30eb\u305d\u306e\u307e\u307e (original)", "original"),
    ("\u30eb\u30fc\u30d7\u5c55\u958b (loop expanded)", "expand"),
    ("\u30eb\u30fc\u30d7\u90e8\u5206\u306e\u307f (loop only)", "loop_only"),
)
MODE_LABELS = dict((key, label) for label, key in OUTPUT_MODES)
DEFAULT_MODE = "expand"


def mode_label(mode):
    """UI label for a mode key ("expand" etc.)."""
    return MODE_LABELS.get(mode, MODE_LABELS[DEFAULT_MODE])


def is_excluded(track_no):
    """True when track_no is a special track that must not be loop-expanded."""
    try:
        return int(track_no) in EXCLUDED_TRACKS
    except (TypeError, ValueError):
        return False


def _clamp(value, low, high):
    return max(low, min(high, value))


def fade_out(samples, channels, sample_rate, fade_seconds):
    """Apply a raised-cosine fade to the end of interleaved PCM, preserving length."""
    ch = _clamp(int(channels) if channels else 1, 1, 8)
    total_frames = len(samples) // ch
    fade_frames = _clamp(int(round(_clamp(float(fade_seconds), 0.0,
                                          MAX_FADE_SECONDS) * sample_rate)),
                         0, total_frames)
    if not fade_frames:
        return samples, 0
    out = list(samples)
    fade_len = fade_frames * ch
    start = total_frames * ch - fade_len
    for k in range(fade_len):
        gain = 0.5 * (1.0 + math.cos(math.pi * k / fade_len))
        out[start + k] = int(round(out[start + k] * gain))
    return out, fade_frames


def _stats(mode, rate, repeats, channels, intro_frames, loop_frames,
           seam_frames, fade_frames, out_frames, seam_ms):
    return {
        "mode": mode,
        "repeats": repeats,
        "sample_rate": rate,
        "channels": channels,
        "intro_frames": intro_frames,
        "loop_frames": loop_frames,
        "seam_ms": seam_ms,
        "seam_frames": seam_frames,
        "seam_mode": "crossfade" if seam_frames else "hard_cut",
        "fade_seconds": (fade_frames / float(rate)) if rate else 0.0,
        "fade_frames": fade_frames,
        "out_frames": out_frames,
    }

def expand(samples, channels, sample_rate, loop_start, repeats=DEFAULT_REPEATS,
           fade_seconds=DEFAULT_FADE_SECONDS, seam_ms=DEFAULT_SEAM_MS,
           mode=DEFAULT_MODE):
    """Rebuild `samples` (flat interleaved int16 list) according to `mode`.

    Units matter here: `loop_start` is a FRAME index (as stored in BCSTM INFO),
    while `samples` is interleaved, so it holds `frames * channels` entries.
    Every frame index is multiplied by `channels` before indexing the list and
    every ramp is applied over `frames * channels` entries (all channels get
    the same curve), which is what interleaved audio wants. Stats stay in
    frames. Returns (samples_or_new_list, stats); never mutates the input.
    """
    ch = _clamp(int(channels) if channels else 1, 1, 8)
    total_frames = len(samples) // ch
    mode = mode if mode in MODE_LABELS else DEFAULT_MODE
    if mode == "original" or total_frames == 0:
        return samples, _stats("original", sample_rate, 1, ch, total_frames,
                               0, 0, 0, total_frames, 0.0)
    loop_start = _clamp(int(loop_start), 0, total_frames)
    loop_frames = total_frames - loop_start
    if loop_frames <= 0:      # nothing to loop -> keep the original audio
        return samples, _stats("original", sample_rate, 1, ch, total_frames,
                               0, 0, 0, total_frames, 0.0)
    intro_frames = 0 if mode == "loop_only" else loop_start
    passes = _clamp(int(repeats), 1, MAX_PASSES)
    seam_frames = _clamp(int(round(_clamp(float(seam_ms), 0.0, MAX_SEAM_MS)
                                  * sample_rate / 1000.0)), 0, loop_frames)
    intro_len = intro_frames * ch
    loop_len = loop_frames * ch
    seam_len = seam_frames * ch
    out_frames = intro_frames + passes * loop_frames - (passes - 1) * seam_frames
    out = [0] * (out_frames * ch)
    if intro_len:
        out[:intro_len] = samples[:intro_len]
    loop = samples[loop_start * ch:total_frames * ch]
    for i in range(passes):
        # Pass i starts while pass i-1's tail is still sounding, so its first
        # `seam_len` entries overlap that tail (pass i is advanced by seam).
        base = (intro_frames + i * (loop_frames - seam_frames)) * ch
        first = seam_len if (seam_len and i) else 0
        if first:
            tail = loop_len - seam_len
            half_pi = math.pi / 2.0
            for k in range(seam_len):
                # t is the ramp fraction (0..1 exclusive); the fading pass is the
                # LAST `seam_len` entries of `loop`, not a fraction of it.
                t = (k + 1) / (seam_len + 1.0)
                pos = base + k
                out[pos] = _clamp(
                    int(round(loop[tail + k] * math.cos(t * half_pi)
                              + loop[k] * math.sin(t * half_pi))),
                    -32768, 32767)
        out[base + first:base + loop_len] = loop[first:]
    fade_frames = _clamp(int(round(_clamp(float(fade_seconds), 0.0,
                                          MAX_FADE_SECONDS) * sample_rate)),
                         0, min(out_frames, loop_frames))
    if fade_frames:
        out, _ = fade_out(out, ch, sample_rate, fade_frames / float(sample_rate))
    return out, _stats(mode, sample_rate, passes, ch, intro_frames, loop_frames,
                       seam_frames, fade_frames, out_frames, seam_ms)

def describe(stats):
    """Human-readable summary of an expand() result for metadata comments."""
    if not stats or stats.get("mode") == "original":
        return "original audio (no loop expansion)"
    rate = stats.get("sample_rate") or 0

    def sec(frames):
        return "%.2fs" % (frames / float(rate)) if rate else "%d samples" % frames

    if stats["mode"] == "loop_only":
        head = "loop region %s x%d (intro dropped)" % (sec(stats["loop_frames"]),
                                                      stats["repeats"])
    else:
        head = "intro %s + loop %s x%d" % (sec(stats["intro_frames"]),
                                          sec(stats["loop_frames"]),
                                          stats["repeats"])
    parts = [head, "seam %s (%s)" % (stats["seam_mode"],
                                     sec(stats["seam_frames"]))]
    if stats["fade_frames"]:
        parts.append("fade-out %s" % sec(stats["fade_frames"]))
    parts.append("total %s" % sec(stats["out_frames"]))
    return "loop expansion: " + ", ".join(parts)


