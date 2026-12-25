"""把大图压成 KTX2：显卡直接读，不用解开，省显存。工具用 tools/fetch_ktx.py 下载。

  python blender/scripts/web/ktx.py 图所在的文件夹 名字 输出文件夹
"""
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

K = pathlib.Path(__file__).resolve().parents[3] / 'tools' / 'ktx'
HOW = {
    'color': '--format R8G8B8A8_SRGB --assign-tf srgb --encode basis-lz --clevel 2 --qlevel 255',
    'normal': '--format R8G8B8A8_UNORM --assign-tf linear --encode uastc --uastc-quality 1 --uastc-rdo --uastc-rdo-l 1 --zstd 18',
    'orm': '--format R8G8B8_UNORM --assign-tf linear --scale .5 --encode uastc --uastc-quality 1 --uastc-rdo --uastc-rdo-l 1 --zstd 18',
}


def compress(folder, names, out, small='1'):
    for n in names.split(','):
        one(folder, n, out, small == '1')


def one(folder, name, out, small):
    env = {**os.environ, 'LD_LIBRARY_PATH': str(K / 'lib')}
    tot = 0
    keep, box = set(), pathlib.Path(folder) / 'ktx'                                    # 压过的存着，图没变就不重压
    box.mkdir(exist_ok=True)
    jobs = []
    for f in sorted(pathlib.Path(folder).glob(f'{name}[0-9]*_*.png')):
        k = f.stem.split('_')[-1]
        for s in ('', '_s') if small else ('',):                                       # _s：手机用的，长宽各一半
            how = HOW[k]
            if s:
                how = how.replace('--scale .5', '--scale .25') if '--scale' in how else how + ' --scale .5'
            o = pathlib.Path(out) / (f.stem + s + '.ktx2')
            jobs.append((f, how, o, box / (hashlib.md5(how.encode() + f.read_bytes()).hexdigest() + '.ktx2')))

    def go(j):
        f, how, o, was = j
        if not was.exists():
            subprocess.run([str(K / 'bin' / 'ktx'), 'create', '--generate-mipmap', *how.split(), str(f), str(was)], check=True, env=env)
        shutil.copyfile(was, o)
        return o
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(os.environ.get('JOBS', 4))) as ex:
        for o in ex.map(go, jobs):
            keep.add(o)
            tot += o.stat().st_size * ('_s.' not in o.name)
    for f in set(pathlib.Path(out).glob(f'{name}[0-9]*_*.ktx2')) - keep:
        f.unlink()
    print(f'{name} 贴图一共 {tot / 1e6:.0f} MB', flush=True)


if __name__ == '__main__':
    compress(*sys.argv[1:])
