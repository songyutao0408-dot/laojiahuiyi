// 网页版走一圈，录成视频：node tools/web_walk.mjs 输出.mp4 [宽] [高] [秒]   需要 ffmpeg
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , out, w = 1280, h = 720, sec = 8] = process.argv, FPS = 20
// 机位：[x,y,z, 看向 x,y,z]，中间平滑走过去
const P = [[-.2, 1.35, 1.7, -2.9, 1.5, -4], [-.9, 1.2, .9, -2.8, 1.12, -4], [-1.1, 1.2, -.7, -2.6, .8, -3.4], [-1.9, 1.35, -1.6, -3.5, 1.4, -4], [-2.5, 1.45, -2.1, -3.75, 1.5, -4.1]]
const root = path.resolve(import.meta.dirname, '../web/dist'), type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await b.newPage({ viewport: { width: +w, height: +h } })
await pg.goto(`http://localhost:${srv.address().port}/?fov=46&cam=${P[0]}`)
await pg.waitForFunction(() => window.__app?.ready, null, { timeout: 100000 })
await pg.evaluate(() => __app.renderer.setAnimationLoop(null))
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] })
const n = FPS * sec, cr = (a, b, c, d, t) => .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
for (let i = 0; i < n; i++) {
  let s = i / (n - 1); s = s * s * (3 - 2 * s) * (P.length - 1)
  const k = Math.min(Math.floor(s), P.length - 2), t = s - k, g = j => P[Math.max(0, Math.min(P.length - 1, j))]
  const c = P[0].map((_, j) => cr(g(k - 1)[j], g(k)[j], g(k + 1)[j], g(k + 2)[j], t))
  const u = await pg.evaluate(([c, time]) => { const a = __app; a.camera.position.set(c[0], c[1], c[2]); a.camera.lookAt(c[3], c[4], c[5]); a.draw(time); return a.renderer.domElement.toDataURL('image/jpeg', .95) }, [c, i / FPS])
  if (!ff.stdin.write(Buffer.from(u.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r))
}
ff.stdin.end(); await new Promise(r => ff.on('close', r))
await b.close(); srv.close()
