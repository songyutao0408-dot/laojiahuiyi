// 像真人一样按键、拖鼠标走一趟，录成视频：node tools/web_walk.mjs 输出.mp4 [宽] [高] [路线名] [网址参数]   需要 ffmpeg
// 每帧按 1/20 秒推进，不受电脑快慢影响；路线上的点是院子坐标 [x, z, 眼睛抬多少度]
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { createServer } from 'node:http'
import { readFile, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , out, w = 960, h = 540, route = '进门', query = ''] = process.argv, FPS = 20
const ROUTE = {
  进门: { from: [-9.2, 6.5], to: [[-5, 6.5, 0], [-4.4, 4.4, 2], [-2.6, 1.1, 4], [-2.7, .0, 2], [-3.41, -1.0, 3], [-3.41, -2.6, 4], [-3.75, -3.4, 2], [-3.75, -5.4, 0], [-3.4, -6.6, -4]] },
  里屋: { from: [-3.4, -6.4], to: [[-2.2, -6.21, 0], [-.4, -6.21, -4], [.2, -5.9, -6]] },
  厨房: { from: [-2.2, .4], to: [[-3.6, -.8, 0], [-5.0, -.75, -14], [-5.2, -.2, -20]] },
  东边: { from: [-1.2, .6], to: [[1.4, .3, 0], [3.75, -2.4, 4], [3.75, -5.2, -6], [4, -6.4, -8]] },
  动手: { from: [-3.6, 1.9], to: [[-2.3, 1.5, -8], [-.85, .95, -14], ['看', -1.2, -.25, -27], ['等', 24], ['按', 'KeyE', 100], [-.6, 1.3, -8], ['看', .35, -.2, -20], ['等', 90],
    [1.2, .35, 0], ['看', 1.65, -1.3, 14], ['按', 'KeyE', 24], ['按', 'KeyE', 24], ['按', 'KeyE', 24], [1.75, .4, -14], ['看', 1.75, -.8, -34], ['按', 'KeyE', 96],
    [2.2, 1.7, -4], [2.35, 2.25, 0], ['看', 3.1, 3.5, -10], ['等', 40], ['按', 'KeyE', 110], [4.3, 2.4, 4], [4.75, 3.45, 6], ['看', 4.3, 3.2, 26], ['点', '打枣', 34], ['看', 4.3, 3.4, -24], ['等', 60]] },
  屋里: { from: [-2.4, .2], to: [[-3.6, -.8, -6], [-4.3, -.85, -10], [-5.1, -.8, -14], [-5.18, -.08, -18], [-5.2, .24, -24], ['看', -6.3, -.45, -30], ['等', 40], ['按', 'KeyE', 90], [-5.18, -.3, -12], [-5.1, -.8, -4], [-3.6, -.8, 0], [-3.41, -1.0, 3], [-3.41, -2.6, 4], [-3.75, -3.4, 2], [-3.75, -5.4, 0], [-3.85, -6.9, 0], ['看', -3.95, -8.0, 4], ['等', 16],
    ['按', 'KeyE', 130], ['按', 'KeyE', 24], [-2.3, -6.21, 0], [-1.0, -6.21, -4], [-.45, -5.95, 0], ['看', -.3, -7.6, -2], ['等', 24], ['按', 'KeyE', 80]] },
  一天: { from: [-5.2, 6.4], to: [[-4.4, 4.4, 3], 'noon', [-2.6, 1.1, 4], 'dusk', [-2.7, .0, 2], [-3.41, -1.0, 3], 'night', [-3.41, -2.6, 4], [-3.75, -3.4, 2], [-3.75, -5.4, 0], [-3.4, -6.6, -4]] },      // 配 time=dawn；写着档名的地方换时间
}[route]
const root = process.env.DIST || path.resolve(import.meta.dirname, '../web/dist'), type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: +w, height: +h } })
pg.on('pageerror', e => console.log('[报错]', e.message))
// 声音也录：把发声的时间换成画面的时间，录完一次算出来
await pg.addInitScript(() => {
  const C = OfflineAudioContext
  window.__clock = 0
  window.AudioContext = class extends C {
    constructor() { super(2, 44100 * 240, 44100); window.__ac = this }
    get currentTime() { return window.__clock }
    get state() { return 'running' }
    resume() { return Promise.resolve() }
  }
})
await pg.goto(`http://localhost:${srv.address().port}/?view=walk&wait=1&hold=1&autoperf=off&${query}`)
await pg.waitForFunction(() => window.__app?.all, null, { timeout: 250000 })
await pg.evaluate(([x, z]) => { const a = __app; a.walk.pos.x = x; a.walk.pos.z = z; a.walk.settle(9) }, ROUTE.from)
const mute = out.replace(/\.mp4$/, '_无声.mp4'), wav = out.replace(/\.mp4$/, '.wav')
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mute], { stdio: ['pipe', 'inherit', 'inherit'] })
let mx = w / 2, my = h * .4, f = 0, down = false
await pg.evaluate(() => { for (let i = 0; i < 3; i++) __app.tick(1 / 20, 1e5 - 200 + i * 50) })
await pg.addStyleTag({ content: '#views,#times,#more,#acts,#note,#help,#bag{pointer-events:none}' })          // 拖鼠标别拖到按钮上
await pg.evaluate(() => {                                          // 画面只录得到院子，按钮和“兜里”照着样子画上去
  const c = document.createElement('canvas'), g = c.getContext('2d')
  window.__hot = 0
  window.__film = () => {
    const d = __app.renderer.domElement, W = c.width = d.width, H = c.height = d.height, k = H / 540
    g.drawImage(d, 0, 0)
    g.textBaseline = 'middle'; g.textAlign = 'center'
    const L = [...document.querySelectorAll('#acts button')].map(b => b.firstChild.textContent), w = L.map(t => (g.font = `600 ${19 * k}px sans-serif`, g.measureText(t).width + 52 * k))
    let x = W / 2 - (w.reduce((a, b) => a + b, 0) + 12 * k * (L.length - 1)) / 2
    L.forEach((t, i) => {
      g.fillStyle = i ? 'rgba(24,18,12,.62)' : __hot > 0 ? 'rgba(255,214,140,1)' : 'rgba(216,162,90,.94)'
      g.beginPath(); g.roundRect(x, H - 82 * k, w[i], 52 * k, 13 * k); g.fill()
      g.fillStyle = i ? '#f3e6d2' : '#24180c'; g.fillText(t, x + w[i] / 2, H - 56 * k); x += w[i] + 12 * k
    })
    __hot--
    const bag = document.querySelector('#bag')
    if (bag.classList.contains('on')) { g.font = `${15 * k}px sans-serif`; const q = g.measureText(bag.textContent).width + 28 * k; g.fillStyle = 'rgba(24,18,12,.62)'; g.beginPath(); g.roundRect(W - q - 14 * k, 14 * k, q, 36 * k, 10 * k); g.fill(); g.fillStyle = '#f3e6d2'; g.fillText(bag.textContent, W - q / 2 - 14 * k, 32 * k) }
    return c.toDataURL('image/jpeg', .93)
  }
})
await pg.waitForTimeout(900)                                      // 加载页收起来，鼠标才点得到画面
await pg.mouse.move(mx, my); await pg.mouse.down()
const shot = async () => {
  const u = await pg.evaluate(t => { __clock = t / 20; __app.tick(1 / 20, 1e5 + t * 50); return __film() }, f++)
  if (!ff.stdin.write(Buffer.from(u.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r))
}
const turn = async (want, tilt, most) => {                         // 拖鼠标把头转过去
  const [yaw, pitch] = await pg.evaluate(() => [__app.yaw, __app.pitch])
  let d = Math.atan2(Math.sin(want - yaw), Math.cos(want - yaw)), e = tilt * Math.PI / 180 - pitch
  const dx = -Math.max(-most, Math.min(most, d * .16)) / .0042, dy = -Math.max(-most, Math.min(most, e * .12)) / .0042
  mx += dx; my += dy
  if (mx < 20 || mx > w - 20 || my < 20 || my > h - 20) { await pg.mouse.up(); mx = w / 2; my = h * .4; await pg.mouse.move(mx, my); await pg.mouse.down(); mx += dx; my += dy }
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
  if (to[0] === '看' || to[0] === '等' || to[0] === '按' || to[0] === '点') {          // 站住：转头看哪儿、等几帧、按一下键再看几帧
    if (down) { down = false; await pg.keyboard.up('KeyW') }
    if (to[0] === '看') {
      const [, x, z, tilt] = to
      for (let i = 0; i < 60; i++) {
        const [px, pz] = await pg.evaluate(() => [__app.walk.pos.x, __app.walk.pos.z])
        const d = await turn(Math.atan2(-(x - px), -(z - pz)), tilt, .06)
        await shot()
        if (d < .02 && i > 20) break
      }
      continue
    }
    if (to[0] === '按') {
      console.log((f / FPS).toFixed(1) + 's', '按钮：', await pg.evaluate(() => [...document.querySelectorAll('#acts button')].map(b => b.textContent).join(' | ')))
      await pg.evaluate(() => { __hot = 6 })
      await pg.keyboard.press(to[1])
    }
    if (to[0] === '点') await pg.evaluate(w => [...document.querySelectorAll('#acts button')].find(b => b.textContent.startsWith(w))?.click(), to[1])
    for (let i = 0; i < to.at(-1); i++) await shot()
    console.log('   ', await pg.evaluate(() => document.querySelector('#bag').textContent + ' ' + JSON.stringify(__app.glow)))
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
const snd = await pg.evaluate(async sec => {
  if (!window.__ac) return null
  const b = await OfflineAudioContext.prototype.startRendering.call(__ac), n = Math.min(b.length, Math.ceil(sec * 44100)), L = b.getChannelData(0), R = b.getChannelData(1), o = new Int16Array(n * 2)
  for (let i = 0; i < n; i++) { o[i * 2] = Math.max(-1, Math.min(1, L[i])) * 32767; o[i * 2 + 1] = Math.max(-1, Math.min(1, R[i])) * 32767 }
  const u = new Uint8Array(o.buffer); let s = ''
  for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768))
  return btoa(s)
}, f / FPS)
if (snd) await writeFile(wav, Buffer.from(snd, 'base64'))
const bgm = path.resolve(import.meta.dirname, '../assets/audio/bgm.mp3')          // 跟网页里一样大小的背景音乐
await new Promise(r => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-i', mute, '-stream_loop', '-1', '-i', bgm, ...(snd ? ['-f', 's16le', '-ar', '44100', '-ac', '2', '-i', wav] : []), '-filter_complex', snd ? '[1:a]volume=.55[a];[a][2:a]amix=inputs=2:normalize=0:duration=longest[m]' : '[1:a]volume=.55[m]', '-map', '0:v', '-map', '[m]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-t', String(f / FPS), '-movflags', '+faststart', out], { stdio: 'inherit' }).on('close', r))
await rm(mute, { force: true }); await rm(wav, { force: true })
await b.close(); srv.close()
