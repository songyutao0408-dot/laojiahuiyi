// 打单文件版：程序、模型、贴图、光、解码器、音乐全装进一个 HTML，双击就能打开。
// node web/single.mjs 模型夹 输出.html [高清]          高清：贴图用原大的，给电脑看（约 240 MB）；不写就用手机那套（_s，约 114 MB）
import { mkdtemp, readFile, readdir, rm, stat } from 'node:fs/promises'
import { createWriteStream } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { gzipSync } from 'node:zlib'
import { build } from 'vite'

const here = import.meta.dirname, [, , models, out, big] = process.argv
const dir = await mkdtemp(path.join(tmpdir(), 'single-'))
await build({ root: here, configFile: false, base: './', publicDir: false, logLevel: 'warn', build: { target: 'es2022', outDir: dir, emptyOutDir: true, chunkSizeWarningLimit: 4000 } })
const js = (await readdir(path.join(dir, 'assets'))).filter(f => /^index.*\.js$/.test(f))
if (js.length !== 1) throw new Error('程序没打成一个：' + js)
const code = (await readFile(path.join(dir, 'assets', js[0]), 'utf8')).replace(/<\/script/g, '<\\/script')
let html = await readFile(path.join(dir, 'index.html'), 'utf8')
html = html.replace(/<script type="module"[^>]*><\/script>/, '').replace(/<link rel="(modulepreload|icon)"[^>]*>/g, '')
await rm(dir, { recursive: true })

// 高动态全景图：每个像素 4 个半精度数，最后一个永远是 1
const sky = b => {
  const n = b.length / 8, a = new Uint16Array(b.buffer, b.byteOffset, n * 4), o = new Uint8Array(n * 6)
  for (let c = 0; c < 3; c++) for (let i = 0, was = 0; i < n; i++) {
    const v = a[i * 4 + c], d = v - was & 65535
    if (a[i * 4 + 3] !== 15360) throw new Error('透明不是 1')
    o[c * n + i] = d & 255; o[(c + 3) * n + i] = d >> 8; was = v
  }
  return o
}
const files = [], put = async (name, f) => files.push([name, await readFile(f), (await stat(f)).size])
const all = await readdir(models)
const rank = f => /^(look|layers|yard)\.|^dusk/.test(f) ? 0 : 1
for (const f of all.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b))) if (!f.endsWith('.ktx2') || f.endsWith('_s.ktx2') === (big !== '高清')) await put(f, path.join(models, f))
for (const f of ['basis_transcoder.js', 'basis_transcoder.wasm']) await put(f, path.join(here, 'public/basis', f))
await put('bgm.mp3', path.join(here, '../assets/audio/bgm.mp3'))

const total = files.reduce((n, f) => n + f[2], 0), [head, tail] = html.split('</body>')
const w = createWriteStream(out), box = await readFile(path.join(here, 'box.js'), 'utf8')
w.write(head + `<script>\n${box}</script>\n`)
let done = 0, size = 0
for (const [name, b, n] of files) {
  const hdr = /_(sky|glass|env_\w+)\.bin$/.test(name), plain = /\.(ktx2|webp|mp3)$|^basis/.test(name)          // 解码器要当场拆，不压
  let how = '', a = b
  if (hdr) { how = 'h'; a = gzipSync(sky(b), { level: 9 }) } else if (!plain) { how = 'z'; a = gzipSync(b, { level: 9 }) }
  const t = a.toString('base64')
  done += n; size += t.length
  w.write(`<script type="text/plain" data-f="${name}" data-z="${how}">${t}</script>\n`)
  w.write(`<script>document.querySelector('#bar i').style.width='${(40 * done / total).toFixed(1)}%'</script>\n`)          // 从网上打开时，边下边走进度条
}
w.write(`<script type="module">${code}</script>\n</body>${tail}`)
await new Promise(r => w.end(r))
console.log(`${files.length} 个文件，原来 ${(total / 1e6).toFixed(0)} MB，单文件 ${(size / 1e6 + code.length / 1e6).toFixed(0)} MB → ${out}`)
