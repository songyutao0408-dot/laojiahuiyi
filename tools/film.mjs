// 录成片：镜头照着 tools/film_route.js 一帧一帧走，画多慢都行，放出来是流畅的
//   node tools/film.mjs 夹 看 [宽 高 每几帧 从 到]     空跑一遍，隔几帧存一张小图；顺带报哪儿撞了墙、哪样互动没够着
//   node tools/film.mjs 夹 样                         小样：640×360、每秒 15 帧，看路线和快慢，一刻钟
//   node tools/film.mjs 夹 录 [从 到]                 正片：1920×1080、每秒 30 帧、高画质，两份并着录，五六个小时；断了再跑一遍就接着录
//   node tools/film.mjs 夹 声                         只算声音，存成 夹/声.wav
//   node tools/film.mjs 夹 合 出.mp4 [压多狠 宽]       把录好的几段接起来，配上声音和背景音乐
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { createServer } from 'node:http'
import { existsSync } from 'node:fs'
import { mkdir, readdir, readFile, rename, writeFile } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = createRequire(import.meta.url)('playwright')
const [, , out, job, ...rest] = process.argv, N = rest.map(Number), SEG = 150
const here = import.meta.dirname, root = process.env.DIST || path.resolve(here, '../docs'), type = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }
await mkdir(out, { recursive: true })
const run = (cmd, args, input) => new Promise((ok, no) => { const p = spawn(cmd, args, { stdio: [input ? 'pipe' : 'ignore', 'inherit', 'inherit'] }); p.on('close', c => c ? no(new Error(cmd + ' 出错 ' + c)) : ok()); if (input) input(p) })

const srv = createServer(async (q, r) => { try { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')); const b = await readFile(p); r.writeHead(200, { 'content-type': type[path.extname(p)] || 'application/octet-stream' }); r.end(b) } catch { r.writeHead(404); r.end() } })
async function open(W, H, quality) {
  if (!srv.listening) await new Promise(r => srv.listen(0, r))
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
  const pg = await b.newPage({ viewport: { width: W, height: H } })
  pg.setDefaultTimeout(0)
  pg.on('pageerror', e => console.log('[报错]', e.message)); pg.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log('[台]', m.text()))
  await pg.addInitScript(() => {                                   // 随机数、钟点、声音都跟着片子走：不管从哪一帧接着录，画出来都一样
    let s = 20261227
    Math.random = () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 }
    window.__seed = v => { s = v }
    window.__clock = 0
    const D = Date, day = new D(1992, 8, 12, 17, 2, 0).getTime()
    window.Date = class extends D { constructor(...a) { a.length ? super(...a) : super(day + __clock * 1000) } static now() { return D.now() } }
    const C = OfflineAudioContext
    window.AudioContext = class extends C { constructor() { super(2, 44100 * 480, 44100); window.__ac = this } get currentTime() { return __clock } get state() { return 'running' } resume() { return Promise.resolve() } }
  })
  await pg.goto(`http://localhost:${srv.address().port}/?view=walk&wait=1&hold=1&autoperf=off&quality=${quality}&time=dusk`)
  await pg.waitForFunction(() => window.__app?.all, null, { timeout: 400000 })
  await pg.addScriptTag({ content: await readFile(path.join(here, 'film_route.js'), 'utf8') })
  await pg.evaluate(async small => { film.slow = small; document.querySelector('#load').style.display = 'none'; dispatchEvent(new Event('pointerdown')); await film.start() }, W < 1200)          // 画面小就不用先画深浅，反而慢
  return { pg, close: () => b.close() }
}
const png = u => Buffer.from(u.split(',')[1], 'base64')

if (job === '看' || job === '声') {
  const see = job === '看', every = see ? N[2] || 30 : 300, a = N[3] || 0, z = N[4] || 1e9, { pg, close } = await open(see ? N[0] || 480 : 64, see ? N[1] || 270 : 36, process.env.QUALITY || 'low')
  let f = 0
  for (;;) {
    const r = await pg.evaluate(async ([n, draw]) => { for (let i = 0; i < n; i++) if (!await film.step(draw && i >= n - 3)) return { end: film.f }; return { u: draw && film.shot('image/jpeg', .9) } }, [every, see && f + every > a && f < z])
    if (r.end) { f = r.end; break }
    f += every
    if (r.u) await writeFile(`${out}/看_${String(f).padStart(5, '0')}.jpg`, png(r.u))
    if (see && f > z) break
  }
  console.log(await pg.evaluate(() => film.log.join('\n')) + `\n一共 ${f} 帧 ${(f / 30).toFixed(1)} 秒`)
  if (!see) {
    await writeFile(`${out}/声.raw`, Buffer.from(await pg.evaluate(async sec => {
      const b = await OfflineAudioContext.prototype.startRendering.call(__ac), n = Math.ceil(sec * 44100), L = b.getChannelData(0), R = b.getChannelData(1), o = new Int16Array(n * 2)
      for (let i = 0; i < n; i++) { o[i * 2] = Math.max(-1, Math.min(1, L[i])) * 32767; o[i * 2 + 1] = Math.max(-1, Math.min(1, R[i])) * 32767 }
      const u = new Uint8Array(o.buffer); let s = ''
      for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768))
      return btoa(s)
    }, f / 30), 'base64'))
    await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 's16le', '-ar', '44100', '-ac', '2', '-i', `${out}/声.raw`, `${out}/声.wav`])
  }
  await close()
}

