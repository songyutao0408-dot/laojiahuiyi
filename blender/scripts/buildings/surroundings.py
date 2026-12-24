"""样板阶段的临时遮挡体：厨房、院墙只按尺寸摆个大形，用来投影子、反光。正式模型到第 4 步再做。"""
from core.util import LAYOUT, box, collection
from materials import lib


def build():
    col = collection('临时_厨房和院墙')
    K = LAYOUT['KITCHEN']
    r = K['rect']
    b = lib.old_brick('临时厨房砖')
    box('厨房', r['x0'], r['x1'], -r['z1'], -r['z0'], 0, K['height'] - .1, lib.plain('临时厨房', lib.lin(166, 122, 100)), col)
    box('厨房顶', r['x0'] - .15, r['x1'] + .18, -r['z1'] - .15, -r['z0'] + .15, K['height'] - .1, K['height'], lib.cement('临时顶板'), col)
    e = lib.plain('临时土墙', lib.lin(176, 142, 100))
    for w in LAYOUT['EARTH_WALLS']:
        q = w['rect']
        box('土墙', q['x0'], q['x1'], -q['z1'], -q['z0'], 0, w['height'], e, col)
