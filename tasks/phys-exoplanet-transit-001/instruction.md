# Recover a transit and resolve four blended stars across six pointings

A telescope was repointed five times during a single observing run. One star tracked throughout the run underwent a complete planetary transit. Use only the observations in `/workspace/assets` to reconstruct the pointing history, identify the tracked sources, separate the light of close visual pairs and measure the transit.

## Science exposures

`series.json` is a chronological array of 353 records: `frame` names the image, `t_sec` is its midpoint in seconds since the **start** of the first exposure, and `airmass` is dimensionless. All exposures last 30 s. A segment is a contiguous run at one pointing, numbered 1–6 in time order. Report the **first filename after each repointing**, in order, excluding the initial exposure.

All images are single-channel 16-bit PNGs. A numbered image has 640 rows and 160 columns. From top to bottom its four 160 × 160 planes are `L`, `8B`, `8D10`, `40000G`. Each plane contains 25 windows of 32 × 32 pixels arranged in a 5 × 5 grid. Read slots in row-major order starting at the top left. The grid is not a sky map. Corresponding windows on all four planes have the same position and orientation.

- `L`, `B` and `D10` are 3 × 3 spatial sums of native detector samples for the light, master bias and 10 s master dark **including bias**, respectively. `G` is a dimensionless, sky-derived illumination response. With storage multipliers removed, the calibrated signal is $(L-3D_{10}+2B)/G$ in ADU per binned pixel.
- If all three calibration windows in one slot are entirely zero, copy those three decoded windows from the preceding exposure at that slot. This lossless repeat encoding never crosses a segment boundary. Light samples are always literal.
- Windows follow the field in discrete crop steps of four binned pixels; the star is not necessarily at the center. Within a segment each slot tracks a fixed source and has its own fixed, unknown square symmetry (quarter turns and/or reflection). At each repointing the subset of sources, slot order and orientations can change.

## Sky catalog and plates

`catalog_sky.json` gives 45 sources, `S01`–`S45`, as tangent-plane coordinates $[\xi,\eta]$ in arcseconds with an arbitrary origin. Each segment tracks **25 distinct IDs** from this catalog. Report the ID of the tracked source in every slot of every segment. Other stars may appear in a window or plate. The nominal untransformed detector has 0.654 arcsec per binned pixel: a displacement $(u,v)$ in columns and rows maps to $0.654 R(-133.2^\circ)(u,v)^T$ on the tangent plane, with $R$ defined below.

`plate_A.png` through `plate_F.png` are six unordered 1280 × 1280 wide-field images, one per segment. Each combines the central 11 exposures of that segment (for even lengths use the later middle exposure as the center). These are calibrated, smoothed, sky-level aligned, resampled median stacks. The stored intensities are twice the stacked signal rounded to integer units, with zero outside coverage. Use the science exposures, not the plates, for photometry.

For each plate recover its segment, parity, angle and scale. Pixel coordinates $x,y$ increase rightward and downward. Set $\xi'=-\xi$ if `mirrored` is true and $\xi'=\xi$ otherwise. With an unknown translation $b$, the plate geometry is

$$\binom{x}{y}=b+\frac{s}{1.40}R(\theta)\binom{\xi'}{\eta},\qquad
R(\theta)=\begin{pmatrix}\cos\theta&-\sin\theta\\ \sin\theta&\cos\theta\end{pmatrix}.$$

`rotation_deg` is $\theta$ in $(-180,180]$ degrees and `scale_factor` is $s$ in $[0.78,1.24]$. At unit scale one plate pixel spans 1.40 arcsec. Do not report translations or individual window symmetries.

## Photometry

**Blended pairs.** The tracked primaries S33, S17, S29 and S05 have fainter companions S21, S24, S32 and S27, respectively. The companions are not separately tracked. Resolve both components in two dimensions using the empirical point-spread function (PSF) of stars in the same exposures, allowing for local changes in seeing or PSF width. Report each primary's instrumental magnitude minus that of the isolated standard S07. Use the primary alone, not the integrated blend. For each primary $p$ use **all exposures in segments tracking it**, with the identical set $T_p$ for S07:

$$\Delta m_{p,07}=-2.5\log_{10}\frac{\sum_{i\in T_p}F_{p,i}}{\sum_{i\in T_p}F_{07,i}}.$$

Here $F$ is calibrated, sky-subtracted stellar flux on a common PSF normalization, before atmospheric correction. Segment coadds are acceptable if the sums retain exposure weighting. These are observed instrumental differences, not catalog magnitudes.

**Transit.** Identify the host and measure the effective symmetric trapezoid in its differential light curve over the whole run, accounting for transparency and differential extinction. Report first contact (start of dimming), midpoint and fourth contact (end of recovery) in the `t_sec` system. The two ramps have equal duration. Depth is the positive fractional loss at the flat bottom relative to the contemporaneous out-of-transit baseline, in ppm, not a squared radius ratio.

- `longest_dead_sec`: the longest uncovered time between consecutive exposures whose midpoints both fall between first and fourth contact, inclusive. Count every recorded frame regardless of photometric quality.
- `differential_extinction_mag_per_airmass`: the signed slope, with free intercept, of instrumental magnitude **host minus S36** versus airmass for midpoints outside first and fourth contact, before extinction removal. S36 is a standard for this measurement, not a prescribed transit comparison ensemble.

## Answer and scoring

Write one UTF-8 JSON object to `/workspace/answer.json` (maximum 64 KiB). Replace the placeholders below. Include all six plate filenames, each with the four keys shown, and all six `segment_1` through `segment_6` arrays, each with exactly 25 IDs in slot order. Supply five filenames in the first array. Do not include ellipses.

```json
{
  "repointing_start_frames": ["nnn.png", "..."],
  "plate_astrometry": {
    "plate_A.png": {"segment_index": 1, "mirrored": false, "rotation_deg": 0.0, "scale_factor": 1.0},
    "...": {}
  },
  "window_assignments": {"segment_1": ["Snn", "..."], "...": []},
  "deblended_mag_diff": {
    "S33_minus_S07": 0.0, "S17_minus_S07": 0.0,
    "S29_minus_S07": 0.0, "S05_minus_S07": 0.0
  },
  "transit": {
    "transit_star_id": "Snn",
    "t_ingress_sec": 0.0, "t_mid_sec": 0.0, "t_egress_sec": 0.0,
    "transit_depth_ppm": 0.0, "longest_dead_sec": 0.0,
    "differential_extinction_mag_per_airmass": 0.0
  }
}
```

**Binary reward:** all filenames, segment indices (JSON integers 1–6, each used once), parities (JSON booleans), 150 assignments and host ID must be exact. Inclusive absolute tolerances are 0.35° per angle, 0.008 per scale, 0.012 mag per magnitude difference, 420 s per contact, 200 s for midpoint, 1500 ppm for depth, 0.05 s for uncovered time and 0.010 mag per airmass for differential extinction. Use finite JSON numbers for measurements, never strings or booleans. Missing, extra, duplicate or whitespace-padded keys are invalid.
