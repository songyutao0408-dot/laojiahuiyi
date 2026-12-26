// 看动作：一个机位连拍几帧拼成一条，凑近了查穿帮。node tools/web_acts.mjs 输出夹 机位.json [网址参数] [宽] [高]
// 机位.json：[{ "name": "大黄", "cam": [眼x,y,z, 看x,y,z], "fov": 30, "t": [从第几秒, 隔几秒, 几帧], "do": "dog"（点什么，可不写） }]
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , out, plan, query = '', w = 520, h = 420] = process.argv
const root = process.env.DIST || path.resolve(import.meta.dirname, '../web/dist'), type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
await mkdir(out, { recursive: true })
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: +w, height: +h } })
pg.on('pageerror', e => console.log('[报错]', e.message))
pg.on('console', m => { if (m.type() === 'error' || /THREE/.test(m.text())) console.log('[控制台]', m.text().slice(0, 600)) })
const T = Date.now(), L = JSON.parse(await readFile(plan))
await pg.goto(`http://localhost:${srv.address().port}/?cam=0,1.2,3,0,1,0&wait=1&hold=1&autoperf=off&${query}`)
await pg.waitForFunction(() => window.__app?.all || document.querySelector('#err').textContent, null, { timeout: 280000 })
console.log('加载', ((Date.now() - T) / 1000).toFixed(0) + 's', await pg.evaluate(() => document.querySelector('#err').textContent))
for (const s of L) {
  const [t0, dt, n] = s.t || [5, .3, 5]
  const u = await pg.evaluate(async ([s, t0, dt, n]) => {
    const a = __app, cs = []
    a.camera.fov = s.fov || 35; a.camera.updateProjectionMatrix()
    a.camera.position.set(...s.cam.slice(0, 3)); a.camera.lookAt(...s.cam.slice(3))
    const go = (from, to) => { const k = Math.max(1, Math.round((to - from) / .05)); for (let i = 1; i <= k; i++) { a.acts.update((to - from) / k, from + (to - from) * i / k, null); a.play.update((to - from) / k, from + (to - from) * i / k) } }
    go(t0 - 1.5, t0 - .001)
    if (s.do) a.play.things.find(o => o.id === s.do).go()
    const c = document.createElement('canvas'), W = innerWidth, H = innerHeight, col = Math.min(n, s.cols || 5)
    c.width = W * col; c.height = H * Math.ceil(n / col)
    for (let i = 0; i < n; i++) {
      if (i) go(t0 + (i - 1) * dt, t0 + i * dt - .001)
      a.tick(.001, (t0 + i * dt) * 1000); a.tick(.001, (t0 + i * dt) * 1000)
      if (s.rest) { a.acts.still(); a.draw ? a.draw(1) : 0 }
      c.getContext('2d').drawImage(a.renderer.domElement, (i % col) * W, Math.floor(i / col) * H, W, H)
    }
    return c.toDataURL('image/jpeg', .9)
  }, [s, t0, dt, n])
  await writeFile(`${out}/${s.name}.jpg`, Buffer.from(u.split(',')[1], 'base64'))
  console.log(s.name, ((Date.now() - T) / 1000).toFixed(0) + 's')
}
await b.close(); srv.close()
