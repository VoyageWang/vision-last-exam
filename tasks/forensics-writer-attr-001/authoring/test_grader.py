"""Exercise the real verifier with valid, incorrect and malformed submissions."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
gt = json.loads((root/'tests/gt.json').read_text())
a, b = gt.keys()
i, j = list(gt[a])[:2]
unused = sorted({f'natural_{k:02d}' for k in range(1,29)}-set(gt[a].values()))[0]
text = json.dumps(gt)


def change(value):
    return {**gt, a: {**gt[a], i: value}}


def dup(key, extra):
    return text.replace(json.dumps(key)+':', json.dumps(extra)+': null, '+json.dumps(key)+':', 1)


with TemporaryDirectory() as tmp:
    path = Path(tmp)/'answer.json'
    logs = Path(tmp)/'logs'
    env = dict(os.environ, VLE_WORKSPACE_DIR=tmp, VLE_LOG_DIR=str(logs))
    counts = [0, 0]

    def run(label, expected=0):
        result = subprocess.run(['bash', str(root/'tests/test.sh')], env=env, timeout=10,
                                check=True, capture_output=True, text=True)
        assert (logs/'reward.txt').read_text().strip() == str(expected), (label,result.stdout)
        report = json.loads((logs/'report.json').read_text())
        assert report['reward'] == expected, label
        counts[expected] += 1
        if label in ('NN','Hungarian','Shared','shared wrong set','swap'):
            print(label,report)

    def check(label, obj, expected=0):
        if not isinstance(obj, (str,bytes)):
            obj = json.dumps(obj)
        path.write_bytes(obj if isinstance(obj, bytes) else obj.encode())
        run(label, expected)

    run('missing')
    path.symlink_to(root/'tests/gt.json')
    run('symlink')
    path.unlink()
    os.mkfifo(path)
    run('pipe')
    path.unlink()
    path.mkdir()
    run('directory')
    path.rmdir()
    for bad in ('', '{', b'\xff', '[]', 'null', text+'{}', 'NaN', 'Infinity', '-Infinity',
                '['*3000+']'*3000, text.ljust(65537), {a:gt[a]}, {**gt,'extra':{}},
                {**gt,a:[]}, {**gt,a:{k:v for k,v in gt[a].items() if k!=i}},
                {**gt,a:{**gt[a],'blockcaps_17':unused}}):
        check('format',bad)
    for key in (a,i):
        for collision in (key,' '+key,key+'\t',key+' '):
            check('duplicate',dup(key,collision))
        check('padded',text.replace(json.dumps(key),json.dumps(' '+key)))
    for value in (None,True,5,{},[],float('nan'),float('inf'),'natural_00','natural_29',
                  'natural_1','natural_001',' natural_01',gt[a][j],unused):
        check('destination',change(value))
    swapped = change(gt[a][j])
    swapped[a][j] = gt[a][i]
    check('swap',swapped)
    check('shared wrong set',{key:{k:unused if v==gt[a][i] else v for k,v in row.items()}
                              for key,row in gt.items()})
    for method in ('NN','Hungarian','Shared'):
        check(method,(Path(sys.argv[1])/(method+'.json')).read_bytes())
    check('correct',gt,1)
    check('64 KiB boundary',text.ljust(65536),1)
    check('different order',{b:gt[b],a:gt[a]},1)
    print('PASS: negative, positive',counts)
