"""Audit final decoded media, not intermediate frames. Pass the YuNet model path."""
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
import wave

import cv2
import numpy as np

assets = Path(__file__).resolve().parents[1] / 'environment' / 'assets'
model = Path(sys.argv[1])
assert hashlib.sha256(model.read_bytes()).hexdigest() == '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
cv2.setNumThreads(1)
det = cv2.FaceDetectorYN.create(str(model), '', (216, 216), .50, .3, 5000)
frames, detections = 0, [0, 0]
levels, duty = [], []
size = sum(p.stat().st_size for p in assets.iterdir())
assert size <= 18 * 1024**2
assert {p.name for p in assets.iterdir()} == ({f'clip_{i:02}.mp4' for i in range(1,13)} |
                                             {f'audio_{i:02}.wav' for i in range(1,23)})
for path in sorted(assets.iterdir()):
    info = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                                              '-show_format','-of','json',str(path)]))
    stream, = info['streams']
    data = path.read_bytes()
    assert not re.search(rb'www\.[a-z0-9-]+\.[a-z]{2,}', data, re.I), path
    for token in (b'http:', b'https:', b'exif', b'zenodo', b'5026872', b'xmp:',
                  b'lavf', b'lavc', b'x264', b's6_whis', b'encoder'):
        assert token not in data.lower(), (path, token)
    tags = info['format'].get('tags', {})
    media_tags = stream.get('tags', {})
    if path.suffix == '.wav':
        assert not tags and not media_tags and stream['codec_name']=='pcm_s16le'
        assert len(data)==44+105840*2 and data[12:16]==b'fmt ' and data[36:40]==b'data'
        with wave.open(str(path)) as f:
            assert f.getparams()[:4] == (1,2,44100,105840)
            x = np.frombuffer(f.readframes(f.getnframes()), '<i2').astype(float)
        levels.append(float(np.sqrt(np.mean(x*x))))
        w = np.lib.stride_tricks.sliding_window_view(x,1764)[::441]
        z = np.abs(np.fft.rfft(w*np.hanning(1764),4410))[:,90:281]
        duty.append(float((z.max(1) >= z.max()*.005).mean()))
        continue
    assert tags == {'major_brand':'isom','minor_version':'512','compatible_brands':'isomiso2avc1mp41'}
    assert media_tags == {'language':'und', 'vendor_id':'[0][0][0][0]'}
    assert not any(b in data for b in (b'udta', b'meta', b'uuid', b'ilst'))
    assert stream['codec_name']=='h264' and stream['avg_frame_rate']=='16/1'
    # Inspect the decoded Annex B NAL inventory, not just ffprobe tags.
    annex = subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:v:0',
                                     '-c','copy','-bsf:v','h264_mp4toannexb','-f','h264','-'])
    types = {unit[0] & 31 for unit in re.split(b'\x00\x00\x01',annex)[1:] if unit}
    assert {5,7,8} <= types and types <= {1,5,7,8,9}, (path,types)
    assert float(stream['duration'])==4.50
    cap = cv2.VideoCapture(str(path))
    count = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        count += 1
        assert frame.shape == (216,216,3)
        for i, scale in enumerate((1,2)):
            img = frame if scale==1 else cv2.resize(frame,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
            det.setInputSize((img.shape[1],img.shape[0]))
            faces = det.detect(img)[1]
            detections[i] += 0 if faces is None else len(faces)
    cap.release()
    assert count == 72
    frames += count
print(json.dumps(dict(bytes=size, frames=frames, faces_1x_2x=detections,
                      rms=[min(levels), max(levels)], duty=[min(duty), max(duty)],
                      metadata='structural fields only'),indent=2))
assert max(detections)==0 and max(abs(y-3600) for y in levels)<.01 and min(duty)>.90
