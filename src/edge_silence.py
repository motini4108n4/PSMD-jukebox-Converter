"""Trim only long contiguous edge silence on a genuine non-looping PCM16 track."""
def trim_nonloop_edges(samples, channels, sample_rate, threshold=32):
    """Return samples, removed leading/trailing frames. Preserve all-silent input."""
    if channels < 1 or sample_rate < 1 or len(samples) % channels:
        raise ValueError("invalid PCM geometry")
    frame_count = len(samples) // channels
    retain = (sample_rate + 1) // 2
    def quiet(frame):
        start = frame * channels
        return all(abs(v) <= threshold for v in samples[start:start+channels])
    lead = 0
    while lead < frame_count and quiet(lead):
        lead += 1
    if lead == frame_count:
        return samples, 0, 0
    tail = 0
    while tail < frame_count - lead and quiet(frame_count-1-tail):
        tail += 1
    drop_lead = lead-retain if lead >= sample_rate else 0
    drop_tail = tail-retain if tail >= sample_rate else 0
    if not drop_lead and not drop_tail:
        return samples, 0, 0
    return samples[drop_lead*channels:(frame_count-drop_tail)*channels], drop_lead, drop_tail
