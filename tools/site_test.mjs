// 放到网上那份的自检：照着 https://名字.github.io/仓库/ 的路径开，看缺不缺文件、下载多少、能不能进院子换时间
// node tools/site_test.mjs docs 图夹 [手机]
import { createServer } from 'node:http'
import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { createRequire } from 'node:module'
const { chromium, devices } = createRequire(import.meta.url)('playwright')
const [, , dir, out, who] = process.argv, sub = '/laojiahuiyi', type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.webp': 'image/webp', '.mp3': 'audio/mpeg' }
await mkdir(out, { recursive: true })
let sent = 0; const bad = []
const srv = createServer(async (q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0])
  try {
    if (!u.startsWith(sub + '/')) throw 0
    const p = path.join(dir, u.slice(sub.length).replace(/\/$/, '/index.html')), b = await readFile(p)
    sent += b.length; r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b)
  } catch { if (!/favicon/.test(u)) bad.push('缺 ' + u); r.writeHead(404); r.end() }
}).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const pg = await (await b.newContext(who === '手机' ? { ...devices['iPhone 13'], deviceScaleFactor: 1 } : { viewport: { width: 640, height: 360 } })).newPage()
pg.on('pageerror', e => bad.push('报错 ' + e.message))
pg.on('request', r => { if (/^https?:/.test(r.url()) && !r.url().startsWith('http://localhost')) bad.push('连了外面 ' + r.url()) })
const T = Date.now(), say = s => console.log(s, ((Date.now() - T) / 1000).toFixed(1) + 's', '下载', (sent / 1e6).toFixed(0) + ' MB')
await pg.goto(`http://localhost:${srv.address().port}${sub}/`)
await pg.waitForFunction(() => window.__app?.ready || document.querySelector('#err').textContent, null, { timeout: 120000 })
say('能进院子了 ' + await pg.evaluate(() => document.querySelector('#err').textContent + (__app.low ? '低画质' : '高画质')))
await pg.waitForFunction(() => window.__app.all, null, { timeout: 120000 }); say('三间屋也好了')
if (await pg.locator('#enter').isVisible()) await pg.click('#enter')
await pg.waitForTimeout(1500); await pg.screenshot({ path: `${out}/${who || '电脑'}_1.png`, timeout: 60000 })
await pg.evaluate(() => __app.setTime('night')); await pg.waitForTimeout(3000); say('换到 ' + await pg.evaluate(() => __app.time))
await pg.screenshot({ path: `${out}/${who || '电脑'}_2.png`, timeout: 60000 })
console.log(bad.length ? bad.join('\n') : '没有报错，不缺文件')
await b.close(); srv.close(); process.exit(bad.length ? 1 : 0)
