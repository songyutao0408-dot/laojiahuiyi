// 模型瘦身：去掉里头的贴图（另存成 ktx2 了），网格压缩。node web/pack.mjs 文件夹 名字,名字
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS } from '@gltf-transform/extensions'
import { dedup, meshopt, prune } from '@gltf-transform/functions'
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer'
import { statSync } from 'node:fs'
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder })
await MeshoptEncoder.ready
for (const n of process.argv[3].split(',')) {
  const f = `${process.argv[2]}/${n}.glb`
  const d = await io.read(f), a = statSync(f).size
  for (const t of d.getRoot().listTextures()) t.dispose()
  await d.transform(prune({ keepAttributes: true, keepSolidTextures: true }), meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeTexcoord: 16, quantizeNormal: 10 }))
  await io.write(f, d)
  console.log(n, (a / 1e6).toFixed(1), '→', (statSync(f).size / 1e6).toFixed(1), 'MB')
}
