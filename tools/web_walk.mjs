// 像真人一样按键、拖鼠标走一趟，录成视频：node tools/web_walk.mjs 输出.mp4 [宽] [高] [路线名] [网址参数]   需要 ffmpeg
// 每帧按 1/20 秒推进，不受电脑快慢影响；路线上的点是院子坐标 [x, z, 眼睛抬多少度]
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , out, w = 960, h = 540, route = '进门', query = ''] = process.argv, FPS = 20
const ROUTE = {
  进门: { from: [-9.2, 6.5], to: [[-5, 6.5, 0], [-4.4, 4.4, 2], [-2.6, 1.1, 4], [-2.7, .0, 2], [-3.41, -1.0, 3], [-3.41, -2.6, 4], [-3.75, -3.4, 2], [-3.75, -5.4, 0], [-3.4, -6.6, -4]] },
  里屋: { from: [-3.4, -6.4], to: [[-2.2, -6.21, 0], [-.4, -6.21, -4], [.2, -5.9, -6]] },
  厨房: { from: [-2.2, .4], to: [[-3.6, -.8, 0], [-5.0, -.75, -14], [-5.2, -.2, -20]] },
  东边: { from: [-1.2, .6], to: [[1.4, .3, 0], [3.75, -2.4, 4], [3.75, -5.2, -6], [4, -6.4, -8]] },
  一天: { from: [-5.2, 6.4], to: [[-4.4, 4.4, 3], 'noon', [-2.6, 1.1, 4], 'dusk', [-2.7, .0, 2], [-3.41, -1.0, 3], 'night', [-3.41, -2.6, 4], [-3.75, -3.4, 2], [-3.75, -5.4, 0], [-3.4, -6.6, -4]] },      // 配 time=dawn；写着档名的地方换时间
}[route]
const root = path.resolve(import.meta.dirname, '../web/dist'), type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: +w, height: +h } })
pg.on('pageerror', e => console.log('[报错]', e.message))
await pg.goto(`http://localhost:${srv.address().port}/?view=walk&wait=1&hold=1&autoperf=off&${query}`)
await pg.waitForFunction(() => window.__app?.all, null, { timeout: 250000 })
await pg.evaluate(([x, z]) => { const a = __app; a.walk.pos.x = x; a.walk.pos.z = z; a.walk.settle(9) }, ROUTE.from)
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] })
let mx = w / 2, my = h / 2, f = 0, down = false
await pg.mouse.move(mx, my); await pg.mouse.down()
const shot = async () => {
  const u = await pg.evaluate(t => { __app.tick(1 / 20, 1e5 + t * 50); return __app.renderer.domElement.toDataURL('image/jpeg', .93) }, f++)
  if (!ff.stdin.write(Buffer.from(u.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r))
}
const turn = async (want, tilt, most) => {                         // 拖鼠标把头转过去
  const [yaw, pitch] = await pg.evaluate(() => [__app.yaw, __app.pitch])
  let d = Math.atan2(Math.sin(want - yaw), Math.cos(want - yaw)), e = tilt * Math.PI / 180 - pitch
  const dx = -Math.max(-most, Math.min(most, d * .16)) / .0042, dy = -Math.max(-most, Math.min(most, e * .12)) / .0042
  mx += dx; my += dy
  if (mx < 20 || mx > w - 20 || my < 20 || my > h - 20) { await pg.mouse.up(); mx = w / 2; my = h / 2; await pg.mouse.move(mx, my); await pg.mouse.down(); mx += dx; my += dy }
  await pg.mouse.move(mx, my)
  return Math.abs(d)
}
const first = ROUTE.to[0]
await pg.evaluate(([y]) => __app.look(y, 0), [Math.atan2(-(first[0] - ROUTE.from[0]), -(first[1] - ROUTE.from[1]))])
for (let i = 0; i < 8; i++) await shot()
for (const to of ROUTE.to) {
  if (typeof to === 'string') {                                    // 停下脚，点一下时间按钮，等它化开
    if (down) { down = false; await pg.keyboard.up('KeyW') }
    for (let i = 0; i < 12; i++) await shot()
    await pg.evaluate(t => __app.setTime(t), to)
    for (let i = 0; i < 34; i++) await shot()
    continue
  }
  const [x, z, tilt] = to
  let stuck = 0, was = null
  for (let i = 0; i < 260; i++) {
    const [px, pz] = await pg.evaluate(() => [__app.walk.pos.x, __app.walk.pos.z])
    if (Math.hypot(x - px, z - pz) < .3) break
    const off = await turn(Math.atan2(-(x - px), -(z - pz)), tilt, .075)
    if (off < .7 !== down) { down = !down; await (down ? pg.keyboard.down('KeyW') : pg.keyboard.up('KeyW')) }
    stuck = down && was && Math.hypot(was[0] - px, was[1] - pz) < .004 ? stuck + 1 : 0
    was = [px, pz]
    if (stuck > 12) { console.log('卡住了', px.toFixed(2), pz.toFixed(2), '要去', x, z); break }
    await shot()
  }
}
if (down) await pg.keyboard.up('KeyW')
for (let i = 0; i < 24; i++) await shot()
console.log('走到', await pg.evaluate(() => [__app.walk.pos.x.toFixed(2), __app.walk.pos.z.toFixed(2), __app.at].join(' ')), f, '帧')
await pg.mouse.up()
ff.stdin.end(); await new Promise(r => ff.on('close', r))
await b.close(); srv.close()
