// 互动自检：站到每样东西跟前，真按键、真点按钮、真点画面，看有没有反应。node tools/play_test.mjs [手机]
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium, devices } = createRequire(import.meta.url)('playwright')
const phone = process.argv[2] === '手机'
const root = process.env.DIST || path.resolve(import.meta.dirname, '../web/dist'), type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.mp3': 'audio/mpeg' }
const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } }).listen(0)
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const cx = await b.newContext(phone ? { ...devices['iPhone 13'], deviceScaleFactor: .5 } : { viewport: { width: 400, height: 300 } }), pg = await cx.newPage()
let bad = 0
pg.on('pageerror', e => { bad++; console.log('[报错]', e.message) })
await pg.goto(`http://localhost:${srv.address().port}/?view=walk&wait=1&hold=1&autoperf=off&quality=low`)
await pg.waitForFunction(() => window.__app?.all, null, { timeout: 200000 })
await pg.evaluate(() => { window.T = 1e5; for (let i = 0; i < 3; i++) __app.tick(.05, T += 50) })
await pg.waitForTimeout(900)
// 站哪儿、看哪儿、按钮上该写什么、怎么算有反应
const L = [
  ['dog', [-2.3, .5], [-1.47, .73, -.26], '摸摸大黄', 1, a => a.acts.S.pet > .8],
  ['pick', [1.2, .35], [1.65, 1.35, -1.0], '摘石榴', 1.5, a => a.play.bag.石榴 === 1],
  ['pump', [2.05, .15], [1.7, .7, -.8], '压水', 2.6, a => a.acts.A.压水井.b.water.position.y > a.acts.A.压水井.b.water.home.y + .003],
  ['swing', [2.35, 2.25], [2.95, .8, 3.7], '荡秋千', 4, a => a.acts.S.amp > .22],
  ['beat', [4.75, 3.3], [4.3, 2.6, 3.2], '打枣', 7, a => a.play.bag.枣 >= 3],
  ['blow', [-5.0, -.9], [-5.93, .41, -.09], '拉风箱', .4, a => a.acts.S.blow > .4],
  ['tv', [-3.9, -6.9], [-3.94, 1.45, -8.0], '开电视', 1, a => a.glow.tv > .5],
  ['tv', [-3.9, -6.9], [-3.94, 1.45, -8.0], '关电视', 1, a => a.glow.tv === 0],
  ['lamp', [-1.2, -6.2], [-1.33, 1.65, -7.3], '拉灯', .6, a => a.glow.lamp === 1],
  ['lamp', [-1.2, -6.2], [-1.33, 1.65, -7.3], '关灯', .6, a => a.glow.lamp === 0],
]
for (const [i, [id, [x, z], look, word, sec, ok]] of L.entries()) {
  await pg.evaluate(([x, z, l]) => {
    const a = __app; a.walk.pos.x = x; a.walk.pos.z = z; a.walk.settle(9)
    a.look(Math.atan2(-(l[0] - x), -(l[2] - z)), Math.atan2(l[1] - 1.2, Math.hypot(l[0] - x, l[2] - z)))
    for (let i = 0; i < 2; i++) a.tick(.02, T += 20)
  }, [x, z, look])
  const at = await pg.evaluate(() => [__app.walk.pos.x, __app.walk.pos.z].map(v => v.toFixed(2)).join(' ') + ' ' + __app.at), words = await pg.evaluate(() => [...document.querySelectorAll('#acts button')].map(b => b.firstChild.textContent))
  const n = words.indexOf(word), how = n < 0 ? '没按钮' : phone || i % 2 ? '点按钮' : n ? '点按钮' : '按 E'
  if (how === '按 E') await pg.keyboard.press('KeyE')
  else if (how === '点按钮') { const q = pg.locator('#acts button').nth(n); await (phone ? q.tap() : q.click()) }
  const good = await pg.evaluate(([sec, ok]) => { const a = __app, f = eval(ok), n = Math.round(sec / .05); let hit = false; for (let i = 0; i < n; i++) { T += 50; a.acts.update(.05, T / 1000, null); a.play.update(.05, T / 1000); hit ||= f(a) } return hit }, [sec, ok.toString()])
  if (!good || n < 0) bad++
  console.log(good && n >= 0 ? '好' : '没反应', word, how, '| 站在', at, '| 按钮', words.join('、'))
}
// 点画面：大黄的头在屏幕哪儿就点哪儿，再偏 50 像素点一下
await pg.evaluate(() => { const a = __app; a.walk.pos.x = -2.3; a.walk.pos.z = .5; a.walk.settle(9); a.look(Math.atan2(-.83, .76), -.35); for (let i = 0; i < 60; i++) a.acts.update(.1, (T += 100) / 1000, null); a.tick(.02, T += 20); a.tick(.02, T += 20) })
const p = await pg.evaluate(() => { const a = __app, c = a.play.things.find(o => o.id === 'dog').at().project(a.camera); return [(c.x + 1) / 2 * innerWidth, (1 - c.y) / 2 * innerHeight] })
const was = await pg.evaluate(() => __app.acts.S.petOn)
await (phone ? pg.touchscreen.tap(p[0] + 35, p[1] - 35) : pg.mouse.click(p[0] + 35, p[1] - 35))
const tapped = await pg.evaluate(w => __app.acts.S.petOn > w, was)
if (!tapped) bad++
console.log(tapped ? '好' : '没反应', '点画面摸大黄，偏了 50 像素')
console.log(await pg.evaluate(() => document.querySelector('#bag').textContent), bad ? `有 ${bad} 处不对` : '全部通过')
await b.close(); srv.close()
process.exitCode = bad ? 1 : 0
