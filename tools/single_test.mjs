// 单文件自检：像双击那样从硬盘直接打开（file://，不开服务器、断网），看能不能进院子、进屋、换四档时间、放音乐
// node tools/single_test.mjs 单文件.html 图夹 [手机]
import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { createRequire } from 'node:module'
const { chromium, devices } = createRequire(import.meta.url)('playwright')
const [, , file, out, who] = process.argv
await mkdir(out, { recursive: true })
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
const cx = await b.newContext(who === '手机' ? { ...devices['iPhone 13'], deviceScaleFactor: 1 } : { viewport: { width: 960, height: 540 } })
await cx.setOffline(true)
const pg = await cx.newPage(), bad = [], net = []
pg.on('pageerror', e => bad.push('报错 ' + e.message))
pg.on('console', m => { if (m.type() === 'error') bad.push('控制台 ' + m.text().slice(0, 300)) })
pg.on('request', r => { if (/^https?:/.test(r.url())) net.push(r.url()) })
const T = Date.now(), s = () => ((Date.now() - T) / 1000).toFixed(1) + 's'
await pg.goto(pathToFileURL(path.resolve(file)) + '?view=walk&autoperf=off&quality=low', { timeout: 120000 })
console.log('页面读完', s())
await pg.waitForFunction(() => window.__app?.ready || document.querySelector('#err').textContent, null, { timeout: 180000 })
console.log('能进院子了', s(), await pg.evaluate(() => document.querySelector('#err').textContent))
await pg.waitForFunction(() => window.__app.all, null, { timeout: 180000 })
console.log('三间屋也好了', s())
if (await pg.locator('#enter').isVisible()) await pg.click('#enter')
await pg.waitForTimeout(2500)
await pg.screenshot({ path: `${out}/1_院子.png` })
console.log('音乐', await pg.evaluate(() => { const m = __app.sound.music; return m.el ? (m.el.paused ? '没放' : '在放') + ' ' + m.el.currentTime.toFixed(1) + '/' + m.el.duration.toFixed(0) : '没建' }))
for (const t of ['dawn', 'noon', 'night', 'dusk']) {
  await pg.evaluate(t => __app.setTime(t), t)
  await pg.waitForTimeout(3500)
  await pg.screenshot({ path: `${out}/2_${t}.png` })
  console.log('换到', t, await pg.evaluate(() => __app.time), s())
}
await pg.evaluate(() => { __app.walk.pos.x = -3.6; __app.walk.pos.z = -5.1; __app.look(0, 0) })
await pg.waitForTimeout(4000)
await pg.screenshot({ path: `${out}/3_外屋.png` })
console.log('站在', await pg.evaluate(() => __app.at), '内存', await pg.evaluate(() => (performance.memory?.usedJSHeapSize / 1e6).toFixed(0) + ' MB'))
if (net.length) bad.push('连了网：' + net.join(' '))
console.log(bad.length ? bad.join('\n') : '没有报错，没有连网')
await b.close()
process.exit(bad.length ? 1 : 0)
