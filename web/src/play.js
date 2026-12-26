// 走近了能动手的：压水、摘石榴、打枣、推秋千、摸大黄、拉灯、开电视、拉风箱；还有门帘、座钟、灶火、出水、水面
import * as THREE from 'three'
import { ease } from './act.js'
import { fire, pool } from './materials.js'

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z)
const { sin, cos, PI, exp } = Math
const TAU = PI * 2
const UP = V(0, 1, 0)
const NOISE = `
float h21(vec2 q){ q = fract(q * vec2(123.34, 456.21)); q += dot(q, q + 45.32); return fract(q.x * q.y); }
float ns(vec2 q){ vec2 i = floor(q), f = fract(q); f = f * f * (3. - 2. * f); return mix(mix(h21(i), h21(i + vec2(1., 0.)), f.x), mix(h21(i + vec2(0., 1.)), h21(i + 1.), f.x), f.y); }
float fb(vec2 q){ return ns(q) * .55 + ns(q * 2.1 + 3.) * .28 + ns(q * 4.3 + 7.) * .17; }`

// 黑白电视的测试图：灰底方格、大圆、灰阶条
function card() {
  const c = document.createElement('canvas'), g = c.getContext('2d'), W = c.width = 512, H = c.height = 410
  g.fillStyle = '#7d7d7d'; g.fillRect(0, 0, W, H)
  g.strokeStyle = '#e8e8e8'; g.lineWidth = 2.5
  const s = W / 15
  for (let x = s / 2; x < W; x += s) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke() }
  for (let y = H / 2 % s; y < H; y += s) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke() }
  const R = H * .44, X = W / 2, Y = H / 2
  g.save(); g.beginPath(); g.arc(X, Y, R, 0, TAU); g.clip()
  const row = (y0, y1, L) => L.forEach((v, i) => { g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(X - R + 2 * R * i / L.length, Y + y0 * R, 2 * R / L.length + 1, (y1 - y0) * R + 1) })
  row(-1, -.72, [235]); row(-.72, -.50, [20]); row(-.50, -.18, [228, 200, 172, 140, 112, 84, 52, 24])
  row(-.18, .10, [16]); row(.10, .42, [250, 12, 250, 12, 250, 12, 250, 12, 250, 12]); row(.42, .62, [18, 70, 120, 170, 216, 250]); row(.62, .80, [128]); row(.80, 1, [240])
  g.fillStyle = '#eee'; g.fillRect(X - 1.5, Y - R * .18, 3, R * .28); for (let i = -5; i < 6; i++) g.fillRect(X + i * s - 1, Y - R * .18, 2, R * .28); g.fillRect(X - R, Y - R * .045, 2 * R, 2.5)
  for (let x = 0; x < 2 * R; x += 1) { const f = x / (2 * R), v = 128 + 110 * sin(x * (.25 + f * 1.15)); g.fillStyle = `rgb(${v | 0},${v | 0},${v | 0})`; g.fillRect(X - R + x, Y + .62 * R, 1.2, .18 * R) }
  g.restore()
  g.lineWidth = 4; g.strokeStyle = '#f4f4f4'; g.beginPath(); g.arc(X, Y, R, 0, TAU); g.stroke()
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.NoColorSpace
  return t
}

