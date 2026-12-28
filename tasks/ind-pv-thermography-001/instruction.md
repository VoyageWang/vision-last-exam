# Photovoltaic thermal inspection

Inspect every full field `field_01.png` through `field_16.png` in `/workspace/assets/`. These are unsigned 16-bit thermal sensor images, with higher values indicating warmer areas within a frame. Views may be rotated or reflected. Locate every photovoltaic module exhibiting one of the following thermal patterns. Classify the visible pattern only; no electrical diagnosis is required.

`atlas.png` shows two contrast-stretched examples per row, from top to bottom:

- `single`: one compact hot area on a module.
- `multiple`: two or more separate compact hot areas on the same module.
- `band`: an extended warm strip across part of a module.

Report the center of the **whole affected module**, once per module, not the centers of its individual hot areas. Use pixel coordinates in the supplied orientation: the top-left pixel center is (0,0), x increases rightward and y downward. Some fields have no targets.

Write `/workspace/answer.json` as one UTF-8 JSON object of at most 65536 bytes. Its keys must be all 16 field names without extensions. Each value is a list of detections in any order, or `[]` if none. Each detection has exactly this form:

```json
{"x": <number>, "y": <number>, "kind": "<string>"}
```

Keys and class names are case-sensitive. No extra, duplicate or whitespace-padded keys. Coordinates must be finite JSON numbers (not booleans) in [0,width-1] and [0,height-1], respectively, with at most 64 fractional decimal places after exponent expansion. Reward is 1 only if every field admits a one-to-one matching of all detections to all targets of the same class within Euclidean distance **8 pixels inclusive**. Any miss, extra detection, wrong type or invalid submission scores 0.
