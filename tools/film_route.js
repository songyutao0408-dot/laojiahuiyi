// 成片的镜头：先绕院子一圈，再换四档时间、看夜空，然后走进去把院子、厨房、西北屋、东北屋走一遍。给 tools/film.mjs 用
// 坐标都是院子坐标（米）；人走路用弹簧跟着点走，头也用弹簧转，起步收步都缓
window.film = (() => {
  const a = __app, FPS = 30, dt = 1 / FPS, { sin, cos, PI, atan2, hypot, min, max, exp } = Math, rad = PI / 180
  const log = [], ease = u => (u = max(0, min(1, u)), u * u * u * (u * (u * 6 - 15) + 10)), mix = (p, q, u) => Array.isArray(p) ? p.map((v, i) => v + (q[i] - v) * u) : p + (q - p) * u
  const near = v => atan2(sin(v), cos(v))
  let f = 0, gen, free = null, dark = 1, darkTo = 1, darkV = 1, cap = null
  const P = { x: 0, z: 0, vx: 0, vz: 0, cx: 0, cz: 0 }, E = { yaw: 0, pitch: 0, vy: 0, vp: 0, fov: 56, vf: 0, soft: 2.6 }, want = { look: null, tilt: 0, spin: null, fov: 56, up: 0 }
  let stride = 0, lift = 0, vl = 0, was = null, off = 0, eye = 0, eyeTo = 0, ve = 0
  const spring = (x, v, to, w) => { const k = exp(-w * dt), d = x - to, t = (v + w * d) * dt; return [to + (d + t) * k, (v - w * t) * k] }

  function body() {                                                // 走一帧：人跟着点走，头看着要看的地方
    ;[P.x, P.vx] = spring(P.x, P.vx, P.cx, 4.2);[P.z, P.vz] = spring(P.z, P.vz, P.cz, 4.2)
    const q = { x: P.x, z: P.z }; a.walk.push(q)
    const off = hypot(q.x - P.x, q.z - P.z)
    if (off > .02) log.push(`${(f / FPS).toFixed(1)}s 蹭到东西 ${P.x.toFixed(2)},${P.z.toFixed(2)} 顶开 ${(off * 100).toFixed(0)} 厘米`)
    a.walk.pos.x = P.x; a.walk.pos.z = P.z
    const v = hypot(P.vx, P.vz)
    stride += v * dt * 5.2
    let yaw = E.yaw, pitch = 0
    if (want.spin) { yaw = want.spin.yaw; pitch = want.spin.pitch }
    else if (want.look) { const e = a.walk.pos.y + 1.2 + lift, dx = want.look[0] - P.x, dz = want.look[2] - P.z; yaw = atan2(-dx, -dz); pitch = atan2(want.look[1] - e, hypot(dx, dz)) }
    else { if (v > .15) yaw = atan2(-P.vx, -P.vz); pitch = want.tilt * rad }
    const to = E.yaw + near(yaw - E.yaw), cap = (x, m) => max(-m, min(m, x))
    const y0 = E.yaw, p0 = E.pitch
    ;[E.yaw, E.vy] = spring(E.yaw, E.vy, to, E.soft);[E.pitch, E.vp] = spring(E.pitch, E.vp, pitch, E.soft)
    if (Math.abs(E.vy) > 1.35) { E.vy = cap(E.vy, 1.35); E.yaw = y0 + E.vy * dt }          // 转头最快一秒 77 度，不晃眼
    if (Math.abs(E.vp) > .8) { E.vp = cap(E.vp, .8); E.pitch = p0 + E.vp * dt }
    ;[E.fov, E.vf] = spring(E.fov, E.vf, want.fov, 2);[lift, vl] = spring(lift, vl, want.up, 2.2)
    a.look(E.yaw, E.pitch + sin(stride * 2) * .0022 * min(1, v))
  }

  // ---------------------------------------------------------------- 镜头里能用的几句话
  const say = s => log.push(`${(f / FPS).toFixed(1).padStart(6)}s ${String(f).padStart(5)} ${s}`)
  const eyes = v => { eyeTo = v }                                  // 眼睛先睁大（正）或先眯上（负）几档，进屋出屋前用
  const sec = function* (s) { for (let i = 0, n = Math.round(s * FPS); i < n; i++) yield }
  const put = (x, z, look) => { free = null; a.setView('walk'); Object.assign(P, { x, z, cx: x, cz: z, vx: 0, vz: 0 }); want.look = look; want.spin = null; E.vy = E.vp = E.vf = 0; E.fov = want.fov; a.walk.pos.x = x; a.walk.pos.z = z; a.walk.settle(9); const e = a.walk.pos.y + 1.2; E.yaw = atan2(-(look[0] - x), -(look[2] - z)); E.pitch = atan2(look[1] - e, hypot(look[0] - x, look[2] - z)) }
  const go = function* (x, z, o = {}) {                            // 走到 (x,z)；look 看哪儿，不写就看着前头
    const v = o.v || 1.05
    want.spin = null; want.look = o.look || null; want.tilt = o.tilt || 0; want.fov = o.fov || 56; want.up = o.up || 0
    for (;;) { const dx = x - P.cx, dz = z - P.cz, L = hypot(dx, dz), s = v * dt; if (L <= s) { P.cx = x; P.cz = z; return } P.cx += dx / L * s; P.cz += dz / L * s; yield }
  }
  const look = function* (p, s, fov = 56) { want.spin = null; want.look = p; want.fov = fov; yield* sec(s) }
  const spin = function* (deg, s, tilt = 0, fov = 60) {            // 站着转一圈；tilt 是低头抬头，可以给一串
    const y0 = E.yaw, T = [].concat(tilt), n = Math.round(s * FPS)
    want.fov = fov
    for (let i = 0; i < n; i++) { const u = i / n, k = u * (T.length - 1), j = min(T.length - 2, Math.floor(k)); const e = min(1, max(0, u)), g = .12, w = e < g ? e * e / (2 * g) : e > 1 - g ? 1 - g - (1 - e) ** 2 / (2 * g) : e - g / 2; want.spin = { yaw: y0 + deg * rad * w / (1 - g), pitch: (T.length > 1 ? mix(T[j], T[j + 1], ease(k - j)) : T[0]) * rad }; const m = want.spin; E.yaw = near(E.yaw - m.yaw) + m.yaw; yield }
  }
  const act = function* (id, s) { const ok = a.play.go(id); say(ok ? `动手：${id}` : `！！没够着：${id}，这儿能做的是 ${a.play.list}`); yield* sec(s) }
  const orbit = function* (o, s, bare) {                           // 在天上绕着看：az 方位、el 高低、d 远近、at 看哪儿
    if (!free) a.setView('orbit')
    for (let i = 0, n = Math.round(s * FPS); i < n; i++) {
      const u = bare ? i / n : ease(i / n), az = mix(...o.az, u) * rad, el = mix(...o.el, u) * rad, d = mix(...o.d, u), t = mix(o.at[0], o.at[1] || o.at[0], u)
      free = { p: [t[0] + d * cos(el) * sin(az), t[1] + d * sin(el), t[2] + d * cos(el) * cos(az)], l: t, fov: 38 }
      yield
    }
  }
  const time = function* (t, name) { yield a.setTime(t).then(() => 0); me.cut = f; if (name) cap = { s: name, f }; say('换到 ' + t) }
  const fade = function* (to, s) { darkTo = to; darkV = 1 / (s * FPS); yield* sec(s) }

  function* script() {
    // ① 绕院子一圈，再拉近
    say('① 环绕'); darkTo = 0; darkV = 1 / 36
    const at = [0, .4, -.2], in_ = [-.6, .9, .6]
    yield* orbit({ az: [-8, 322], el: [33, 31], d: [26, 24], at: [at] }, 22)
    yield* orbit({ az: [322, 353], el: [31, 27], d: [24, 11.5], at: [at, in_] }, 9)
    yield* orbit({ az: [353, 344], el: [27, 32], d: [11.5, 20.5], at: [in_, at] }, 5)
    // ② 四档时间
    say('② 四档时间')
    const turn = (z0, z1, e0 = 32, e1 = 32) => ({ az: [z0, z1], el: [e0, e1], d: [20.5, 20.5], at: [at] })
    yield* time('dawn', '清晨'); yield* orbit(turn(344, 333), 5.5, 1)
    yield* time('noon', '正午'); yield* orbit(turn(333, 322), 5.5, 1)
    yield* time('dusk', '傍晚'); yield* orbit(turn(322, 311), 5.5, 1)
    yield* time('night', '夜里'); yield* orbit(turn(311, 297), 7, 1)
    yield* fade(1, .7)
    // 夜里站在当院：窗户里的灯，抬头看星星月亮
    say('夜空')
    want.fov = 58; put(-.6, 1.9, [-2.6, 1.7, -4]); yield* fade(0, .8)
    yield* go(-.2, 1.5, { look: [1.8, 1.9, -4], v: .3, fov: 58 }); yield* look([3.2, 1.8, -4], 2.6, 58)
    yield* fade(1, .6)
    E.soft = 1.1; want.fov = 34; put(-1.6, 4.45, [-1.6 + 5.4, 1.2 + 6.1, 4.45 + 5.4]); yield* fade(0, .8)          // 月亮在东南，40 度高
    yield* look([-1.6 + 5.4, 1.2 + 6.4, 4.45 + 5.4], 3, 34); yield* look([-1.6 + 5.4, 1.2 + 6.8, 4.45 + 5.4], 1.6, 60)
    yield* spin(-222, 17, [41, 54, 56, 50, 24], 62)
    yield* look([-4.2, 3.0, -4], 2.6, 60)
    E.soft = 2.6
    yield* fade(1, .9)
    // ③ 走进去：大门 → 影背墙 → 自行车 → 三马车、大公鸡 → 父亲和大黄 → 母亲 → 石榴、压水井 → 菜地 → 秋千 → 打枣 → 猪
    say('③ 走进去')
    yield* time('dusk')
    want.fov = 56; put(-11.2, 7.1, [-7.2, 1.35, 6.5])
    darkTo = 0; darkV = 1 / 27
    yield* go(-8.9, 6.55, { look: [-7.0, 1.4, 6.5] })
    yield* go(-5.75, 6.5, { look: [-3.45, 1.25, 6.5] }); yield* look([-3.45, 1.3, 6.5], 2.6, 50)
    say('自行车'); yield* go(-4.75, 5.05, { look: [-5.8, .6, 3.4] }); yield* look([-5.9, .58, 3.35], 3.2, 46)
    say('三马车'); yield* go(-3.45, 4.75, { look: [-1.2, .8, 3.0] }); yield* look([-1.1, .85, 3.0], 2.2)
    say('大公鸡'); yield* go(-2.35, 4.75, { look: [-1.5, 1.38, 3.52] }); yield* look([-1.5, 1.4, 3.52], 3.4, 40)
    yield* go(-.7, 4.6, { look: [-1.3, 1.3, 3.5], v: .75, fov: 46 }); yield* go(1.5, 4.1, { look: [.4, .8, 2.9] })
    yield* go(1.75, 2.6, { look: [.5, .75, 2.7] }); yield* go(1.0, 1.75, { look: [-.9, .9, -.2] })
    say('父亲和大黄'); yield* go(-1.15, 1.55, { look: [-1.25, .95, -.3] }); yield* look([-1.25, 1.02, -.3], 2, 54)
    yield* act('dog', 4.2)
    say('母亲'); yield* go(.25, 1.35, { look: [.3, .6, -.4] }); yield* look([.3, .5, -.35], 3.8, 50)
    say('石榴'); yield* go(1.2, .4, { look: [1.65, 1.45, -1.4] }); yield* look([1.7, 1.5, -1.3], .9, 44); yield* act('pick', 1.7); yield* look([1.65, 1.75, -1.3], .5, 44); yield* act('pick', 1.9)
    say('压水井'); yield* go(1.9, .45, { look: [1.72, .6, -.8], v: .7 }); yield* act('pump', 6.4)
    say('菜地'); yield* go(3.2, .5, { look: [6, 1.2, .2] }); yield* go(4.2, 1.3, { look: [6, 1.15, .2], v: .7 }); yield* look([6, 1.2, -.6], 1.6)
    say('秋千'); yield* go(2.4, 1.9, { look: [3.0, .9, 3.6] }); yield* go(1.65, 3.1, { look: [2.95, .85, 3.8] }); yield* go(1.5, 4.55, { look: [3.0, .9, 3.75] }); yield* look([3.05, .9, 3.7], .6); yield* act('swing', 1.6); yield* act('swing', 6)
    say('打枣'); yield* go(2.2, 5.45, { look: [3.6, 1.5, 4.2], v: .95 }); yield* go(3.5, 5.4, { look: [4.0, 2.0, 3.6], v: .9 }); yield* go(4.7, 5.25, { look: [4.15, 2.9, 3.6], v: .95, fov: 62 }); yield* look([4.15, 3.0, 3.6], .8, 60); yield* act('beat', 1.55); E.soft = 4; yield* look([4.25, .1, 3.75], 2.7, 46); E.soft = 2.6
    say('猪圈'); eyes(.9); yield* go(4.92, 4.75, { look: [6.2, .4, 4.75], v: .7, up: .3 }); yield* look([6.2, .38, 4.6], 3.4, 56); eyes(0)
    // ④ 厨房
    say('④ 去厨房'); yield* go(4.85, 3.2, { look: [2, 1.3, 0], v: 1.1 }); yield* go(3.6, 2.1, { look: [-4.5, 1.5, -1], v: 1.3 }); yield* go(1.6, 1.75, { look: [-4.5, 1.5, -1], v: 1.35 }); yield* go(-.6, 1.55, { look: [-4.6, 1.4, -.8], v: 1.35 })
    yield* go(-2.5, .75, { look: [-4.6, 1.2, -.8], v: 1.3 }); eyes(1.5); yield* go(-3.7, -.7, { look: [-6, .9, -.8] }); eyes(2.2); yield* go(-4.75, -.75, { look: [-6, .75, -.85], v: .8 }); eyes(0)
    yield* go(-5.2, -.2, { look: [-6.0, .6, -.75], v: .7 }); say('灶前'); yield* look([-6.0, .6, -.7], 2); yield* look([-6.0, .48, -.35], 1); yield* act('blow', 5)
    yield* go(-6.0, .7, { look: [-6.4, .9, -.9], v: .7 }); yield* go(-6.35, 1.7, { look: [-6.3, .95, -.9], v: .7 }); say('厨房转一圈'); yield* look([-6.2, .95, -.9], .8, 60); yield* spin(-138, 8, [-8, -10, -14], 62)
    yield* go(-5.5, .5, { look: [-4.6, 1.2, -.7], v: .9 }); eyes(-1.6); yield* go(-5.05, -.7, { look: [-3, 1.2, -.8], v: .7 }); yield* go(-4.3, -.75, { look: [-1, 1.2, -.9] }); eyes(0); yield* go(-3.55, -.8, { look: [-1, 1.2, -.9] })
    // ⑤ 西北屋外屋
    say('⑤ 西北屋'); yield* go(-3.41, -1.2, { look: [-3.75, 1.5, -4] }); yield* go(-3.45, -2.6, { look: [-3.75, 1.5, -4.2] }); yield* go(-3.75, -3.4, { look: [-3.8, 1.35, -8], v: .9 })
    yield* go(-3.75, -5.3, { look: [-4.0, 1.4, -8.2], v: .9 }); yield* go(-4.6, -7.05, { look: [-4.41, 1.52, -8.5], v: .8, fov: 40 }); say('座钟'); yield* look([-4.44, 1.53, -8.5], 4.4, 21)
    say('电视'); yield* go(-3.92, -6.85, { look: [-3.94, 1.45, -8.0], v: .5, fov: 42 }); yield* act('tv', 6.5)
    yield* go(-3.75, -6.1, { look: [-3.94, 1.4, -8.0], v: .7, fov: 60 }); say('外屋转一圈'); yield* spin(360, 17, [-3, -10, -4, -8, -3], 62)
    // ⑥ 里屋
    say('⑥ 里屋'); yield* go(-2.35, -6.21, { look: [0, 1.4, -6.21], v: .9 }); yield* go(-.75, -6.21, { look: [.9, 1.4, -6.21], v: .8 })
    yield* go(-.35, -6.1, { look: [-1.33, 1.65, -7.3], v: .6 }); yield* look([-1.33, 1.65, -7.3], .9, 50); yield* act('lamp', 2)
    say('海报'); yield* go(-.1, -5.95, { look: [-1.4, 1.85, -7.6], v: .5, fov: 52 }); yield* look([-1.4, 1.8, -7.75], 2, 58); yield* look([-1.4, 1.85, -5.3], 2.6, 48)
    say('转一圈'); yield* spin(-330, 17, [0, -8, -6, -8, -10], 62)
    say('造蜡烛的'); yield* go(-.1, -6.0, { look: [.2, 1.1, -4.4], v: .4 }); yield* look([.15, 1.15, -4.4], 3.4, 48); yield* look([.95, 1.15, -5.5], 2.8, 50)
    // ⑦ 东北屋
    say('⑦ 东北屋'); yield* go(-.75, -6.21, { look: [-3, 1.3, -6.2], v: .8 }); yield* go(-2.4, -6.21, { look: [-3.8, 1.3, -5] }); yield* go(-3.75, -5.3, { look: [-3.75, 1.3, -2] }); yield* go(-3.75, -3.35, { look: [-2, 1.2, -1.5] })
    yield* go(-1.5, -3.2, { look: [1.5, 1.1, -4], v: 1.2 }); say('天地神位'); yield* go(.5, -3.05, { look: [1.5, 1.0, -3.95], v: .9 }); yield* look([1.5, 1.0, -3.95], 1.4, 50); yield* go(1.6, -3.3, { look: [3.7, 1.5, -3.8], v: 1 }); eyes(1); yield* go(3.7, -3.3, { look: [3.75, 1.4, -5], v: 1.2 }); yield* go(3.72, -4, { look: [3.75, 1.35, -7], v: .9 }); eyes(0)
    yield* go(3.75, -5.1, { look: [3.75, 1.3, -8], v: .9 }); yield* go(4.0, -6.3, { look: [4.0, 1.2, -8.3], v: .8 }); say('转一圈'); yield* spin(360, 16, [-4, -8, -6, -4], 62)
    yield* fade(1, 1.6); yield* sec(.4)
  }

  const cv = document.createElement('canvas'), g = cv.getContext('2d')
  // 没有显卡，上色最费时：先便宜地画一遍深浅，记下谁挡着谁，再只给看得见的上色。画面一样，屋里快一倍
  const plain = a.renderer.render.bind(a.renderer), twins = new Map()
  let Basic = null
  const twin = m => {
    if (m.transparent || !m.depthWrite || !m.isMeshStandardMaterial || m.alphaTest || m.alphaToCoverage || m.customProgramCacheKey().startsWith('leaf')) return null          // 叶子、毛、随风晃的不行
    if (!twins.has(m)) twins.set(m, new Basic({ side: m.side, colorWrite: false, polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: 2 }))
    return twins.get(m)
  }
  const real = (sc, cam) => {
    if (sc !== a.scene || film.slow) return plain(sc, cam)
const list = []; sc.traverse(o => { if (o.isMesh || o.isPoints || o.isLine) list.push(o); if (!Basic && o.material?.isMeshBasicMaterial) Basic = o.material.constructor })          // 每帧重新点名：换时间的时候玻璃是新做的
    const was = list.map(o => [o.material, o.layers.mask])
    for (const o of list) { const t = o.isMesh && !Array.isArray(o.material) && twin(o.material); if (t) o.material = t; else o.layers.mask = 0 }
    const S = a.renderer.shadowMap, sh = S.render; S.render = () => {}          // 影子等上色那遍再画
    plain(sc, cam); S.render = sh
    list.forEach((o, i) => { [o.material, o.layers.mask] = was[i] })
    a.renderer.autoClear = false; plain(sc, cam); a.renderer.autoClear = true
  }
  const me = {
    cut: -99, log, get f() { return f },
    async start() {
      a.renderer.setAnimationLoop(null)
      const old = a.acts.update
      a.acts.update = (...q) => {                                  // 正好在画之前：天上的镜头、焦距在这儿定
        const c = a.camera
        if (free) { c.position.set(...free.p); c.up.set(0, 1, 0); c.lookAt(...free.l); if (c.fov !== free.fov) { c.fov = free.fov } } else { c.fov = E.fov; c.position.y += lift }
        const at = a.at === 'inner' ? 'west' : a.at, R = a.regions, x = a.out.uniforms.exposure                // 迈过门槛那一下，明暗接着上一帧的来，再慢慢适应，不猛地一白一黑
        if (was && at !== was.at && !free) off = off + Math.log2(was.gain[at] || 1)
        if (free) off = 0
        off *= exp(-dt * 2.6);[eye, ve] = spring(eye, ve, eyeTo, 2.8)
        x.value *= 2 ** eye
        if (Math.abs(off) > .003) { x.value *= 2 ** off; for (const r in R) if (r !== at) R[r].gain.value *= 2 ** -off }
        was = { at, gain: Object.fromEntries(Object.keys(R).map(r => [r, R[r].gain.value])) }
        c.updateProjectionMatrix()
        return old(...q)
      }
      a.renderer.render = () => {}; for (let i = 0; i < 4; i++) a.tick(dt, 1e5 - 200 + i * 33)
      __seed(7)
      gen = script()
    },
    async step(draw) {
      const r = gen.next()
      if (r.done) return false
      if (r.value) { a.renderer.render = real; await r.value; a.renderer.render = draw ? real : () => {}; return me.step(draw) }          // 换时间：等新的光载好，片子里不算时间
      if (!free) body()
      a.renderer.render = draw ? real : () => {}
      dark += max(-darkV, min(darkV, darkTo - dark))
      window.__clock = f / FPS
      a.tick(dt, 1e5 + f * 1000 / FPS)
      f++
      return true
    },
    shot(kind, q) {
      const d = a.renderer.domElement, W = cv.width = d.width, H = cv.height = d.height, k = H / 1080
      g.drawImage(d, 0, 0)
      if (cap) {                                                   // 左下角淡淡一行字：清晨、正午……
        const t = (f - cap.f) / FPS, o = ease(t / .7) * (1 - ease((t - 3.4) / .8))
        if (o > 0) { g.globalAlpha = o; g.font = `500 ${58 * k}px "WenQuanYi Zen Hei", sans-serif`; g.textBaseline = 'alphabetic'; g.shadowColor = 'rgba(0,0,0,.65)'; g.shadowBlur = 16 * k; g.fillStyle = '#f8ecd6'; g.fillText([...cap.s].join(' '), 96 * k, H - 96 * k); g.shadowBlur = 0; g.globalAlpha = 1 }
      }
      if (dark > 0) { g.globalAlpha = dark; g.fillStyle = '#000'; g.fillRect(0, 0, W, H); g.globalAlpha = 1 }
      return cv.toDataURL(kind, q)
    },
  }
  return me
})()
