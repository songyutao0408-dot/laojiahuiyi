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


def compress(folder, name, out):
    env = {**os.environ, 'LD_LIBRARY_PATH': str(K / 'lib')}
    tot = 0
    keep, box = set(), pathlib.Path(folder) / 'ktx'                                    # 压过的存着，图没变就不重压
    box.mkdir(exist_ok=True)
    for f in sorted(pathlib.Path(folder).glob(f'{name}[0-9]*_*.png')):
        k = f.stem.split('_')[-1]
        o = pathlib.Path(out) / (f.stem + '.ktx2')
        was = box / (hashlib.md5(HOW[k].encode() + f.read_bytes()).hexdigest() + '.ktx2')
        if not was.exists():
            subprocess.run([str(K / 'bin' / 'ktx'), 'create', '--generate-mipmap', *HOW[k].split(), str(f), str(was)], check=True, env=env)
        shutil.copyfile(was, o)
        keep.add(o)
        tot += o.stat().st_size
        print(f'  压 {o.name} {o.stat().st_size / 1e6:.1f} MB', flush=True)
    for f in set(pathlib.Path(out).glob(f'{name}[0-9]*_*.ktx2')) - keep:
        f.unlink()
    print(f'贴图一共 {tot / 1e6:.0f} MB', flush=True)


if __name__ == '__main__':
    compress(*sys.argv[1:])