if (job === '录' || job === '样') {
  const rec = job === '录', [W, H] = rec ? [1920, 1080] : [640, 360], every = rec ? 1 : 2, name = f => `${out}/段_${String(f).padStart(5, '0')}.mp4`
  const first = N[0] || 0, last = N[1] || 1e9, t0 = Date.now()
  let next = first, end = last, done = 0
  const back = []                                                  // 录坏了要重来的段
  const take = () => { if (back.length) return back.shift(); while (next < end && existsSync(name(next))) next += SEG; if (next >= end) return null; next += SEG; return next - SEG }
  const crew = async who => {                                      // 一个浏览器从头往后走，轮到自己的就画，别人的空跑过去
    let win = null, at = 0, bad = 0
    for (let a; (a = take()) !== null;) {
      const z = Math.min(a + SEG, last), t1 = Date.now(), tmp = name(a) + '.半.mp4'
      let n = 0, over = false, p = null
      try {
        if (win && at > a) { await win.close(); win = null }          // 只能往前走，要退回去就重开
        win ||= await open(W, H, rec ? 'high' : 'low')
        if (!await win.pg.evaluate(async to => { while (film.f < to) if (!await film.step(film.f >= to - 4 || film.f >= to - 44 && film.f - film.cut < 44)) return false; return true }, a)) { end = Math.min(end, a); break }          // 头几帧画了不存：影子的底子、换时间的化开都得接上
        at = z
        p = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-r', String(30 / every), '-c:v', 'png', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', rec ? '10' : '20', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', tmp], { stdio: ['pipe', 'inherit', 'inherit'] })
        const shut = new Promise(r => p.on('close', r)); p.stdin.on('error', () => {})
        for (let f = a; f < z; f += every) {
          const u = await win.pg.evaluate(async k => { let u = null; for (let i = 0; i < k; i++) { if (!await film.step(i === 0)) break; if (!i) u = film.shot('image/png') } if (__app.renderer.getContext().isContextLost()) throw new Error('画布丢了，多半是内存不够'); return u }, every)
          if (!u) { over = true; break }
          n++
          if (!p.stdin.write(png(u))) await Promise.race([shut, new Promise(r => p.stdin.once('drain', r))])
        }
        p.stdin.end()
        if (await shut && n) throw new Error('ffmpeg 出错')
      } catch (e) {
        console.log(`[重来] ${who} ${a}：${e.message.split('\n')[0]}`)
        p?.kill(); await win?.close().catch(() => {}); win = null; at = 0
        if (++bad > 12) throw e
        back.push(a); continue
      }
      if (n) await rename(tmp, name(a))
      if (over) end = Math.min(end, a + n * every)
      done += n
      console.log(`${who} ${a}→${a + n * every} 每帧 ${((Date.now() - t1) / 1000 / Math.max(1, n)).toFixed(2)} 秒；一共画了 ${done} 帧，过了 ${((Date.now() - t0) / 60000).toFixed(0)} 分钟`)
    }
    await win?.close()
  }
  await Promise.all((rec ? '甲乙' : '甲乙丙丁').split('').map(crew))          // 正片一份占五六个 G 内存，只能两份
  console.log('录完了')
}

if (job === '合') {
  const L = (await readdir(out)).filter(f => (!process.env.TO || f < process.env.TO) && /^段_\d+\.mp4$/.test(f)).sort(), [to, crf = '18', wide = '1920'] = rest
  await writeFile(`${out}/单子.txt`, L.map(f => `file '${path.resolve(out, f)}'`).join('\n'))
  const long = f => new Promise(r => { let s = ''; const p = spawn('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path.join(out, f)]); p.stdout.on('data', d => { s += d }); p.on('close', () => r(+s)) })
  const from = +L[0].match(/\d+/)[0] / 30, len = (L.length - 1) * SEG / 30 + await long(L.at(-1))
  await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', `${out}/单子.txt`, '-ss', String(from), '-i', `${out}/声.wav`, '-stream_loop', '-1', '-i', path.resolve(here, '../assets/audio/bgm.mp3'),
    '-filter_complex', `[0:v]scale=${wide}:-2:flags=lanczos[v];[1:a]volume=5[s];[2:a]volume=.3,afade=in:d=1.5[m];[s][m]amix=inputs=2:duration=longest:normalize=0,afade=out:st=${(len - 2.5).toFixed(2)}:d=2.5,alimiter=limit=.95[a]`,
    '-map', '[v]', '-map', '[a]', '-t', len.toFixed(3), '-c:v', 'libx264', '-preset', 'slow', '-crf', crf, '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', to])
}
srv.close()
