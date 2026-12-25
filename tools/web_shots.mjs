// 一次加载，按成品图的机位连拍：node tools/web_shots.mjs 输出夹 机位,机位 [缩小几倍] [网址参数]
// 机位从 blender/scripts/scenes/whole_yard.py 的 SHOTS 里读，正好和成品图对着看
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , out, names, k = 3, query = ''] = process.argv
const root = path.resolve(import.meta.dirname, '../web/dist')
const src = await readFile(path.resolve(import.meta.dirname, '../blender/scripts/scenes/whole_yard.py'), 'utf8')
const S = {}
for (const m of src.matchAll(/^    '(\w+)': \(\(([^)]*)\), \(([^)]*)\), ([\d.]+), \((\d+), (\d+)\)(?:, [\d.]+)?(?:, ([\d.]+))?\)/gm)) {
  const n = s => s.split(',').map(Number)
  const [w, h] = [+m[5], +m[6]]
  S[m[1]] = { cam: [...n(m[2]), ...n(m[3])], w, h, fov: 2 * Math.atan(18 / +m[4] * h / Math.max(w, h)) * 180 / Math.PI, ev: +(m[7] || 0) }
}
await mkdir(out, { recursive: true })
const type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm' }
const srv = createServer(async (q, r) => {
  const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'))
  try { const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() }
}).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: 640, height: 426 } })
const said = new Set()
pg.on('console', m => { const s = m.text().slice(0, 900); if (['error', 'warning'].includes(m.type()) && !/GPU stall/.test(s) && !said.has(s.slice(0, 60)) && said.size < 6) { said.add(s.slice(0, 60)); console.log('[页面]', s) } })
pg.on('pageerror', e => console.log('[报错]', e.message))
const t0 = Date.now()
await pg.goto(`http://localhost:${srv.address().port}/?cam=0,1,0,1,1,0&hold=1&autoperf=off&${query}`)
await pg.waitForFunction(() => window.__app?.shoot || document.querySelector('#err').textContent, null, { timeout: 280000 })
console.log('加载', (Date.now() - t0) / 1000, await pg.evaluate(() => document.querySelector('#err').textContent))
await pg.addStyleTag({ content: 'body>:not(canvas){display:none!important}' })
for (const n of names.split(',')) {
  const s = S[n], t = Date.now()
  if (!s) { console.log('没有机位', n); continue }
  await pg.setViewportSize({ width: Math.round(s.w / k), height: Math.round(s.h / k) })
  const r = await pg.evaluate(([c, f, e]) => window.__app.shoot(c, f, e), [s.cam, s.fov, s.ev])
  await pg.screenshot({ path: `${out}/${n}.png` })
  console.log(n, r, (Date.now() - t) / 1000 + 's')
}
await b.close(); srv.close()
