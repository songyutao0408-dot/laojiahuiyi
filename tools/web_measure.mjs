// 量网页里几块地方的线性亮度（全部 / 只天光），好和三维软件的数对：node tools/web_measure.mjs x,y,z,看向x,y,z 焦距 "名:x0,x1,y0,y1;…"（0..1，左上起）
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , cam, lens, boxes] = process.argv
const root = path.resolve(import.meta.dirname, '../web/dist')
const type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: 384, height: 256 } })
await pg.goto(`http://localhost:${srv.address().port}/?cam=0,1,0,1,1,0&hold=1&autoperf=off`)
await pg.waitForFunction(() => window.__app?.shoot, null, { timeout: 100000 })
const B = boxes.split(';').map(s => s.split(':')).map(([n, v]) => [n, v.split(',').map(Number)])
const r = await pg.evaluate(([cam, fov, B]) => {
  const a = __app, S = a.sun.intensity, out = {}
  for (const on of [1, 0]) {
    a.sun.intensity = on ? S : 0
    a.shoot(cam, fov, 0)
    const w = a.rt.width, h = a.rt.height, d = new Uint16Array(w * h * 4)
    a.renderer.readRenderTargetPixels(a.rt, 0, 0, w, h, d)
    for (const [n, [x0, x1, y0, y1]] of B) {
      const c = [0, 0, 0]; let k = 0
      for (let y = Math.floor((1 - y1) * h); y < (1 - y0) * h; y++) for (let x = Math.floor(x0 * w); x < x1 * w; x++, k++)
        for (let i = 0; i < 3; i++) { const v = d[(y * w + x) * 4 + i], e = v >> 10 & 31, f = v & 1023; c[i] += e ? 2 ** (e - 15) * (1 + f / 1024) : f * 2 ** -24 }
      ;(out[n] ||= {})[on ? '全' : '天光'] = c.map(q => +(q / k).toFixed(4))
    }
  }
  a.sun.intensity = S
  return out
}, [cam.split(',').map(Number), 2 * Math.atan(18 / +lens * 256 / 384) * 180 / Math.PI, B])
for (const [n, v] of Object.entries(r)) console.log(n, '全', v['全'].join(' '), '｜天光', v['天光'].join(' '), '｜太阳', v['全'].map((q, i) => +(q - v['天光'][i]).toFixed(4)).join(' '))
await b.close(); srv.close()