export function makePlay({ app, info, scene, camera, acts, walk, sound, glow, shine, relight, layerOf, where, time, ui, exposure }) {
  const { A, S } = acts
  const jobs = new Set()                                           // 正在演的一段段小动作：每帧给它走了多久，返回 true 就算完
  const run = (len, f, end) => { const j = { t: 0, len, f, end }; jobs.add(j); return j }
  const bag = { 石榴: 0, 枣: 0 }
  let now = 0

  // ---------------------------------------------------------------- 压水井
  const well = A.压水井
  let stroke = null, flow = 0, level = 0, strokes = 0
  const jet = (() => {                                             // 出水：一股往下落的水，边上带着细流
    if (!well) return null
    const g = new THREE.CylinderGeometry(1, 1, 1, 18, 26, true)
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
      uniforms: { k: { value: 0 }, t: { value: 0 }, top: { value: V(...well.spout) }, low: { value: 0 }, light: { value: new THREE.Color() }, sun: { value: new THREE.Color() }, to: { value: V() } },
      vertexShader: `uniform float k, t, low; uniform vec3 top; varying vec3 p, n; varying vec2 v; ${NOISE}
        void main(){ v = uv; float s = 1. - uv.y, len = top.y - low; float y = s * len;
          float fall = sqrt(y * 2. / 9.8), a = uv.x * 6.2832;
          float r = .0175 * sqrt(k) / sqrt(1. + 6.5 * fall) * (1. + .30 * (ns(vec2(a * 1.6, t * 7. - fall * 40.)) - .5) + .28 * s * (ns(vec2(a * 2.8 + 9., t * 11. - fall * 70.)) - .5));
          vec3 c = top + vec3(.004 * sin(t * 9. - s * 7.) * s, -y, .10 * k * fall);
          n = normalize(vec3(cos(a), .1, sin(a))); p = c + vec3(cos(a) * r, 0., sin(a) * r * .9);
          gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); }`,
      fragmentShader: `uniform float k, t; uniform vec3 light, sun, to; varying vec3 p, n; varying vec2 v; ${NOISE}
        void main(){ vec3 d = normalize(cameraPosition - p); float s = 1. - v.y;
          vec3 m = normalize(n + (vec3(ns(vec2(v.x * 30., s * 18. - t * 26.)), 0., ns(vec2(v.x * 26. + 5., s * 14. - t * 24.))) - .5) * 1.5);
          float f = pow(1. - abs(dot(m, d)), 2.), spec = pow(max(dot(reflect(-to, m), d), 0.), 40.);
          float foam = smoothstep(.45, .9, fb(vec2(v.x * 9., s * 9. - t * 16.))) * (.25 + .5 * s);
          gl_FragColor = vec4(light * (.35 + .9 * f + .9 * foam) + sun * (spec * 1.6 + foam * .22), clamp((.22 + .6 * f + .5 * foam + spec) * smoothstep(.02, .3, k), 0., .92)); }`,
    })
    const o = new THREE.Mesh(g, m)
    o.frustumCulled = false; o.visible = false; o.renderOrder = 7
    scene.add(o)
    return o
  })()
  const DROPS = 46, drops = new THREE.InstancedMesh(new THREE.SphereGeometry(.0042, 6, 5), new THREE.MeshBasicMaterial({ transparent: true, opacity: .55 }), DROPS)
  const D = Array.from({ length: DROPS }, () => ({ p: V(0, -9, 0), v: V(), life: 0 }))
  drops.frustumCulled = false; drops.visible = false
  scene.add(drops)
  const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _s = V(1, 1, 1)
  const waterY = () => well.b.water.at.y + level * .078
  function pump() {
    if (stroke) { stroke.more = Math.min(stroke.more + 4, 8); return }
    strokes = 0
    stroke = { t: 0, more: 4 }
  }
  function wells(dt) {
    if (!well) return
    well.rest()
    let a = 0
    if (stroke) {
      const T = 1.02, was = stroke.t
      stroke.t += dt
      const u = stroke.t / T
      a = ease(u, 0, .46) * (1 - ease(u, .54, 1))
      if (was === 0) sound.creak(well.at0, true)
      if (was < .5 * T && stroke.t >= .5 * T) sound.creak(well.at0, false)
      if (u > .10 && u < .55 && strokes >= 1) flow = Math.min(1, flow + dt * 5)          // 头一下是把水抽上来，第二下才出水
      if (was < .14 * T && stroke.t >= .14 * T && strokes >= 1) sound.water(well.at0)
      if (u >= 1) { strokes++; stroke.t = 0; if (--stroke.more <= 0) stroke = null }
    }
    flow *= exp(-dt * (flow > .3 ? 1.5 : 2.6))
    if (flow < .02) flow = 0
    level = Math.min(1, level + flow * dt * .058)
    const th = .86 * a, axis = V(0, 0, -1)
    well.turn('lever', axis, th).move('rod', V(0, .105 * (sin(-.5 + th) + .479), 0))
    const k = 1 + .075 * level
    well.move('water', V(0, level * .078, 0)); well.b.water.scale.set(k, 1, k)
    well.group.updateMatrixWorld(true)
    const y = waterY()
    pool.at.value.set(well.b.water.at.x, y, well.spout[2] + .012, .15)
    pool.amp.value += ((flow > .03 ? .55 + .6 * flow : 0) - pool.amp.value) * (1 - exp(-dt * (flow > .03 ? 8 : 1.3)))
    pool.t.value = now
    jet.visible = flow > .02
    const L = app.light, mean = L.regions.yard.mean * 3.2, u = jet.material.uniforms
    if (jet.visible) {
      u.k.value = Math.min(1, flow * 1.15); u.t.value = now; u.low.value = y
      u.light.value.setRGB(mean, mean * 1.02, mean * 1.05); u.sun.value.setRGB(...L.sun.color).multiplyScalar(L.sun.energy * .5); u.to.value.set(...L.sun.dir).normalize().negate()
    }
    let any = false
    for (const [i, d] of D.entries()) {
      if (d.life <= 0 && flow > .15 && Math.random() < flow * dt * 26) {
        const r = Math.random() * TAU, v = .25 + Math.random() * .55
        d.p.set(pool.at.value.x, y + .004, pool.at.value.z); d.v.set(cos(r) * v * .5, .7 + Math.random() * .8, sin(r) * v * .5); d.life = .5
      }
      if (d.life > 0) {
        any = true
        d.life -= dt; d.v.y -= 9.8 * dt; d.p.addScaledVector(d.v, dt)
        const out = Math.hypot(d.p.x - pool.at.value.x, d.p.z - pool.at.value.z) > .125
        if (d.p.y < (out ? .21 : y)) d.life = 0
      }
      drops.setMatrixAt(i, _m.compose(d.life > 0 ? d.p : V(0, -9, 0), _q.identity(), _s))
    }
    drops.visible = any
    if (any) { drops.instanceMatrix.needsUpdate = true; drops.material.color.setRGB(mean * 1.3, mean * 1.32, mean * 1.35) }
  }
  if (well) well.at0 = V(1.6, .75, -.75)

  // ---------------------------------------------------------------- 果子
  const fruit = { 石榴: [], 枣: [], 籽: [] }
  const hidden = new THREE.Matrix4().makeScale(0, 0, 0)
  function gather(group) {
    for (const g of group.children) {
      const k = /^叶_(石榴|枣|石榴籽)\d+$/.exec(g.name)?.[1]
      if (!k) continue
      if (k !== '石榴籽') g.frustumCulled = false                   // 掉下来会出原来的范围
      for (let i = 0; i < g.count; i++) {
        const M = new THREE.Matrix4()
        g.getMatrixAt(i, M)
        fruit[k === '石榴籽' ? '籽' : k].push({ g, i, M, at: V().setFromMatrixPosition(M) })
      }
    }
  }
  const put = (f, M) => { f.g.setMatrixAt(f.i, M); f.g.instanceMatrix.needsUpdate = true }
  const shifted = (f, p, k = 1, spin = null) => {                   // 果子现在在 p，缩到几成，转了多少
    const c = f.at, M = new THREE.Matrix4().makeTranslation(p.x, p.y, p.z)
    if (spin) M.multiply(new THREE.Matrix4().makeRotationFromQuaternion(spin))
    return M.multiply(new THREE.Matrix4().makeScale(k, k, k)).multiply(new THREE.Matrix4().makeTranslation(-c.x, -c.y, -c.z)).multiply(f.M)
  }
  const pocket = () => camera.getWorldDirection(V()).multiplyScalar(.30).add(camera.position).add(V(0, -.42, 0))
  function count(k, n) { bag[k] += n; ui.bag(bag); sound.pocket() }
  const reachable = () => {
    let best = null, c = camera.position, d = camera.getWorldDirection(V())
    for (const f of fruit.石榴) {
      if (f.gone) continue
      const v = f.at.clone().sub(c), L = v.length()
      if (L > 2.6) continue
      const s = L - 1.2 * v.divideScalar(L).dot(d)                  // 正看着的先摘
      if (!best || s < best.s) best = { s, f }
    }
    return best?.f
  }
  function pick() {
    const f = reachable()
    if (!f) return
    f.gone = true
    const seeds = fruit.籽.filter(q => q.at.distanceTo(f.at) < .062)
    sound.snap(f.at)
    run(.85, u => {
      const e = ease(u, .25, 1), p = f.at.clone().add(V(0, -.035 * ease(u, 0, .22), 0)).lerp(pocket(), e * e)
      const k = 1 - .75 * ease(u, .6, 1), q = _q.setFromAxisAngle(V(.6, .3, .7).normalize(), e * 1.4).clone()
      put(f, shifted(f, p, k, q))
      for (const s of seeds) {
        const M = new THREE.Matrix4().makeTranslation(p.x, p.y, p.z).multiply(new THREE.Matrix4().makeRotationFromQuaternion(q)).multiply(new THREE.Matrix4().makeScale(k, k, k)).multiply(new THREE.Matrix4().makeTranslation(-f.at.x, -f.at.y, -f.at.z)).multiply(s.M)
        put(s, M)
      }
    }, () => { put(f, hidden); for (const s of seeds) { put(s, hidden); s.gone = true }; count('石榴', 1) })
  }

  // 打枣：竹竿从树边拿起来，往枝子上敲三下，枣噼里啪啦掉一地，再捡进兜里
  let pole = null, busy = false
  function takePole(g) {
    const p = g.geometry.attributes.position, M = new THREE.Matrix4(), lo = V(0, 9, 0), hi = V(0, -9, 0), v = V()
    g.getMatrixAt(0, M)
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(M); if (v.y < lo.y) lo.copy(v); if (v.y > hi.y) hi.copy(v) }
    g.frustumCulled = false
    pole = { g, M, lo, hi, dir: hi.clone().sub(lo).normalize(), len: hi.distanceTo(lo) }
  }
  function hold(foot, dir) {
    const q = new THREE.Quaternion().setFromUnitVectors(pole.dir, dir)
    pole.g.setMatrixAt(0, new THREE.Matrix4().makeTranslation(foot.x, foot.y, foot.z).multiply(new THREE.Matrix4().makeRotationFromQuaternion(q)).multiply(new THREE.Matrix4().makeTranslation(-pole.lo.x, -pole.lo.y, -pole.lo.z)).multiply(pole.M))
    pole.g.instanceMatrix.needsUpdate = true
  }
  function dates() {                                                 // 竿子够得着的一嘟噜：离树下的人近、不太高
    const c = camera.position
    let best = null
    for (const f of fruit.枣) {
      if (f.gone || f.at.y > 3.75 || (A.boy6 && Math.hypot(f.at.x - A.boy6.o.x, f.at.z - A.boy6.o.z) < 1.15) || Math.hypot(f.at.x - c.x, f.at.z - c.z) > 2.0) continue
      const n = fruit.枣.filter(o => !o.gone && o.at.distanceTo(f.at) < .55).length, s = n - .8 * f.at.distanceTo(c)
      if (!best || s > best.s) best = { s, f }
    }
    return best && fruit.枣.filter(o => !o.gone && o.at.distanceTo(best.f.at) < .62).sort((a, b) => a.at.distanceTo(best.f.at) - b.at.distanceTo(best.f.at)).slice(0, 5 + Math.floor(Math.random() * 4))
  }
  function beat() {
    if (busy || !pole) return
    const L = dates()
    if (!L?.length) return
    busy = true
    const goal = L[0].at.clone(), T = 3.1
    for (const f of L) f.gone = true
    sound.rustle(pole.lo, .06)
    const fall = f => {
      const v = V((Math.random() - .5) * .5, -.1, (Math.random() - .5) * .5), p = f.at.clone(), ax = V(Math.random(), Math.random(), Math.random()).normalize(), y0 = .012, rate = 6 + Math.random() * 8
      let turn = 0, hit = 0
      run(9, (u, dt, j) => {
        if (hit < 3) {
          v.y -= 9.8 * dt; p.addScaledVector(v, dt); turn += rate * dt
          if (p.y < y0) { p.y = y0; if (!hit) sound.thud(p); hit++; v.y = -v.y * .28; v.x *= .5; v.z *= .5; if (Math.abs(v.y) < .25) hit = 3 }
          j.rest = j.t
        } else {
          const e = ease(j.t - j.rest, .9 + f.i % 5 * .07, 1.45 + f.i % 5 * .07)
          if (e >= 1) return true
          const q = p.clone().lerp(pocket(), e * e); q.y += .25 * sin(e * PI)
          put(f, shifted(f, q, 1 - .7 * e, new THREE.Quaternion().setFromAxisAngle(ax, turn)))
          return
        }
        put(f, shifted(f, p, 1, new THREE.Quaternion().setFromAxisAngle(ax, turn)))
      }, () => { put(f, hidden); count('枣', 1) })
    }
    let done = 0
    run(T, u => {
      const t = u * T, d = camera.getWorldDirection(V()).setY(0).normalize(), r = d.clone().cross(UP)
      const near = Math.min(1, Math.hypot(goal.x - camera.position.x, goal.z - camera.position.z))
      const foot = camera.position.clone().addScaledVector(r, .20).addScaledVector(d, .12 + .1 * near).add(V(0, -.62, 0))
      const k = ease(t, 0, .55) * (1 - ease(t, 2.35, 3.0)), beatAt = [.85, 1.25, 1.65]
      let tap = 0
      for (const [i, b] of beatAt.entries()) {
        tap += Math.max(0, 1 - Math.abs(t - b) / .17) ** 2
        if (t >= b && done === i) { done++; sound.knock(goal); sound.rustle(goal, .25); L.filter((_, n) => n % 3 === i).forEach(fall) }
      }
      const aim = goal.clone().sub(foot).normalize()
      aim.addScaledVector(r, .16 * (1 - tap) * ease(t, .4, .7)).normalize()
      const dir = pole.dir.clone().lerp(aim, k).normalize(), f = pole.lo.clone().lerp(foot, k)
      const gap = goal.clone().sub(foot).length() - pole.len
      if (gap > 0) f.addScaledVector(dir, Math.min(gap, .5) * k)
      hold(f, dir)
    }, () => { busy = false; hold(pole.lo, pole.dir); sound.knock(pole.lo) })
  }

  // ---------------------------------------------------------------- 里屋的灯、电视
  const cord = A.灯绳
  let tug = 0, bright = glow.lamp, tvOn = glow.tv ? -9 : null, tvK = glow.tv
  function pull() {
    run(.42, u => { tug = ease(u, 0, .35) * (1 - ease(u, .5, 1)) }, () => { tug = 0 })
    run(.14, () => {}, () => { sound.click(cordAt()); glow.lamp = glow.lamp ? 0 : 1; relight() })
  }
  const cordAt = () => cord ? cord.b.pull.at.clone() : V()
  const T = info.stage?.tv
  const screen = T && (() => {
    const nx = 20, ny = 16, P = [], U = [], F = [], o = V(...T.at), r = V(...T.right).normalize(), u = V(0, 1, 0), n = V(...T.out).normalize()
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      const x = i / nx * 2 - 1, y = j / ny * 2 - 1, t = Math.max(Math.abs(x), Math.abs(y))
      const d = T.bulge[1] * (1 - t * t) - T.bulge[0] + .0022, p = o.clone().addScaledVector(r, x * T.size[0] / 2).addScaledVector(u, y * T.size[1] / 2).addScaledVector(n, d)
      P.push(p.x, p.y, p.z); U.push(i / nx, j / ny)
      if (i < nx && j < ny) { const a = j * (nx + 1) + i; F.push(a, a + 1, a + nx + 2, a, a + nx + 2, a + nx + 1) }
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setIndex(F)
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({
      side: THREE.DoubleSide, transparent: true,
      uniforms: { pic: { value: null }, t: { value: 0 }, s: { value: 0 }, off: { value: 0 }, k: { value: 1 } },
      vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: `uniform sampler2D pic; uniform float t, s, off, k; varying vec2 v; ${NOISE}
        float grit(vec2 q){ vec3 a = fract(vec3(q.xyx) * .1031); a += dot(a, a.yzx + 33.33); return fract((a.x + a.y) * a.z); }
        void main(){ vec2 q = v - .5; float f = floor(t * 25.);
          vec2 c = abs(q) * 2.; float edge = smoothstep(1., .955, length(max(c - .74, 0.) / .26)); if (max(c.x, c.y) > 1.) edge = 0.;
          float open = smoothstep(.06, .55, s), line = smoothstep(.0, .06, s);                  // 先一道亮线，再上下拉开
          if (off > 0.) { open = 1. - smoothstep(0., .16, off); line = 1. - smoothstep(.16, .5, off); }
          float half_ = mix(.006, .52, open * open), wide = off > 0. ? mix(.5, .02, smoothstep(.14, .3, off)) : mix(.12, .52, line);
          float in_ = smoothstep(half_ + .006, half_ - .004, abs(q.y)) * smoothstep(wide + .02, wide - .02, abs(q.x));
          vec2 p = vec2(v.x, .5 + q.y / max(half_ * 2., .02) * 1.04);
          float roll = fract(p.y - t * .11), band = smoothstep(.0, .08, roll) * smoothstep(.30, .14, roll);          // 慢慢往上走的一条暗带
          float jit = (h21(vec2(floor(p.y * 205.), f)) - .5) * .006 + .012 * sin(p.y * 9. + t * 2.) * step(.985, h21(vec2(f, 3.)));
          vec2 g = vec2(floor(p.x * 260.), floor(p.y * 205.));
          float snow = pow(grit(g + vec2(mod(f, 97.) * 7., mod(f, 89.) * 11.)), 1.6), line2 = .86 + .14 * sin(p.y * 640.);
          float img = texture2D(pic, vec2(p.x + jit, p.y)).r;
          img = mix(img, texture2D(pic, vec2(p.x + jit - .012, p.y)).r, .25);                                     // 信号不好，有一点重影
          float tune = smoothstep(2.3, 3.2, s) * (.80 + .10 * ns(vec2(t * .7, 1.)));
          float b = mix(snow * .85 + .05, img * .92 + (snow - .4) * .20, tune) * line2 * (1. - band * .32) * (.95 + .05 * h21(vec2(f, 9.)));
          b = mix(1.8, b, open);
          vec3 col = mix(vec3(.62, .76, 1.), vec3(.92, .96, 1.), clamp(b, 0., 1.)) * b * (1. - .35 * dot(q, q) * 2.);
          gl_FragColor = vec4(col * k, edge * in_); if (gl_FragColor.a < .01) discard; }`,
    }))
    m.visible = false; m.renderOrder = 4
    scene.add(m)
    return m
  })()
  let tvOff = null
  function tv() {
    sound.click(V(...T.knob))
    if (tvOn === null) { tvOn = now; tvOff = null } else { tvOff = now; tvOn = null }
  }
  function televise() {
    if (!screen) return
    const u = screen.material.uniforms, s = tvOn === null ? 9 : now - tvOn, off = tvOff === null ? 0 : now - tvOff + 1e-4
    if (off > .6) tvOff = null
    screen.visible = tvOn !== null || tvOff !== null
    if (screen.visible && !u.pic.value) u.pic.value = card()
    u.t.value = now % 500; u.s.value = tvOn === null ? 9 : s; u.off.value = off; u.k.value = 1.15 / exposure()
    const i = Math.floor(now * 12.5), h = n => { const q = sin(n * 91.7) * 9341.3; return q - Math.floor(q) }
    tvK = tvOn !== null ? ease(s, .1, .6) * (.86 + .14 * h(i)) : tvOff !== null ? Math.max(0, 1 - off / .2) : 0
    sound.snow(screen.position.clone().add(V(...T.at)), tvOn === null ? 0 : ease(s, .15, .5) * (1 - .72 * ease(s, 2.3, 3.2)))
  }

  // ---------------------------------------------------------------- 灶火和风箱
  const box = A.风箱
  let bell = null, heat = 0
  const flame = info.stage?.fire?.length && (() => {
    const [x, y, z] = info.stage.fire.reduce((a, b) => (a[0] < b[0] ? a : b))          // 灶膛里头那一个
    const g = new THREE.Group()
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      uniforms: { t: { value: 0 }, k: { value: 1 }, heat: { value: 0 } },
      vertexShader: 'attribute float seed; varying vec2 v; varying float sd; void main(){ v = uv; sd = seed; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: `uniform float t, k, heat; varying vec2 v; varying float sd; ${NOISE}
        void main(){ float y = v.y / (.62 + .38 * heat + .16 * (ns(vec2(t * 2.3 + sd * 9., sd)) - .5)); if (y > 1.) discard;
          vec2 q = vec2(v.x * 2. - 1., y); float s = t * (1.5 + heat * 1.1);
          q.x += (fb(vec2(q.x * 1.3 + sd * 31., y * 1.7 - s * 1.35)) - .5) * 1.5 * y;
          float w = .62 * pow(max(1. - y, 0.), .62) * smoothstep(-.12, .22, y) + .05, d = abs(q.x) / w;
          float n = fb(vec2(q.x * 3.2 + sd * 17., y * 2.4 - s * 2.1));
          float a = smoothstep(1.05, .35, d + (n - .5) * 1.1) * smoothstep(1., .55, y) * smoothstep(0., .10, v.y);
          float hot = smoothstep(.85, .1, d + (n - .5) * .8) * smoothstep(.95, .1, y);
          vec3 c = mix(vec3(1., .20, .02), vec3(1., .62, .20), hot) * (.45 + .85 * hot) * (1. + heat * .35);
          gl_FragColor = vec4(c * a * k, 1.); }`,
    })
    const spots = [[.0, .0, .20, .13], [-.09, .05, .17, .11], [-.06, -.06, .18, .12], [.05, .045, .14, .10], [.045, -.05, .13, .09], [-.17, .0, .16, .13]]
    for (const [i, [a, b, h, w]] of spots.entries()) for (const r of [0, 1.1]) {
      const p = new THREE.PlaneGeometry(w, h, 1, 1)
      p.translate(0, h / 2, 0); p.rotateY(PI / 2 + r + i * .7)
      p.setAttribute('seed', new THREE.Float32BufferAttribute(new Float32Array(4).fill(i * .37 + r), 1))
      const o = new THREE.Mesh(p, m)
      o.position.set(x + a, y - .098, z + b); o.renderOrder = 8
      g.add(o)
    }
    scene.add(g)
    return { g, m, at: V(x, y, z) }
  })()
  function blow() {
    if (bell) { bell.more = Math.min(bell.more + 1, 4); return }
    bell = { t: 0, more: 2 }
  }
  function hearth(dt) {
    let push = 0
    if (box) {
      box.rest()
      if (bell) {
        const T = 1.18, was = bell.t
        bell.t += dt
        const u = bell.t / T, at = box.b.pull.at
        push = ease(u, 0, .42) * (1 - ease(u, .5, 1))
        if (was === 0) sound.push(at)
        if (was < .5 * T && bell.t >= .5 * T) sound.draw(at)
        S.blow += ((u < .45 ? 1 : .12) - S.blow) * (1 - exp(-dt * (u < .45 ? 9 : 5)))
        if (u >= 1) { bell.t = 0; if (--bell.more <= 0) bell = null }
      } else S.blow *= exp(-dt * 1.6)
      box.move('pull', V(...box.dir_).multiplyScalar(-.165 * push))
      box.group.updateMatrixWorld(true)
    }
    heat = S.blow
    const f = t => sin(t * 11.3) * .30 + sin(t * 17.9 + 1.3) * .22 + sin(t * 29.1 + 4) * .14 + sin(t * 5.3 + 2) * .34          // 火苗一跳一跳
    glow.fire = (.86 + .13 * f(now)) * (1 + .85 * heat)
    fire.value *= (1 + .10 * f(now + 3)) * (1 + .7 * heat)
    if (flame) { const u = flame.m.uniforms; u.t.value = now; u.k.value = fire.value * .55; u.heat.value = heat; flame.g.visible = camera.position.distanceTo(flame.at) < 9 }
  }
  if (box) box.dir_ = info.rigs.find(r => r.name === '风箱').dir

  // ---------------------------------------------------------------- 门帘：人走过去顶开，自己荡回来
  const veil = A.门帘, W = { a: 0, v: 0, side: 0, was: 0 }
  function curtain(dt) {
    if (!veil) return
    const c = veil.b.rod.at, me = walk.pos, on = app.view === 'walk' && Math.abs(me.z - c.z) < .62, dx = me.x - c.x, d = Math.abs(dx)
    if (d > .75) W.side = 0
    else if (on && !W.side) W.side = -Math.sign(dx)                  // 从哪边来，就往那边顶
    const p = on && W.side ? 1 - ease(d, .12, .62) : 0
    const goal = W.side * p * 1.15, steps = Math.max(1, Math.ceil(dt / .012))
    for (let i = 0; i < steps; i++) { const h = dt / steps, k = p > .02 ? 90 : 26; W.v += (k * (goal - W.a) - (p > .02 ? 15 : 1.9) * W.v) * h; W.a += W.v * h }
    const idle = .012 * sin(now * .9) + .008 * sin(now * 1.7), lag = Math.max(-.5, Math.min(.5, -W.v * .06))
    veil.rest()
    const ax = V(0, 0, 1)
    veil.turn('c0', ax, W.a * .55 + idle).turn('c1', ax, W.a * .30 + lag * .5 + idle).turn('c2', ax, W.a * .20 + lag * .7).turn('c3', ax, W.a * .12 + lag * .9)
    veil.group.updateMatrixWorld(true)
  }

  // ---------------------------------------------------------------- 座钟：走现在的时间
  const hands = {}
  let sec = -1
  function clock() {
    const C = info.stage?.clock
    if (!C || !hands.时) return
    const d = new Date(), s = d.getSeconds()
    if (s === sec) return
    sec = s
    const m = d.getMinutes() + s / 60, h = d.getHours() % 12 + m / 60, c = V(...C.at), ax = V(...C.out).normalize()
    for (const [k, a] of [['时', (h - (C.was[0] % 12 + C.was[1] / 60)) * 30], ['分', (m - C.was[1]) * 6]]) {
      const o = hands[k]
      o.matrix.makeTranslation(c.x, c.y, c.z).multiply(_m.makeRotationAxis(ax, -a * PI / 180)).multiply(new THREE.Matrix4().makeTranslation(-c.x, -c.y, -c.z))
      o.matrixAutoUpdate = false
      o.matrixWorldNeedsUpdate = true
    }
    if (['west', 'inner'].includes(app.at)) sound.tick(c, s % 2)
  }

  // ---------------------------------------------------------------- 能做的事：站在哪儿能做什么
  const flat = (x, z) => Math.hypot(camera.position.x - x, camera.position.z - z)
  const dogHead = () => A.大黄 ? A.大黄.now('head', V(...A.大黄.top)) : V()
  const seat = () => A.boy6.now('swing', V(A.boy6.o.x, .6, A.boy6.o.z))
  const things = [
    { id: 'pump', name: () => '压水', at: () => V(2.2, .95, -.8), far: 2.0, ok: () => well && app.at === 'yard', go: pump },
    { id: 'pick', name: () => '摘石榴', at: () => reachable()?.at, far: 2.6, ok: () => app.at === 'yard' && !!reachable(), go: pick, last: 1 },
    { id: 'beat', name: () => '打枣', at: () => V(4.1, 1.6, 4.5), far: 2.5, ok: () => app.at === 'yard' && pole && !busy && !!dates(), go: beat, last: 1 },
    { id: 'swing', name: () => '荡秋千', at: seat, far: 2.4, ok: () => A.boy6 && app.at === 'yard', go: () => { S.big = Math.min(S.big + .11, .20); sound.whoosh(seat()) } },
    { id: 'dog', name: () => '摸摸大黄', at: dogHead, far: 1.9, ok: () => A.大黄 && app.at === 'yard', go: () => { S.petOn = now; sound.pant(dogHead()) } },
    { id: 'lamp', name: () => glow.lamp ? '关灯' : '拉灯', at: cordAt, far: 1.9, ok: () => cord && app.at === 'inner', go: pull },
    { id: 'tv', name: () => tvOn === null ? '开电视' : '关电视', at: () => V(...T.at), far: 2.5, ok: () => T && app.at === 'west', go: tv },
    { id: 'blow', name: () => '拉风箱', at: () => box.b.pull.at, far: 2.0, ok: () => box && app.at === 'kitchen', go: blow },
  ]
  let list = []
  function near() {
    if (app.view !== 'walk') return []
    const d = camera.getWorldDirection(V()).setY(0).normalize(), out = []
    for (const o of things) {
      if (!o.ok()) continue
      const p = o.at()
      if (!p) continue
      const L = o.id === 'pick' ? p.distanceTo(camera.position) : flat(p.x, p.z)
      if (L > o.far) continue
      const f = L < .3 ? 1 : ((p.x - camera.position.x) * d.x + (p.z - camera.position.z) * d.z) / flat(p.x, p.z)
      if (f < -.35 && L > .7) continue                              // 背对着的不算
      out.push({ o, s: L / o.far - .7 * f + (o.last ? .15 : 0) })
    }
    return out.sort((a, b) => a.s - b.s).slice(0, 2).map(q => q.o)
  }
  function act(o) { if (o) { o.go(); return o.id } }
  // 点画面：离手指 90 像素以内最近的那个
  function tap(x, y) {
    if (app.view !== 'walk') return
    let best = null
    for (const o of things) {
      if (!o.ok()) continue
      const p = o.at()
      if (!p || (o.id === 'pick' ? p.distanceTo(camera.position) : flat(p.x, p.z)) > o.far) continue
      const c = p.clone().project(camera)
      if (c.z > 1) continue
      const d = Math.hypot((c.x + 1) / 2 * innerWidth - x, (1 - c.y) / 2 * innerHeight - y)
      if (d < 90 && (!best || d < best.d)) best = { d, o }
    }
    return act(best?.o)
  }

  let rubbed = 0
  function update(dt, t) {
    now = t
    S.time = time()
    for (const j of jobs) {
      j.t += dt
      const u = Math.min(1, j.t / j.len)
      if (j.f(u, dt, j) || u >= 1) { jobs.delete(j); j.end?.() }
    }
    wells(dt); televise(); hearth(dt); curtain(dt); clock()
    if (cord) { cord.rest(); cord.move('pull', V(0, -.045 * tug, 0)); cord.group.updateMatrixWorld(true) }
    glow.tv = tvK
    shine()
    const s = S.scrub > .8                                           // 母亲搓衣服：走近了听得见
    if (s && !rubbed && A.mother && flat(A.mother.o.x, A.mother.o.z) < 4) sound.scrub(A.mother.o)
    rubbed = s
    list = near()
    ui.show(list.map(o => ({ id: o.id, name: o.name() })))
  }
  function added(group) {                                           // 一个区装好了，把里头用得着的东西认出来
    gather(group)
    for (const g of group.children) {
      if (g.name === '叶_竹竿') takePole(g)
      if (g.name === '叶_表针时') hands.时 = g
      if (g.name === '叶_表针分') hands.分 = g
    }
  }
  return { update, added, tap, first: () => act(list[0]), go: id => act(list.find(o => o.id === id)), get list() { return list.map(o => o.id) }, bag, things }
}
