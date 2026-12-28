"""Exercise the real shell entry point and both artifacts, using only stdlib."""
import copy
import json
import os
import subprocess
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1] / 'tests'
GT = json.loads((TESTS / 'gt.json').read_text())
VALID = json.dumps(GT)
CLIP = next(k for k, v in GT.items() if .3 < v['audio_offset_sec'] < 1)
TOTAL = 0


def check(work, text, expected=0, diagnostic=None):
    global TOTAL
    answer = work / 'answer.json'
    if text is not None:
        answer.write_bytes(text if isinstance(text, bytes) else text.encode())
    for name in ('report.json', 'reward.txt'):
        (work / name).unlink(missing_ok=True)
    result = subprocess.run(['bash', TESTS / 'test.sh'], timeout=5, capture_output=True,
                            env={**os.environ, 'VLE_WORKSPACE_DIR': str(work), 'VLE_LOG_DIR': str(work)})
    assert result.returncode == 0 and not result.stderr, (TOTAL, result)
    assert (work/'reward.txt').read_text() == f'{expected}\n', (TOTAL, text, expected)
    report = json.loads((work/'report.json').read_text())
    assert report['reward'] == expected
    if diagnostic:
        assert diagnostic in ' '.join(report['errors_by_clip'][CLIP]), report
    if expected:
        assert report['errors_by_clip'] == {k: [] for k in GT}
    TOTAL += 1


def replace(field, literal):
    pred = copy.deepcopy(GT)
    pred[CLIP][field] = 'REPLACE'
    return json.dumps(pred).replace('"REPLACE"', literal)


def run(work):
    answer = work / 'answer.json'
    check(work, None)
    answer.mkdir()
    check(work, None)
    answer.rmdir()
    os.mkfifo(answer)
    check(work, None)
    answer.unlink()
    answer.symlink_to(TESTS/'gt.json')
    check(work, None)
    answer.unlink()
    check(work, VALID, 1)
    check(work, VALID.ljust(65536), 1)
    for bad in ('', b'\xff', b'\xef\xbb\xbf'+VALID.encode(), VALID.ljust(65537), VALID+'{}',
                VALID[:-1], '[]', 'null', 'true', '{}', '['*4000+']'*4000, '1'*65000,
                '{"clip_13":0,'+VALID[1:], json.dumps(dict(list(GT.items())[1:])),
                VALID.replace('"audio_id"', '"audio_id":null,"audio_id"', 1),
                VALID.replace('"audio_id"', '" audio_id":null,"audio_id"', 1),
                VALID.replace('"audio_id"', '"audio_id\\u00a0"', 1),
                VALID.replace('"audio_id"', '"extra":1,"audio_id"', 1),
                VALID.replace('"clip_01"', '"clip_01":{},"clip_01"', 1),
                VALID.replace('"clip_01"', '"clip_01 ":{},"clip_01"', 1),
                VALID.replace('"clip_01"', '"clip_0\\u0031":{},"clip_01"', 1)):
        check(work, bad)
    for value in (None, [], {}, True, 'string', 17, {'audio_id': 'audio_01'}):
        check(work, json.dumps({**GT, CLIP: value}), diagnostic='invalid fields')
    for field in GT[CLIP]:
        for bad in ('null','true','false','[]','{}','NaN','Infinity','-Infinity','"0.5"',
                    '1e99999999999999999999999','1e99999999','1e-99999999','9'*12000,'-1', str(10**400), '[[[1]]]', '[{"key":[]}]'):
            check(work, replace(field,bad))
    for aid in ('audio_00','audio_23','audio_1','audio_01.wav',' '+GT[CLIP]['audio_id'],
                GT[CLIP]['audio_id']+' ', 'audio_01\x00'):
        check(work, replace('audio_id',json.dumps(aid)), diagnostic='invalid audio_id')
    used = {v['audio_id'] for v in GT.values()}
    wrong = next(f'audio_{n:02}' for n in range(1,23) if f'audio_{n:02}' not in used)
    check(work, replace('audio_id',json.dumps(wrong)), diagnostic='wrong match')
    reused = next(v['audio_id'] for k,v in GT.items() if k != CLIP)
    check(work, replace('audio_id',json.dumps(reused)), diagnostic='reused')
    for field, tol in [('audio_offset_sec','0.10'), ('peak_pitch_time_sec','0.12')]:
        with localcontext() as ctx:
            ctx.prec = 200
            for sign in (-1,1):
                edge = Decimal(str(GT[CLIP][field])) + sign*Decimal(tol)
                for delta, reward in [(0,1),(-1,1),(1,0)]:
                    value = edge + sign*delta*Decimal('1e-120')
                    check(work, replace(field,str(value)), reward)
                check(work, replace(field,f'{int(edge*100)}e-2'),1)
    for boundary in ('0.10','1.80'):
        key = min(GT, key=lambda k: abs(GT[k]['audio_offset_sec']-float(boundary)))
        for x, expected in [(float(boundary),1),(.09999999999 if boundary=='0.10' else 1.80000000001,0)]:
            pred = copy.deepcopy(GT)
            pred[key]['audio_offset_sec'] = x
            check(work,json.dumps(pred),expected)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
    print(f'PASS: {TOTAL} verifier cases')
