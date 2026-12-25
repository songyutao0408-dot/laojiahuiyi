// 网页版自检截图：node tools/web_shot.mjs 网址参数 输出.png [宽] [高] [等几秒]
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , query = '', out = 'shot.png', w = 960, h = 640, wait = 2] = process.argv
const root = path.resolve(import.meta.dirname, '../web/dist')
const type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm', '.mp3': 'audio/mpeg' }
const srv = createServer(async (q, r) => {
  const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'))
  try { const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() }
}).listen(0)
const url = `http://localhost:${srv.address().port}/?${query}`
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: +w, height: +h } })
const said = new Set()
pg.on('console', m => { const s = m.text().slice(0, 700); if (['error', 'warning'].includes(m.type()) && !/GPU stall/.test(s) && !said.has(s.slice(0, 60)) && said.size < 6) { said.add(s.slice(0, 60)); console.log('[页面]', s) } })
pg.on('pageerror', e => console.log('[报错]', e.message))
await pg.goto(url)
await pg.waitForFunction(() => window.__app?.ready || document.querySelector('#err').textContent, null, { timeout: 200000 })
console.log(await pg.evaluate(() => document.querySelector('#err').textContent + JSON.stringify(window.__app.renderer?.info?.render || {})))
await pg.waitForTimeout(wait * 1000)
await pg.screenshot({ path: out })
await b.close(); srv.close()
