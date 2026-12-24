"""下载场景用的扫描贴图和毛笔字体（都不进仓库，随时能重新下载）。

用法：python tools/fetch_textures.py
来源和许可见 textures/SOURCES.md
"""
import concurrent.futures as cf
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1] / 'textures'
# 贴图名: 需要的通道（diff 颜色 / disp 起伏 / rough 粗糙度）
POLYHAVEN = {
    'dirt_floor': ['diff', 'disp', 'rough'],        # 夯实的黄土地
    'brown_mud_dry': ['diff', 'disp'],              # 地上的碎土
    'cracked_red_ground': ['diff', 'disp'],         # 砖面的颗粒
    'scuffed_cement': ['diff', 'disp'],             # 砖缝灰
    'white_plaster_02': ['diff', 'disp', 'rough'],  # 石灰、大白
    'white_plaster_rough_01': ['diff', 'disp'],     # 石灰面的粗糙起伏
    'dirty_concrete': ['diff', 'disp', 'rough'],    # 水泥勒脚、过梁
    'rough_wood': ['diff', 'disp', 'rough'],        # 旧木头的纹理
    'brown_planks_09': ['diff'],                    # 木板颜色
    'bark_brown_01': ['diff', 'disp', 'rough'],     # 泡桐树皮
    'excavated_soil_wall': ['diff', 'disp'],        # 夯土墙
    'clay_plaster': ['diff', 'disp'],               # 抹的泥灰
    'brown_mud_02': ['diff', 'disp'],               # 猪圈的烂泥
    'rusty_metal_03': ['diff', 'disp'],             # 铁锈
    'rock_surface': ['diff', 'disp'],               # 青石
    'hessian_230': ['diff', 'disp'],                # 粗布、麻袋
}
RES = '2k'
FONT = 'https://raw.githubusercontent.com/google/fonts/main/ofl/mashanzheng/MaShanZheng-Regular.ttf'
FONT2 = 'https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf'      # 车厢上的黑体字、印刷字


def get(job):
    url, dst = job
    if dst.exists() and dst.stat().st_size > 1000:
        return f'已有 {dst.name}'
    req = urllib.request.Request(url, headers={'User-Agent': 'asset-fetch/1.0'})
    with urllib.request.urlopen(req, timeout=120) as r:
        dst.write_bytes(r.read())
    return f'下载 {dst.name} {dst.stat().st_size // 1024} KB'


def main():
    (ROOT / 'polyhaven').mkdir(parents=True, exist_ok=True)
    (ROOT / 'fonts').mkdir(parents=True, exist_ok=True)
    jobs = [(f'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/{RES}/{n}/{n}_{c}_{RES}.jpg',
             ROOT / 'polyhaven' / f'{n}_{c}.jpg') for n, cs in POLYHAVEN.items() for c in cs]
    jobs.append((FONT, ROOT / 'fonts' / 'MaShanZheng-Regular.ttf'))
    jobs.append((FONT2, ROOT / 'fonts' / 'NotoSansSC.ttf'))
    with cf.ThreadPoolExecutor(8) as ex:
        for line in ex.map(get, jobs):
            print(line)


if __name__ == '__main__':
    main()
