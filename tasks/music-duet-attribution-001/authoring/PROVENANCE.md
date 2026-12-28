# Four-way self-ensemble: provenance and checks

## Source and novelty

URMP, Li et al., CC0-1.0, https://doi.org/10.5281/zenodo.5034983.
See NOTICE for the citation and mirror revision. Only track 1 of
`05_Entertainer_tpt_tpt` is used. Each of the 80 inputs is a different
ten-frame excerpt of that single trumpet performance. No source frame is
reused. In particular there are no distinct performer, camera or microphone
identities to associate between trials. Natural variation between individual
attacks remains. This is an edited self-ensemble, not simultaneous capture.

D09, III: recover a hidden four-way mapping between acoustics and valve
kinematics. Unlike score alignment, active-instrument detection or a global
sync test, all four voices sound and every trial has 24 possible assignments.
The previous two-player version was solved offline by `gpt-6.3-astra`
(`effort=xhigh`, 20/20 in 20m13s, 48 steps) using cross-trial timbre and
camera cues. On this submitted four-way same-performer v2, offline Harbor
`0.31.0` Codex harness with `openai/gpt-6.3-astra` (`effort=xhigh`,
`web_search=0`, Docker) ran `42m43s` (`90` steps, `6.13M` input tokens /
`22.40k` output tokens) and scored **`reward = 0.0`** (`19/20` trials exact;
Trial 15 recovered all four concert MIDI pitches `[57, 67, 66, 60]` and all
four onsets within `3–13 ms <= 20 ms`, but swapped `BL` and `TL` panels).

## Solvability Reason

At 5 ms hops, compare 40 ms Hann spectra across 50 ms and find positive
changes in detunable harmonic combs for four distinct pitches.
In each 96 by 100 panel, subtract median flow in the valve ROI (x=0..49,
y=6..93) and measure the 96th percentile residual to isolate finger travel.
Score all 24 permutations using motion near each acoustic attack with a
30 ms preparatory lead and a 27 ms Gaussian width; each maximum is unique
on the delivered file (minimum log-score gap 0.158).
The 20 ms inclusive tolerance allows half an analysis window and exceeds
the observed 18 ms worst timing error; even when tolerance bands overlap,
strict chronology and exact ordered pitch and panel labels remain mandatory.

## Independent ground truth and alignment

`cuts.json` lists the four sources in screen order TL, TR, BL, BR for each
trial. `frame0` is zero-based in `Vid_05_Entertainer_tpt_tpt.mp4` and
`note_line` one-based in `Notes_1_tpt_05_Entertainer.txt`. URMP documents
left-to-right track order, synchronized audio, and per-track onset in seconds,
frequency in Hz and duration in seconds. The source audio is exclusively
`AuSep_1_tpt_05_Entertainer.wav`, not the video mix.

1. Take frames `frame0` through `frame0+9` at 30000/1001 fps. Crop a
   100x96 rectangle at (590,602) and rotate counterclockwise 90 degrees.
   For trials 03, 07, 15, 20 use (590,601); for 11, 18 use (591,602);
   for 19 use (591,600). The same rectangle applies to all four panels
   within a trial. No masks, synthetic motion, time warps or panel tints.
2. Start each excerpt at `s = nearest(frame0 * 48000 * 1001 / 30000)` in
   samples. Use 16016 samples, exactly ten frames. The selected row is the
   only onset with `60 <= 1000*onset - s/48 <= 270`. Assign its screen panel,
   nearest integer local millisecond and nearest `69 + 12*log2(Hz/440)`.
   Sort by onset and retain the corresponding permutation. No verifier-side
   rounding. All 80 source rows are distinct. Adjacent attacks are 33-85 ms
   apart and overlap for at least 60 ms. The median of the independent
   `F0s_1_tpt_05_Entertainer.txt` samples from 28 to 106 ms after each
   onset (end excluded) agrees with all 80 MIDI bins.
3. For local integer onset `u`, divide each waveform by its population
   standard deviation on samples `[48*u,48*u+3300)`. Sum in attack order,
   multiply by 0.052, apply 240-sample linear edge ramps (0 to 1 and back
   at the opposite end), quantize to nearest signed 16-bit PCM at scale
   32768 and encode mono ALAC. Independently rebuilding the mix from the
   source, labels and manifest reproduced every decoded sample. Panel
   shuffling does not affect this waveform.

The selection process screened for measurable valve travel, recovery by
the reference method and difficult whole-panel motion. It did not use the
decoder as a label source. On the final video every target has a local
residual peak of at least 0.55 pixels/frame within 41 ms of the expected
motion center, at least 1.14 times its own median. These are selected-case
checks, not a generalization estimate or a claim that every shortcut fails.

## Controls

With independent uniform panel permutations even a guesser given exact
audio transcription has probability `(1/24)^20` of a full pass, below 5%.
Run `python3 -I authoring/ablate.py .` from the task root. The global and
local comparisons use the same comb detector and assignment search. The
privileged control receives the true acoustic event list. The brightness
control pairs ranked panel luma and upper-partial fraction; it is a proxy,
not a replay of the previous model trajectory.

| Method | Correct panels /80 | Fully correct trials /20 | Reward |
| --- | ---: | ---: | ---: |
| Fixed text-only guess | 27 | 0 | 0 |
| Mono only, pitch-rank assignment | 20 | 1 | 0 |
| Luma and upper-harmonic rank | 17 | 1 | 0 |
| Whole-panel absolute differences | 29 | 2 | 0 |
| RMS-weighted correlation, shared lag search | 21 | 0 | 0 |
| Whole-panel differences with true events | 29 | 2 | 0 |
| Residual valve motion plus harmonics | 80 | 20 | 1 |

Mean absolute onset error 9.7375 ms. Docker Oracle 1.0 and NOP 0.0, both
without exceptions. The verifier passed 31 input and boundary cases.
YuNet (2023mar, threshold 0.50) returned zero hits on all 200 frames at
both native and double size. Endpoint and per-trial sheets were inspected
for faces, text and overlays. Final MP4 SHA-256:
`2b84b5ec92f105831aa97b89bebc7b64ed0f12e3d1cbbd893b67e208c3cd0f8f`.
