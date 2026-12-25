// 三种视角、手机竖屏各截一张，连同界面一起：node tools/web_views.mjs 输出夹
// 手机那几张真的按摇杆走、滑屏转头，看走不走得动
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium, devices } = createRequire(import.meta.url)('playwright')
const out = process.argv[2], root = path.resolve(import.meta.dirname, '../web/dist')
await mkdir(out, { recursive: true })
const type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const url = `http://localhost:${srv.address().port}/?hold=1&wait=1&autoperf=off`
const steps = (pg, n, t0 = 0) => pg.evaluate(([n, t]) => { for (let i = 0; i < n; i++) __app.tick(.05, t + i * 50) }, [n, t0])
for (const [who, opt] of [['电脑', { viewport: { width: 1280, height: 720 } }], ['手机', { ...devices['iPhone 13'], deviceScaleFactor: 2 }]]) {
  const cx = await b.newContext(opt), pg = await cx.newPage()
  pg.on('pageerror', e => console.log(who, '[报错]', e.message))
  let bytes = 0
  pg.on('response', async r => { try { bytes += (await r.body()).length } catch {} })
  const t = Date.now()
  await pg.goto(url)
  await pg.waitForFunction(() => window.__app?.all || document.querySelector('#err').textContent, null, { timeout: 280000 })
  console.log(who, '加载', ((Date.now() - t) / 1000).toFixed(0) + 's', (bytes / 1e6).toFixed(0) + ' MB', '低档', await pg.evaluate(() => __app.low), await pg.evaluate(() => document.querySelector('#err').textContent))
  await steps(pg, 3); await pg.waitForTimeout(1000)                 // 画过两帧，加载页才收起来
  for (const v of ['walk', 'orbit', 'top']) {
    await pg.click(`#views button[data-v=${v}]`)
    await steps(pg, 3)
    if (v === 'walk') await pg.waitForTimeout(700)
    await pg.screenshot({ path: `${out}/${who}_${v}.png` })
  }
  const tri = await pg.evaluate(() => { const i = __app.renderer.info; i.autoReset = false; i.reset(); __app.tick(.05, 9e3); const r = [i.render.calls, i.render.triangles]; i.autoReset = true; return r })
  console.log(who, '画几次、多少面', tri.join(' '))
  if (who === '手机') {                                           // 摇杆往前推，滑屏转头
    await pg.click('#views button[data-v=walk]')
    const s = await pg.locator('#stick').boundingBox(), c = [s.x + s.width / 2, s.y + s.height / 2]
    const at = () => pg.evaluate(() => [__app.walk.pos.x, __app.walk.pos.z, __app.yaw].map(v => +v.toFixed(2)))
    const a = await at()
    const touch = (id, type, x, y) => pg.evaluate(([id, type, x, y]) => { const e = document.elementFromPoint(x, y); window.__t ??= {}; if (type === 'pointerdown') __t[id] = e; const q = __t[id]; const cap = q.setPointerCapture; q.setPointerCapture = () => {}; q.dispatchEvent(new PointerEvent(type, { pointerId: id, clientX: x, clientY: y, bubbles: true, cancelable: true, pointerType: 'touch' })); q.setPointerCapture = cap }, [id, type, x, y])
    await touch(1, 'pointerdown', ...c); await touch(1, 'pointermove', c[0], c[1] - s.height * .45)
    await steps(pg, 40)
    const m = await at()
    await touch(2, 'pointerdown', 250, 300); await touch(2, 'pointermove', 200, 300); await steps(pg, 30)
    await touch(1, 'pointerup', ...c); await touch(2, 'pointerup', 200, 300)
    console.log('摇杆走路', a, '→', m, '→ 边走边转', await at())
    await pg.screenshot({ path: `${out}/手机_走进来.png` })
  }
  await cx.close()
}
await b.close(); srv.close()
