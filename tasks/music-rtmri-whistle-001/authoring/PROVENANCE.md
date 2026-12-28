# Whistle–airway synchronization v2 (0.2.0)

## Source and reconstruction

Michel Belyk, Benjamin Shultz, Joao Correia, Deryk Beal and Sonja Kotz, *Whistling shares a common tongue with speech: bioacoustics from real-time MRI of the human vocal tract*, [Zenodo 5026872](https://doi.org/10.5281/zenodo.5026872), `cc-zero` (CC0-1.0). Original downloads in `materials/25_music_rtmri_whistle/`, rechecked against Zenodo:

| Archive | Bytes | MD5 |
|---|---:|---|
| video.zip | 142442199 | `02e34f98a72ef8b10d79d23e31ab0890` |
| filtered_audio.zip | 67785624 | `ea5048d7be3ce5bc5055df8ec507d5ab` |
| extracted_data.zip | 647637 | `007d75ab7d362def055792a5ba63e320` |

Use members `video/SN/whis_cont/SN_whis_cont_av.avi` and `filtered_audio/SN/SN_whis_cont_mc.wav`, replacing N by 1, 4 and 6. Copy only their basenames into two fresh isolated video and sound directories. Do not run code in the archives. Published measurement tables are not used for scoring. These are real continuous whistle glides, not synthesized audio. Each participant contributes both matched and unmatched examples.

From the task root with `$V` and `$A` set to those directories and `$MODEL` pointing to the March 2023 YuNet ONNX file:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for n in 1 4 6; do
  python3 -I authoring/calibrate.py "$V/S${n}_whis_cont_av.avi" "$A/S${n}_whis_cont_mc.wav"
done
python3 -I authoring/build.py "$V" "$A"
python3 -I authoring/audit.py "$MODEL"
python3 -I authoring/audit_scanner.py
python3 authoring/test_verifier.py
```

The build overwrites release media and test-only labels. A second build in a separate copy reproduced all 34 files and `gt.json` byte for byte (task image, NumPy 2.4.6, SciPy 1.17.1, OpenCV 5.1.0, FFmpeg). With the task mounted read-only at `/task` and its assets at `/workspace/assets` in that image, run `python -I /task/authoring/ablate.py` for the controls. Only the media go into the image, never the cut manifest, seeds, clock calibration, solution or labels.

## Time base and sampling

`calibrate.py` estimates one session clock per acquisition, **not** a per-example fit. It takes the strongest whistle-band ridge and a whole-run tongue mode, tests ±0.5 s lags on a uniform grid of three-second windows, keeps windows with ≥160 active observations and correlation >0.92 and takes the median pairwise slope and median intercept. The unadjusted AVI time base uses the individual AVI's frame rate. Rounded coefficients are frozen before extraction:

| Run | Retained windows | AVI seconds for aligned second t | Movies | Distractors |
|---|---:|---|---:|---:|
| S1 | 11 | 1.0061 t − 0.36 | 4 | 2 |
| S4 | 16 | 1.0052 t − 0.38 | 5 | 4 |
| S6 | 21 | 1.0056 t − 0.39 | 3 | 4 |

`build.py:CUTS` fixes session, WAV start `s` and displacement `d` in centiseconds. Within a run no two WAVs overlap. The movie's frame `i` is sampled at aligned time `(s−d)/100+i/16`, the WAV starts at `s/100`, so the label is `d/100`. The session clock is estimated; the task displacement on it is exact by construction. No predicted lag is written back into the labels. Candidate screening used continuity, pitch reversals, blind timing residuals and joint assignment margins. These are curated instances, not held-out estimates of accuracy on new people. The pool and movies are separately shuffled, without subject or session labels.

Each video covers 4.50 s at 16 fps. Each WAV contains 105,840 mono 16-bit samples (2.40 s at 44.1 kHz). Peak labels are computed from the **released quantized samples**: 237 symmetric Hann windows, 1,764 samples, 441 hop, 4,410-point DFT, strongest bin 90–280 inclusive (lowest on ties). Take the earliest maximum of exact 13-bin moving sums and add the window-center delay and displacement. `tests/evaluate.py` compares unrounded submitted Decimals with trusted endpoints, requiring offset in [0.10,1.80] and movie peak in [0,4.50], and inclusive errors ≤0.10 s and ≤0.12 s respectively. The budgets allow roughly 1.6 and 1.9 output frames for sampling and the imperfect relation between airway geometry and pitch.

## Removing common scanner cues and pose

* Audio: 300 ms guards and forward/backward 12th-order Butterworth SOS bandpass at 750–3200 Hz. A continuity-constrained whistle ridge drives complex demodulation. An eighth-order zero-phase 60 Hz baseband filter suppresses the off-ridge floor; restore the measured carrier, keeping the filtered recording's phase, with a compressed, 200 ms Gaussian-smoothed log envelope. Reapply the bandpass, discard guards and normalize RMS. No waveform is generated from a note sequence or a synthetic oscillator. All tracks have Hann-weighted out-of-band power below −50 dB relative to total.
* Video: `[82:130,96:144]` internal oral crop, spatial mean and contrast normalized on each raw frame. Gaussian σ=0.65 raw frames and a centered 63-tap Kaiser FIR (2.25 Hz cutoff) on the full run attenuate the five-view spiral and harmonics. Use reflected filter guards and a 26-sample windowed sinc for fractional frame positions to suppress interpolation beats. Apply independent seeded rotation uniform on [−180°,180°), optional reflection, x/y shifts up to six display pixels, gamma 0.88–1.12 and contrast 0.91–1.09. Two pose draws rejected by YuNet were redrawn. Preserve the rotated grid at 3× nearest-neighbor display scale. Four movies are mirrored. No pixel registration or shared upright pose is assumed.
* `audit.py` verified 10,213,141 bytes, only structural ISOM/neutral language and vendor fields, no provenance strings or user data, no H.264 SEI (Annex B NAL inventory checked), one silent H.264 stream per movie and 44-byte standard PCM headers. RMS 3599.9980–3600.0014 counts. Every track had 100% active windows at the audit's 0.5%-of-peak whistle magnitude threshold. Samples of all 12 movies inspected manually. YuNet `face_detection_yunet_2023mar.onnx`, SHA-256 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`, score 0.50, NMS 0.30, top-k 5000: 0 detections in 864 native and 864 bicubic 2× frames.

## Scanner audit on the final decoded files

`audit_scanner.py` measures Hilbert envelope, log spectral floor and RMS at 450 Hz as well as 16 Hz video means and absolute frame differences. Detrended, Hann-tapered pooled FFT line-to-flank ratios compare ±0.06 Hz with adjacent 0.45–1.10 Hz flanks. Test all positive multiples of 3.09, 15.43/5 and 1/0.3225 below modulation Nyquist; no line reached the +6 dB rejection threshold. At 16 fps, 15.43 Hz aliases into real slow motion, so the high-frequency test uses exact sample-time phasors rather than treating the movie as if it had a 15.43 Hz Nyquist band.

| Trace | 3.09 Hz dB | 15.43 Hz dB | Largest harmonic dB | Residual ACF at 64.5 / 322.5 ms |
|---|---:|---:|---:|---|
| Envelope | −13.66 | +0.06 | +2.96 | 0.0348 / 0.0542 |
| Spectral floor | +0.01 | −0.95 | +4.51 | 0.0616 / −0.0102 |
| RMS | −13.82 | +0.40 | +4.23 | 0.0177 / 0.0039 |
| Pixel mean | −1.29 | aliased | −1.24 | — |
| Frame difference | −2.09 | aliased | +3.55 | — |

The phase audit compensates the true cut displacements only **after** blind scanner predictions. Compare maximum phase locking across both video traces × both acoustic traces to 4,999 shuffled-pair controls. Nominal 3.09/15.43 Hz p=0.3520; reciprocal 322.5/64.5 ms p=0.4428; combined family including harmonics and resolvable subharmonics p=0.2334. No significant shared clock was detected at α=0.05. This is an empirical test of the specified leak, not a proof of exact zero power or of absence of every imaginable shortcut.

## Blind solution and controls

The reference fits a separate temporal SVD to each centered movie. The loading's radial moment identifies which sign corresponds to filling the peripheral anterior airway. This approximates the reduction in resonating volume that raises frequency in the Helmholtz model, not an exact 3-D volume measurement. It compares normalized motion and finite differences against the smoothed STFT ridge at 5 ms lag steps, then solves a rectangular maximum-weight assignment. No transfer of raw pixel coefficients across clips. A four-CPU, offline run with only solution and independently renamed assets mounted gave 12/12 after undoing both permutations, maximum timing error 0.025 s.

| Final-file control | IDs | Reward |
|---|---:|---:|
| RMS vs global difference, signed or absolute | 0/12 | 0 |
| Envelope phase vs video mean/difference, ten scanner harmonics | 0/12 | 0 |
| Unregistered pooled pixel PCA | 2/12 | 0 |
| Per-clip tongue vs pitch, greedy | 7/12 | 0 |
| Per-clip tongue vs pitch, joint; actual `solve.sh` | 12/12 | 1 |

The shell-level verifier suite passed 114 cases, including exact and 120-place perturbed boundaries, `10**400`, nested arrays, duplicate/whitespace keys, non-finite tokens and missing, oversized or non-regular files.

Harbor 0.31.0 Docker, 4 CPUs: oracle 1.000 (2.102 s agent execution; 15 s total), nop 0.000 (13 s total), zero exceptions. Oracle maximum absolute errors were 0.025 s for both fields.
