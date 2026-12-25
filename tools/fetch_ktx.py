"""下载 Khronos 官方的贴图压缩工具 ktx（网页版用），放到 tools/ktx/（不入库）。"""
import hashlib
import pathlib
import shutil
import subprocess
import tarfile
import tempfile

V = '4.4.2'
SHA1 = 'c6b08c817f8c8dd299deccae4f2fbb8d55e9acd2'
N = f'KTX-Software-{V}-Linux-x86_64'
HERE = pathlib.Path(__file__).resolve().parent / 'ktx'

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        f = pathlib.Path(t) / 'k.tar.bz2'
        subprocess.run(['curl', '-fsSL', '-o', str(f), f'https://github.com/KhronosGroup/KTX-Software/releases/download/v{V}/{N}.tar.bz2'], check=True)
        assert hashlib.sha1(f.read_bytes()).hexdigest() == SHA1, '下载的文件对不上'
        tarfile.open(f).extractall(t, filter='data')
        shutil.rmtree(HERE, ignore_errors=True)
        shutil.move(f'{t}/{N}', HERE)
    print('好了', HERE)
