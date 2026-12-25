"""拍好的低模先看一眼（不用合起来烘光）：只画正面，和网页一样，破面、贴图花一眼就看出来。

  python blender/scripts/web/peek.py 临时夹 精度 输出.png "三马车_*,自行车*" x,y,z,看向x,y,z（院子坐标） 焦距 [宽] [高]
"""
import fnmatch
import pathlib
import pickle
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

tmp, k, out, names, cam, lens = sys.argv[1:7]
w, h = (int(q) for q in (sys.argv[7:9] or (900, 600)))
bpy.ops.wm.read_factory_settings(use_empty=True)
from lighting import dusk  # noqa: E402

dusk.build()
sc = bpy.context.scene


def image(a, data):
    H, W = a.shape[:2]
    im = bpy.data.images.new('图', W, H, float_buffer=True, alpha=True)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(a[::-1].astype('float32').ravel())
    im.update()
    return im


def material(m, cut):
    M = bpy.data.materials.new('料')
    t = M.node_tree
    t.nodes.clear()
    n, l = t.nodes.new, t.links.new
    c, r, b, o, s = n('ShaderNodeTexImage'), n('ShaderNodeTexImage'), n('ShaderNodeBsdfPrincipled'), n('ShaderNodeOutputMaterial'), n('ShaderNodeSeparateColor')
    col = m['color'].astype('float32').copy()
    if not cut:
        hole = col[..., 3] < .5
        col[hole, :3] = col[~hole, :3].mean(0) if (~hole).any() else 0
    c.image, r.image = image(col, 0), image(m['orm'].astype('float32'), 1)
    nt, nm = n('ShaderNodeTexImage'), n('ShaderNodeNormalMap')
    nn = m['normal'].astype('float32').copy()
    nn[..., 3] = 1
    nt.image = image(nn, 1)
    l(nt.outputs[0], nm.inputs['Color'])
    l(nm.outputs[0], b.inputs['Normal'])
    l(c.outputs[0], b.inputs['Base Color'])
    l(r.outputs[0], s.inputs[0])
    l(s.outputs[1], b.inputs['Roughness'])
    l(s.outputs[2], b.inputs['Metallic'])
    b.inputs['Specular IOR Level'].default_value = .2
    g, tr, mx = n('ShaderNodeNewGeometry'), n('ShaderNodeBsdfTransparent'), n('ShaderNodeMixShader')
    if cut:
        l(c.outputs[1], b.inputs['Alpha'])
        l(b.outputs[0], o.inputs[0])
    else:
        l(g.outputs['Backfacing'], mx.inputs[0])
        l(b.outputs[0], mx.inputs[1])
        l(tr.outputs[0], mx.inputs[2])
        l(mx.outputs[0], o.inputs[0])
    return M


n = 0
for f in sorted((pathlib.Path(tmp) / 'pieces').glob(f'*@{k}.pkl')):
    if not any(fnmatch.fnmatch(f.name.split('@')[0], q) for q in names.split(',')):
        continue
    L, I, M = pickle.loads(f.read_bytes())
    maps = dict(M)
    for p in L + I:
        me = bpy.data.meshes.new(p['name'])
        me.from_pydata(p['V'].tolist(), [], p['F'].tolist())
        uv = p['uv'][p['F'].ravel()] if len(p['uv']) == len(p['V']) and len(p['uv']) != p['F'].size else p['uv']
        me.uv_layers.new().data.foreach_set('uv', np.asarray(uv, 'float32').ravel())
        me.shade_smooth()
        me.normals_split_custom_set(np.asarray(p['N'])[p['F'].ravel()].tolist())
        me.materials.append(material(maps[p['name']], p['cut']))
        for m in (p['M'] if 'M' in p else [np.eye(4)]):
            o = bpy.data.objects.new(p['name'], me)
            o.matrix_world = Matrix(np.asarray(m, float).tolist())
            sc.collection.objects.link(o)
        n += len(p['F']) * (len(p['M']) if 'M' in p else 1)
print('面数', n)
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -.02))
g = bpy.data.materials.new('地')
g.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.35, .27, .18, 1)
bpy.context.object.data.materials.append(g)
c = [float(q) for q in cam.split(',')]
a, b = Vector((c[0], -c[2], c[1])), Vector((c[3], -c[5], c[4]))
q = bpy.data.objects.new('相机', bpy.data.cameras.new('相机'))
q.location, q.rotation_euler, q.data.lens = a, (b - a).to_track_quat('-Z', 'Y').to_euler(), float(lens)
sc.collection.objects.link(q)
sc.camera = q
r = sc.render
r.engine, sc.cycles.device, sc.cycles.samples = 'CYCLES', 'CPU', 24
sc.cycles.use_denoising, sc.cycles.max_bounces = True, 3
sc.cycles.transparent_max_bounces = 24
r.resolution_x, r.resolution_y, r.filepath = w, h, str(pathlib.Path(out).resolve())
bpy.ops.render.render(write_still=True)
