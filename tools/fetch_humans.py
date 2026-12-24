"""下载 MakeHuman 官方的人体底模、变形目标、骨架权重、皮肤贴图，打包成 textures/human/human.npz（不入库）。

来源：PyPI makehuman 1.3.2（变形目标，MakeHuman Team，CC0）、npm makehuman-data 0.0.2（底模 hm08、骨架、皮肤）。
MakeHuman 官方把自带素材放成了 CC0（见 makehuman.py 的 LicenseInfo）；第三方署名的衣服、头发一概不取。
只读数据，不运行下载来的代码。
"""
import ast
import io
import json
import pathlib
import tarfile
import urllib.request
import zipfile

import numpy as np
from PIL import Image

OUT = pathlib.Path(__file__).resolve().parents[1] / 'textures' / 'human'
NPM = 'https://registry.npmjs.org/makehuman-data/-/makehuman-data-0.0.2.tgz'
PYPI = 'https://pypi.org/pypi/makehuman/1.3.2/json'
KEEP = ('macrodetails', 'armslegs', 'expression', 'eyes', 'ears', 'mouth', 'nose', 'head', 'torso', 'cheek', 'neck', 'chin', 'hip', 'forehead', 'stomach', 'eyebrows')
SKINS = {'old_male': 'old_asian_male', 'mid_male': 'middleage_asian_male', 'mid_female': 'middleage_asian_female', 'young_male': 'young_asian_male', 'young_female': 'young_asian_female'}


def get(url, cache):
    p = OUT / '下载' / cache
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        print('下载', url)
        with urllib.request.urlopen(url, timeout=300) as r:
            p.write_bytes(r.read())
    return p


def main():
    whl = next(u['url'] for u in json.load(urllib.request.urlopen(PYPI, timeout=60))['urls'] if u['filename'].endswith('.whl'))
    d = {}
    with zipfile.ZipFile(get(whl, 'makehuman.whl')) as z:
        t = np.load(io.BytesIO(z.read('makehuman/data/targets.npz')), allow_pickle=False)
        names = [f[8:-6] for f in t.files if f.endswith('.index') and f[8:].split('/')[0] in KEEP and 'african' not in f and 'caucasian' not in f]
        idx = [t[f'targets/{n}.index'] for n in names]
        vec = [t[f'targets/{n}.vector'] for n in names]
        d.update(t_name=np.array(names), t_len=np.array([len(i) for i in idx]), t_idx=np.concatenate(idx).astype('uint16'), t_vec=np.concatenate(vec).astype('int16'))
    with tarfile.open(get(NPM, 'makehuman-data.tgz')) as tar:
        read = lambda n: tar.extractfile('package/public/data/' + n).read()
        m = json.loads(read('models/human_full_size.json'))
        F = np.array(m['faces']).reshape(-1, 10)
        assert (F[:, 0] == 11).all()
        bones = [b['name'] for b in m['bones']]
        base = [b.split('____')[0] for b in bones]
        uniq = list(dict.fromkeys(base))
        ji = m['metadata']['joint_pos_idxs']
        ji = ast.literal_eval(ji) if isinstance(ji, str) else ji
        si, sw = np.array(m['skinIndices']).reshape(-1, 4), np.array(m['skinWeights'], float).reshape(-1, 4)
        d.update(V=np.array(m['vertices'], 'float32').reshape(-1, 3), F=F[:, 1:5].astype('int32'), G=F[:, 5].astype('int16'), UV=np.array(m['uvs'][0], 'float32').reshape(-1, 2), FU=F[:, 6:10].astype('int32'),
                 groups=np.array([x['DbgName'] for x in m['materials']]), bones=np.array(uniq),
                 parent=np.array([next((uniq.index(base[m['bones'][i]['parent']]) for i, b in enumerate(base) if b == u and m['bones'][i]['parent'] >= 0 and base[m['bones'][i]['parent']] != u), -1) for u in uniq]),
                 W_i=np.array([[uniq.index(base[j]) for j in r] for r in si], 'int16'), W_w=(sw / sw.sum(1, keepdims=True)).astype('float32'))
        for q in ('head', 'tail'):
            r = [ji.get(f'{u}____{q}', []) for u in uniq]
            d[f'{q}_n'], d[f'{q}_i'] = np.array([len(x) for x in r]), np.array([v for x in r for v in x], 'int32')
        for mem in tar.getmembers():
            for k, v in SKINS.items():
                if f'skins/{v}/textures/' in mem.name and mem.name.endswith('.png'):
                    im = Image.open(io.BytesIO(tar.extractfile(mem).read())).convert('RGB')
                    im.resize((2048, 2048), Image.LANCZOS).save(OUT / f'skin_{k}.png')
    np.savez_compressed(OUT / 'human.npz', **d)
    print('好了', OUT / 'human.npz', round((OUT / 'human.npz').stat().st_size / 1e6, 1), 'MB，变形目标', len(names))


if __name__ == '__main__':
    main()
