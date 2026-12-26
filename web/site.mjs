// 打放到网上的那份：程序 + 模型，全景图压小。GitHub Pages 从这个文件夹发布
// node web/site.mjs 模型夹 输出夹
import { copyFile, mkdir, readFile, readdir, rm, stat, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { gzipSync } from 'node:zlib'
import { isSky, sky } from './sky.mjs'
process.env.VITE_SKY = 'z'
const { build } = await import('vite')
const here = import.meta.dirname, [, , models, arg] = process.argv, out = path.resolve(arg)
await rm(out, { recursive: true, force: true })
await build({ root: here, configFile: false, base: './', publicDir: false, logLevel: 'warn', build: { target: 'es2022', outDir: out, emptyOutDir: true, chunkSizeWarningLimit: 4000 } })
await mkdir(out + '/models'); await mkdir(out + '/basis')
for (const f of ['basis_transcoder.js', 'basis_transcoder.wasm']) await copyFile(`${here}/public/basis/${f}`, `${out}/basis/${f}`)
let all = 0, big = 0
for (const f of await readdir(models)) {
  const to = `${out}/models/${f}${isSky(f) ? 'z' : ''}`
  if (isSky(f)) await writeFile(to, gzipSync(sky(await readFile(`${models}/${f}`)), { level: 9 }))
  else await copyFile(`${models}/${f}`, to)
  const n = (await stat(to)).size; all += n; big = Math.max(big, n)
}
await writeFile(out + '/.nojekyll', '')          // 别让 GitHub 当博客处理
console.log(`${(all / 1e6).toFixed(0)} MB，最大的一个 ${(big / 1e6).toFixed(1)} MB → ${out}`)
