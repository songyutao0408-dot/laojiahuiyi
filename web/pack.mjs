// 模型瘦身：去掉里头的贴图（另存成 ktx2 了），网格压缩。node web/pack.mjs 名字
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS } from '@gltf-transform/extensions'
import { dedup, meshopt, prune } from '@gltf-transform/functions'
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer'
import { statSync } from 'node:fs'
const f = new URL(`./public/models/${process.argv[2]}.glb`, import.meta.url).pathname
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder })
await MeshoptEncoder.ready
const d = await io.read(f), a = statSync(f).size
for (const t of d.getRoot().listTextures()) t.dispose()
await d.transform(prune({ keepAttributes: true, keepSolidTextures: true }), meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeTexcoord: 16, quantizeNormal: 10 }))
await io.write(f, d)
console.log('模型', (a / 1e6).toFixed(1), '→', (statSync(f).size / 1e6).toFixed(1), 'MB', d.getRoot().listMaterials().map(m => m.getName()).join(' '))
