import json
import os
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)


def panels(image):
    a = image.astype(np.float32)
    low, high = np.percentile(a, [1, 99])
    a = (a-low)/(high-low)
    g = cv2.GaussianBlur(a, (5, 5), .8)
    candidates = []
    for size in [9, 17]:
        diff = cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((size,size), np.uint8)) - g
        for threshold in [.03, .055, .09, .135, .2]:
            mask = cv2.morphologyEx((diff < threshold).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3,3),np.uint8))
            for cnt in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
                area = cv2.contourArea(cnt)
                if not 460 < area < 3400:
                    continue
                (x,y),(w,h),angle = cv2.minAreaRect(cnt)
                if h>w:
                    w,h = h,w
                    angle += 90
                extent = area/(w*h)
                if not 1.65 < w/h < 2.65 or extent < .77:
                    continue
                candidates.append([x,y,w,h,angle,extent])
    if not candidates:
        return []
    c = np.array(candidates)
    # Estimate local pitch and orientation from repeated dark module joints.
    pitch = np.median(c[:,2]); phi = np.angle(np.mean(np.exp(2j*np.radians(c[:,4]))))/2
    selected=[]
    for x,y,w,h,ang,ext in sorted(c, key=lambda b: -b[5]+.2*abs(2.1-b[2]/b[3])):
        if abs(np.sin(np.radians(ang)-phi))>.13 or not .82*pitch<w<1.2*pitch:
            continue
        if any((x-p[0])**2+(y-p[1])**2 < (.34*pitch)**2 for p in selected):
            continue
        selected.append((x,y,w,h,ang,ext))
    return selected


def patch(image, panel):
    x,y,w,h,angle,_=panel
    r=np.radians(angle)
    v,u=np.mgrid[-.44:.441:24j,-.46:.461:48j]
    X=x+w*u*np.cos(r)-h*v*np.sin(r)
    Y=y+w*u*np.sin(r)+h*v*np.cos(r)
    patch=cv2.remap(image,X.astype('f'),Y.astype('f'),cv2.INTER_LINEAR).astype('f')
    return cv2.GaussianBlur(patch,(3,3),.65)


def descriptors(image, grid):
    samples = np.stack([patch(image,p) for p in grid])
    offsets = np.median(samples,axis=(1,2))
    aligned = samples - offsets[:,None,None]
    disk=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9))
    for i,g in enumerate(samples):
        band = np.median(aligned[i,:,4:-4], axis=1)
        high = g - cv2.morphologyEx(g,cv2.MORPH_OPEN,disk)
        mask = high == cv2.dilate(high,np.ones((9,9),np.uint8))
        pp = sorted(high[mask & (aligned[i]>25)].tolist()+[0,0,0],reverse=True)
        local = g - np.median(g,axis=1,keepdims=True)
        contrast = np.minimum(local, g - np.median(g,axis=0,keepdims=True))
        m = contrast == cv2.dilate(contrast,np.ones((9,9),np.uint8))
        peaks = sorted(contrast[m].tolist()+[0,0],reverse=True)
        yield band.max(), pp[0], pp[1], peaks[0], peaks[1]


def solve(image):
    grid = panels(image)
    detections = []
    if not grid:
        return detections
    for panel, features in zip(grid, descriptors(image, grid)):
        band, top, runner_up, compact, other = features
        if band > 380 and top < 1.45 * band:
            kind = 'band'
        elif compact > 160 and top > 88:
            kind = 'multiple' if other > 90 or (runner_up > 117 and other > 63) else 'single'
        else:
            continue
        detections.append(dict(x=float(panel[0]), y=float(panel[1]), kind=kind))
    return detections


if __name__ == '__main__':
    work = Path(os.getenv('VLE_WORKSPACE_DIR', '/workspace'))
    answer = {p.stem: solve(cv2.imread(str(p), cv2.IMREAD_UNCHANGED))
              for p in sorted((work / 'assets').glob('field_*.png'))}
    (work / 'answer.json').write_text(json.dumps(answer, indent=2) + '\n')
