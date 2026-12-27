"""Rebuild in a fresh task tree from the verified SurgPose material directory."""
import configparser
import json
from pathlib import Path
import random
import struct
import subprocess
import sys

import cv2 as cv
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'environment/assets'
QUERIES = {'R1': 27, 'R2': 18, 'R4': 29, 'R6': 18}
KEYS = [3, 4, 5, 10, 11, 12]


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def clean_video(src, dest, width, height, frames):
    # Legacy implicit mp41 branding: replace whole boxes with same-sized free
    # space so the original sample offsets and video bitstream are preserved.
    data = bytearray(src.read_bytes())
    def strip(start, end):
        while start < end:
            size, tag = struct.unpack_from('>I4s', data, start)
            assert 8 <= size <= end - start
            if tag in (b'ftyp', b'udta'):
                data[start+4:start+size] = b'free' + bytes(size-8)
            elif tag == b'moov':
                strip(start+8, start+size)
            start += size
    strip(0, len(data))
    dest.write_bytes(data)
    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(dest)]))
    assert not probe['format'].get('tags')
    stream, = probe['streams']
    assert stream['codec_type'] == 'video' and stream['r_frame_rate'] == '30/1'
    assert (stream['width'], stream['height'], int(stream['nb_frames'])) == (2*width, height, frames)
    a, b = (cv.VideoCapture(str(p)) for p in (src, dest))
    for _ in range(frames):
        ok, img = a.read()
        assert ok and np.array_equal(img, b.read()[1])
    assert not b.read()[0]
    a.release()
    b.release()


def calibration(path):
    cfg = configparser.ConfigParser()
    cfg.read(path)
    cal = {'extrinsics': 'X_right = R @ X_left + T', 'units': 'mm',
           'dist_order': ['k1','k2','p1','p2','k3','k4','k5','k6'],
           'sensor_wh': [1400, 986], 'fps': 30, 'clips': {}}
    for eye in ('left', 'right'):
        g = cfg['Stereo'+eye.title()].getfloat
        cal['K_'+eye] = [[g('fc_x'), 0, g('cc_x')], [0, g('fc_y'), g('cc_y')], [0, 0, 1]]
        cal['dist_'+eye] = [g('kc_'+str(i)) for i in range(8)]
    cal['R'] = np.array([g('R_'+str(i)) for i in range(9)]).reshape(3,3).tolist()
    cal['T'] = [g('T_'+str(i)) for i in range(3)]
    cal['baseline_mm'] = float(np.linalg.norm(cal['T']))
    return cal


def geometry(uv, cal):
    rays = [cv.undistortPoints(points.reshape(-1, 2), np.array(cal['K_'+eye]),
                               np.array(cal['dist_'+eye])).reshape(-1, 2).T
            for eye, points in zip(('left','right'), uv)]
    h = cv.triangulatePoints(np.eye(3, 4), np.c_[cal['R'], cal['T']], *rays)
    xyz = (h[:3]/h[3]).T.reshape(-1, 2, 3, 3)
    assert (xyz[..., 2] > 0).all()
    a, b = xyz[:,:,1]-xyz[:,:,0], xyz[:,:,2]-xyz[:,:,0]
    angles = np.degrees(np.arctan2(np.linalg.norm(np.cross(a,b), axis=2), (a*b).sum(2)))
    mid = xyz[:,:,1:].mean(2)
    return np.linalg.norm(mid[:,0]-mid[:,1], axis=1), angles


def build(src):
    rows = json.loads((src/'final.json').read_text())
    random.Random(20261227).shuffle(rows)
    answers, audit = {}, {}
    cal = calibration(src/'000004.zip.labels/000004/StereoCalibrationDVRK.ini')
    for i, r in enumerate(rows, 1):
        key = f'clip_{i:02}'
        name, seq, first, n = r['clip'], r['source'], r['start'], r['frames']
        w, h = r['wh']
        clean_video(src/'selected'/(name+'.mp4'), ASSETS/(key+'.mp4'), w, h, n)
        d = src/(seq+'.zip.labels')/seq
        assert calibration(d/'StereoCalibrationDVRK.ini')['T'] == cal['T']
        assert (d/'StereoCalibrationDVRK.ini').read_bytes() == (src/'000004.zip.labels/000004/StereoCalibrationDVRK.ini').read_bytes()
        q = QUERIES[name]
        spec = dict(eye_width=w, eye_height=h, frame_count=n, query_frame=q, frame_0_anchors={})
        uv = []
        for eye, offset in zip(('left','right'), r['offset_xy']):
            kp = yaml.safe_load((d/f'keypoints_{eye}.yaml').read_bytes())
            p = np.array([[kp[t][k] for k in KEYS] for t in range(first,first+n)], dtype=float)
            uv.append(p)
            local = p-offset
            assert (local >= 0).all() and (local < [w,h]).all()
            spec[eye+'_offset_xy'] = offset
            spec['frame_0_anchors'][eye] = {
                tool: dict(zip(('hinge','tip_a','tip_b'), pts.tolist()))
                for tool, pts in zip(('tool_right','tool_left'), local[0].reshape(2,3,2))}
        cal['clips'][key] = spec
        clearance, angles = geometry(uv, cal)
        gap = np.linalg.norm(uv[0][:,1:3,None]-uv[0][:,None,4:6], axis=-1).min((1,2))
        j = int(gap.argmin())
        noise = np.load(src/(seq+'.npz'))['noise_median'][first+q,2:4]
        assert noise.max() < 4 and np.isclose(np.median(clearance),r['geometry_median'][4])
        answers[key] = dict(median_3d_clearance_mm=float(np.median(clearance)),
                            min_2d_left_tip_gap_px=float(gap[j]), clearance_3d_at_min_2d_mm=float(clearance[j]),
                            tool_right_jaw_angle_deg=float(angles[q,0]), tool_left_jaw_angle_deg=float(angles[q,1]))
        audit[key] = dict(source=name, sequence=seq, first_frame=first, nearest_frame=j,
                          query_frame=q, angle_sensitivity_deg=noise.tolist())
    rank = sorted(answers, key=lambda k: answers[k]['median_3d_clearance_mm'])
    save(ASSETS/'stereo_calibration.json', cal)
    save(ROOT/'tests/gt.json', dict(ranking_by_median_3d_clearance=rank, clips=answers))
    save(ROOT/'authoring/selection.json', audit)
    assert sum(p.stat().st_size for p in ASSETS.iterdir()) <= 27*2**20


if __name__ == '__main__':
    build(Path(sys.argv[1]))
