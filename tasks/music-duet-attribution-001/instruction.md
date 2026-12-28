# Four-way trumpet attack attribution

`/workspace/assets/duet.mp4` contains 20 consecutive trials. Each trial
superposes four different moments from a single trumpeter's recording.
The four valve close-ups are shuffled in a 2 by 2 grid and each remains
synchronized to its contribution to the same mono mixture. Identify panels
as displayed: `TL` top left, `TR` top right, `BL` bottom left, `BR` bottom
right. Panel identities do not carry across trials.

Each trial spans exactly 10 frames at 30000/1001 fps, or 16016 samples at
48 kHz. Trial `i` (one-based) starts at zero-based frame `10*(i-1)` and
sample `16016*(i-1)`. Reset the clock there. Within the **inclusive local
window [60, 270] ms**, each panel starts exactly one new note. These four
attacks have distinct concert pitches and distinct onset times. Ignore
notes already sounding at window start and attacks outside the window.

For each trial, report the four attacks in **chronological order**. Onset
means the start of the sounding note, not preparatory finger motion. Use
the nearest equal-tempered concert MIDI integer (A4 = 440 Hz, MIDI 69),
not transposed written trumpet pitch. Targets lie between MIDI 53 and 75.

Write `/workspace/answer.json` as a regular, non-symlink UTF-8 JSON file
without BOM, at most 65536 bytes. The top-level object must have exactly the
20 two-digit keys `01` through `20`. Each value must be an object with exactly:

* `panels`: an array containing each panel code exactly once;
* `midi`: an array of four integer pitches;
* `ms`: an array of four **trial-local** integer milliseconds satisfying
  `60 <= t1 < t2 < t3 < t4 <= 270`.

Entries at the same index describe the same attack. Use exact, case-sensitive
keys and codes without padding or duplicate keys at any level. Use JSON
integer literals, not floats, strings or booleans, for numbers. Reward is 1
only if all 20 trials have the exact panel and pitch sequences and each of
the 80 times is within **20 ms inclusive** of its corresponding annotated
onset. All other submissions score 0.
