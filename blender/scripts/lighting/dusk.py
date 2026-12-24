"""傍晚约 17:00：西南偏西的暖黄斜阳。太阳直射用 Sun 灯，天光用 Sky Texture（关掉它自带的太阳）。"""
import math

import bpy

from materials.lib import lin


def build(azimuth=46, elevation=35, sun=6.0, sky=.18, exposure=.22, color=(1.0, .80, .56)):
    """azimuth: 从正南往西偏多少度；elevation: 灯的高度（比天空里的太阳略高，免得院子全在墙影里）"""
    sc = bpy.context.scene
    w = bpy.data.worlds.new('傍晚')
    sc.world = w
    t = w.node_tree
    bg = t.nodes.get('Background') or t.nodes.new('ShaderNodeBackground')
    s = t.nodes.new('ShaderNodeTexSky')
    s.sky_type = 'MULTIPLE_SCATTERING'
    s.sun_disc = False
    s.sun_elevation = math.radians(16)
    s.sun_rotation = math.radians(180 + azimuth)
    s.aerosol_density = 2.2
    mx = t.nodes.new('ShaderNodeMix')
    mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
    mx.inputs[0].default_value = 1
    mx.inputs[7].default_value = (1.06, 1.0, .90, 1)
    t.links.new(s.outputs[0], mx.inputs[6])
    t.links.new(mx.outputs[2], bg.inputs[0])
    bg.inputs[1].default_value = sky
    l = bpy.data.lights.new('斜阳', 'SUN')
    l.energy = sun
    l.angle = math.radians(.5)
    l.color = color
    o = bpy.data.objects.new('斜阳', l)
    # 太阳在西南：灯的 -Z 指向东北偏下
    o.rotation_euler = (math.radians(90 - elevation), 0, math.radians(-azimuth))
    sc.collection.objects.link(o)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = exposure


def morning():
    """早晨八点多：太阳在东南，光白一些。看朝东的东西（厨房）用。"""
    build(azimuth=-52, elevation=33, sun=5.4, sky=.16, exposure=-.12, color=(1.0, .84, .64))


def portals():
    """门窗上的“天光口”：告诉渲染器天光从哪儿进屋，屋里噪点少。只在屋里的机位打开"""
    from core.util import LAYOUT
    H, K = LAYOUT['NORTH_HOUSE'], LAYOUT['KITCHEN']
    for o in [K['door']] + K['windows']:                              # 厨房的门窗朝东
        l = bpy.data.lights.new('天光口', 'AREA')
        l.shape, l.size, l.size_y = 'RECTANGLE', o['width'], o['height']
        l.cycles.is_portal = True
        q = bpy.data.objects.new('天光口', l)
        q.location = (K['rect']['x1'] + .02, -o['z'], K['floor'] + o.get('sill', 0) + o['height'] / 2)
        q.rotation_euler = (math.radians(90), 0, math.radians(90))
        q.hide_render = True
        bpy.context.scene.collection.objects.link(q)
    for r in H['rooms']:
        for o in [r['door']] + r['windows']:
            l = bpy.data.lights.new('天光口', 'AREA')
            l.shape, l.size, l.size_y = 'RECTANGLE', o['width'], o['height']
            l.cycles.is_portal = True
            q = bpy.data.objects.new('天光口', l)
            q.location = (o['x'], -H['rect']['z1'] + .02, H['floor'] + o.get('sill', 0) + o['height'] / 2)
            q.rotation_euler = (math.radians(90), 0, 0)
            q.hide_render = True
            bpy.context.scene.collection.objects.link(q)
