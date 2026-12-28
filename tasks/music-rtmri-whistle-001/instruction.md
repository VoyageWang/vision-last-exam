# Recover the whistle hidden in tongue motion

Three whistlers produced continuous pitch glides in an MRI scanner. Twelve midsagittal movies show the changing oral airway. Each clip may be independently rotated through any angle, mirrored, slightly shifted, and contrast-adjusted. These transformations stay fixed within each clip. No subject IDs are provided. The sound is missing. A smaller resonant cavity can raise the whistle frequency, but tissue motion, the constriction and the air jet do not necessarily reach extrema together. Use the acoustic pitch, not brightness or loudness, to define the peak.

In `/workspace/assets/` you have:

- `clip_01.mp4` through `clip_12.mp4`: silent 4.50 s movies, 72 frames at 16 fps, 216 × 216 pixels. Frame `i` (zero-based) is at `i/16` seconds.
- `audio_01.wav` through `audio_22.wav`: 2.40 s mono, 44,100 Hz PCM excerpts from the same three runs. Ten are distractors. Scanner noise and amplitude fluctuations have been suppressed. The WAVs have equalized RMS level.

For each movie identify the unique matching WAV, locate its start on the movie clock, and give the movie time of the highest whistle pitch **within that WAV**. No WAV can be used twice. Each matching excerpt is wholly inside its movie. Both clocks run forward at the same speed after session synchronization: `movie_time = audio_offset_sec + wav_time`. Sample zero of the WAV occurs **after** frame zero. There is no wraparound or padding.

For reproducibility, define the acoustic peak on the following smoothed ridge. Take 1,764-sample windows beginning at WAV sample `441*k`, `k = 0,...,236`. Multiply by a symmetric Hann window (both endpoints zero), zero-pad to 4,410 samples, and take the magnitude DFT. For each window choose the strongest bin from 90 through 280 inclusive (900–2800 Hz), breaking ties toward lower frequency. For each `k` from 6 through 230 inclusive average the 13 selected bin indices centered on `k`. Take the earliest `k` maximizing this mean. The WAV peak time is `(k+2)/100` seconds. Add the offset to obtain `peak_pitch_time_sec`.

## Submission

Write `/workspace/answer.json` as a single UTF-8 JSON object (regular file, at most 65,536 bytes, no BOM). Use exactly the twelve clip stems as keys. Each value is an object with exactly these three fields:

- `audio_id`: one of the 22 WAV stems as a string, without extension.
- `audio_offset_sec`: a JSON number in **[0.10, 1.80]**.
- `peak_pitch_time_sec`: a JSON number in **[0, 4.50]**, measured from movie frame zero.

Example of one entry (illustrative only; submit all twelve):

```json
{"clip_01": {"audio_id": "audio_01", "audio_offset_sec": 0.50, "peak_pitch_time_sec": 1.75}}
```

Keys and IDs must be exact, with no extra whitespace. Duplicate keys, extra fields, non-finite values, booleans or strings in place of numbers, and malformed submissions are invalid. Numbers are compared as decimals without rounding.

**Binary reward:** 1 only if the complete submission is valid, all twelve distinct matches are correct, and for every clip the absolute offset error is **≤ 0.10 s** and the absolute movie-clock peak time error is **≤ 0.12 s**. Both boundaries are inclusive. Otherwise the reward is 0.
