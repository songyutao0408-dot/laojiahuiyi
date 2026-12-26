// 一直在动的人和动物：骨头是 Blender 那边配好的（rig.py），这里只管每根骨头这一刻转多少
// 骨头静止时都不带转角，用的是世界坐标；A.x / A.y / A.z 是这个人自己的左、后、上
import * as THREE from 'three'

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z)
const Q = () => new THREE.Quaternion()
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x))
export const ease = (x, a = 0, b = 1) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t) }
const { sin, cos, PI, exp } = Math
const hash = n => { const s = sin(n * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s) }
// 慢慢飘的随机数，-1..1
const drift = (t, seed = 0) => { const i = Math.floor(t), f = ease(t - i); return (hash(i + seed * 57) * (1 - f) + hash(i + 1 + seed * 57) * f) * 2 - 1 }
const TAU = PI * 2, UP = V(0, 1, 0), ONE = V(1, 1, 1)

const _q = Q(), _v = V(), _m = new THREE.Matrix4(), _x = V(), _y = V(), _z = V()
const basis = (a, n, out) => {                                     // 一根骨头的朝向 + 弯曲的那个面
  _x.copy(a).normalize(); _z.copy(n).normalize(); _y.crossVectors(_z, _x)
  return out.setFromRotationMatrix(_m.makeBasis(_x, _y, _z))
}

class Actor {
  constructor(info, scene) {
    Object.assign(this, info)
    const [x, y, z] = info.frame.m.map(v => V(...v))
    this.size = z.length()
    this.x = x.normalize(); this.y = y.normalize(); this.z = z.normalize()
    this.o = V(...info.frame.at)
    this.list = info.bones.map(b => Object.assign(new THREE.Bone(), { name: b.n, at: V(...b.at) }))
    this.b = {}
    this.group = new THREE.Group()
    info.bones.forEach((b, i) => {
      const o = this.list[i], up = this.list[b.p]
      ;(up || this.group).add(o)
      o.home = o.at.clone().sub(up ? up.at : V())
      o.position.copy(o.home)
      this.b[b.n] = o
    })
    scene.add(this.group)
    this.group.updateMatrixWorld(true)
    this.skeleton = new THREE.Skeleton(this.list, this.list.map(b => new THREE.Matrix4().makeTranslation(-b.at.x, -b.at.y, -b.at.z)))
    this.arms = {}
  }
  dir(x, y, z) { return V().addScaledVector(this.x, x).addScaledVector(this.y, y).addScaledVector(this.z, z) }
  pt(x, y, z) { return this.dir(x, y, z).multiplyScalar(this.size).add(this.o) }
  rest() { for (const b of this.list) { b.position.copy(b.home); b.quaternion.identity(); b.scale.set(1, 1, 1) } }
  turn(name, axis, a) { const b = this.b[name]; b.quaternion.premultiply(_q.setFromAxisAngle(axis, a)); return this }
  move(name, d) { this.b[name].position.add(d); return this }
  // 跟着这根骨头走的一个点，现在在哪
  now(name, p, out = V()) { const b = this.b[name]; b.updateWorldMatrix(true, false); return out.copy(p).sub(b.at).applyMatrix4(b.matrixWorld) }
  spin(name, out = Q()) { return this.b[name].getWorldQuaternion(out) }
  /** 手伸到 goal：肩、肘自己算；hand 是手掌比原来多转多少（世界里） */
  reach(s, goal, hand = null) {
    const u = this.b['uarm.' + s], l = this.b['larm.' + s], h = this.b['hand.' + s]
    const R = this.arms[s] ||= (() => {
      const d1 = l.at.clone().sub(u.at), d2 = h.at.clone().sub(l.at), n = d1.clone().cross(d2)
      return { d1, d2, l1: d1.length(), l2: d2.length(), n, q1: basis(d1, n, Q()).invert(), q2: basis(d2, n, Q()).invert(), pole: (w => d1.clone().addScaledVector(w, -d1.dot(w)))(d1.clone().add(d2).normalize()) }          // pole：胳膊肘原来往哪边拐
    })()
    u.parent.updateWorldMatrix(true, false)
    const P = u.parent.getWorldQuaternion(Q()), S = u.position.clone().applyMatrix4(u.parent.matrixWorld)
    const d = goal.clone().sub(S), L = clamp(d.length(), Math.abs(R.l1 - R.l2) + .01, (R.l1 + R.l2) * .9985)
    d.normalize()
    const c = clamp((R.l1 ** 2 + L * L - R.l2 ** 2) / (2 * R.l1 * L), -1, 1), p = R.pole.clone().applyQuaternion(P)
    p.addScaledVector(d, -p.dot(d)).normalize()
    const a = d.clone().multiplyScalar(c).addScaledVector(p, Math.sqrt(1 - c * c)).multiplyScalar(R.l1), b = d.clone().multiplyScalar(L).sub(a), n = a.clone().cross(b)
    if (n.dot(R.n.clone().applyQuaternion(P)) < 0) n.negate()
    const w1 = basis(a, n, Q()).multiply(R.q1), w2 = basis(b, n, Q()).multiply(R.q2)
    u.quaternion.copy(P.invert()).multiply(w1)
    l.quaternion.copy(w1).invert().multiply(w2)
    h.quaternion.copy(w2).invert()
    if (hand) h.quaternion.multiply(hand)
    return this
  }
  breathe(k, t, name = 'chest') { const s = 1 + k * sin(t); this.b[name].scale.set(s, 1 + (s - 1) * .4, s) }
}

const BACK = .228                                                  // 静止时手掌离弟弟的背有多远

export function makeActs(info, scene, walk) {
  const A = {}
  for (const r of info.rigs || []) A[r.name] = new Actor(r, scene)
  const S = { swing: 0, big: 0, pet: 0, petOn: -99, blow: 0, scrub: 0, pull: 0, pump: 0 }

  // 接上模型：普通网格换成带骨头的
  function bind(mesh, name) {
    const a = A[name] || A[name.replace(/\d{3}$/, '')]
    const g = mesh.geometry, B = g.attributes._bone, W = g.attributes._weight
    if (!a || !B || !W) return mesh
    const n = B.count, I = new Uint8Array(n * 4), F = new Float32Array(n * 4)
    for (let i = 0; i < n; i++) {
      let s = 0
      for (let k = 0; k < 4; k++) { I[i * 4 + k] = Math.round(B.getComponent(i, k) * 255); s += F[i * 4 + k] = W.getComponent(i, k) }
      for (let k = 0; k < 4; k++) F[i * 4 + k] /= s || 1
    }
    g.setAttribute('skinIndex', new THREE.BufferAttribute(I, 4))
    g.setAttribute('skinWeight', new THREE.BufferAttribute(F, 4))
    g.deleteAttribute('_bone'); g.deleteAttribute('_weight')
    const o = new THREE.SkinnedMesh(g, mesh.material)
    o.name = mesh.name
    o.castShadow = mesh.castShadow; o.receiveShadow = mesh.receiveShadow; o.renderOrder = mesh.renderOrder
    mesh.updateMatrix()
    o.matrix.copy(mesh.matrix); o.matrix.decompose(o.position, o.quaternion, o.scale)
    o.matrixAutoUpdate = false
    o.updateMatrixWorld(true)
    o.bind(a.skeleton, o.matrixWorld)
    g.computeBoundingSphere()
    o.boundingSphere = g.boundingSphere.clone()                    // 动起来会超出原来的范围，留点余量
    o.boundingSphere.radius += ({ boy6: .9, 小鸡: .4 }[a.kind === '小鸡' ? '小鸡' : a.name] || .3) / o.scale.x
    return o
  }

  // ---------------------------------------------------------------- 各人各样
  const act = {
    mother(a, t) {                                                 // 搓八九下，歇一口气，把衣服提一提再接着搓
      const T = 10.5, u = t % T, on = ease(u, 0, .5) * (1 - ease(u, 8.6, 9.1)), lift = ease(u, 8.8, 9.3) * (1 - ease(u, 9.7, 10.4))
      const w = TAU * 1.02 * t, s = sin(w) + .16 * sin(2 * w + .6), board = V(...a.board)
      S.scrub = on * Math.abs(cos(w))
      a.turn('spine', a.x, -.030 * s * on - .035 * lift).turn('chest', a.x, -.026 * sin(w - .25) * on - .03 * lift)
      a.turn('neck', a.x, .020 * s * on).turn('head', a.x, .012 * sin(w - .5) * on + .05 * drift(t * .3, 3)).turn('head', a.z, .07 * drift(t * .22, 5))
      a.breathe(.006, t * 1.5)
      const m = board.clone().multiplyScalar(.052 * s * on + .02 * lift).addScaledVector(a.z, .045 * lift)
      a.move('cloth', m)
      const tilt = Q().setFromAxisAngle(a.x, -.10 * s * on - .15 * lift)
      for (const k of 'LR') a.reach(k, a.b['hand.' + k].at.clone().add(m), tilt)
    },
    大黄(a, t) {
      const p = S.pet, wag = 1 + .9 * p, w = TAU * (1.75 * t + S.wag)
      const amp = (.30 + .10 * drift(t * .35, 1)) * wag
      for (let i = 0; i < 4; i++) a.turn('tail' + i, a.z, amp * [.8, .5, .45, .45][i] * sin(w - i * .55))
      a.turn('body', a.z, .012 * p * sin(w + 1))
      a.breathe(.014, t * 2.6)
      const rub = p * sin(TAU * .85 * (t - S.petOn))
      a.turn('neck', a.x, .02 * drift(t * .4, 2) + p * .20 + rub * .07).turn('neck', a.z, .03 * drift(t * .3, 4) + p * .04)
      a.turn('head', a.x, .03 * drift(t * .5, 6) + p * .16 + rub * .09).turn('head', a.y, .05 * drift(t * .33, 8) + p * .10 * sin(TAU * .42 * (t - S.petOn))).turn('head', a.z, .05 * drift(t * .27, 9) * (1 - p))
      const flick = k => { const u = (t * .16 + k * .43) % 1; return u < .05 ? sin(u / .05 * PI) : 0 }
      for (const [k, s] of [['L', 1], ['R', -1]]) {
        a.turn('ear.' + k, a.x, -.62 * p - .22 * flick(s)).turn('ear.' + k, a.y, .30 * p * s)
        const blink = u => (u % 4.3 < .16 ? sin((u % 4.3) / .16 * PI) : 0), shut = clamp(p * .92 + blink(t + .1))
        const up = a.z.clone().applyAxisAngle(a.x, -26 * PI / 180)      // 头本来就仰着 26 度
        a.b['lid.' + k].position.addScaledVector(up, -.0085 * shut * a.size)
        a.b['low.' + k].position.addScaledVector(up, .0040 * shut * a.size)
        const e = a.b['eye.' + k]                                     // 眼珠沿着眼皮合的方向压扁，成一条弯弯的缝
        if (e) { e.quaternion.setFromUnitVectors(UP, up); a.b['ball.' + k].quaternion.copy(e.quaternion).invert(); e.scale.set(1.12, 1 - .80 * shut, 1.12).lerp(ONE, 1 - shut) }
      }
    },
    father(a, t) {                                                 // 右手在狗头上一下一下地摸，狗头动手也跟着
      a.breathe(.005, t * 1.35)
      a.turn('spine', a.y, .010 * sin(t * .45)).turn('chest', a.x, .008 * sin(t * .62))
      a.turn('head', a.x, .035 * drift(t * .28, 1) + .05 * S.pet).turn('head', a.z, .05 * drift(t * .21, 2))
      const d = A.大黄
      if (!d) return
      const h = a.b['hand.R'], g = d.now('head', h.at), spin = d.spin('head')
      const s = sin(TAU * (.30 + .12 * S.pet) * t), back = d.dir(0, 1, -.35).normalize().applyQuaternion(spin)
      g.addScaledVector(back, .022 * s + .006).addScaledVector(d.z, .004 * cos(TAU * .30 * t) + .004)
      a.reach('R', g, spin.slerp(Q(), .35).multiply(Q().setFromAxisAngle(a.x, .06 * s)))
    },
    girl(a, t) {                                                   // 隔几秒往灶膛里捅两下
      const T = 5.6, u = (t + 1.3) % T, k = i => ease(u, i, i + .42) * (1 - ease(u, i + .5, i + 1.05)), p = k(.2) + .75 * k(1.35), look = ease(u, 2.9, 3.4) * (1 - ease(u, 4.7, 5.2))
      a.breathe(.006, t * 1.7)
      a.turn('spine', a.x, .045 * p).turn('chest', a.x, .035 * p)
      a.turn('head', a.x, -.03 * p - .05 * look + .02 * drift(t * .4, 1)).turn('head', a.z, .10 * look * drift(Math.floor((t + 1.3) / T) * 1.7, 2) + .03 * drift(t * .3, 5))
      const stick = a.dir(-.072, -.973, -.186).normalize()
      a.reach('R', a.b['hand.R'].at.clone().addScaledVector(stick, .085 * p - .012 * look).addScaledVector(a.z, .006 * sin(u * 9) * p))
      S.poke = p
    },
    boy6(a, t, dt) {                                               // 绳子、板、弟弟是一根骨头，绕着枝子转；小腿自己甩
      const w = TAU / 2.36
      S.big = S.big * exp(-dt / 9)
      S.phase = (S.phase ?? 0) + w * dt
      S.amp = (S.amp ?? .17) + ((.17 + S.big) - (S.amp ?? .17)) * (1 - exp(-dt * 1.4))
      const A0 = S.amp, f = sin(S.phase)
      S.angle = A0 * f + A0 * A0 * .7                             // 往前荡得远些，往后有哥哥接着
      a.turn('swing', V(...a.axis), S.angle * S.side)
      const kick = sin(S.phase + .75)
      for (const [k, s] of [['L', 0], ['R', .22]]) a.turn('lleg.' + k, a.x, -(A0 * 1.5 + .05) * sin(S.phase + .75 + s) - A0 * .35).turn('uleg.' + k, a.x, -A0 * .10 * (1 + kick))
      a.turn('head', a.x, -.5 * A0 * f + .03 * drift(t * .5, 1)).turn('head', a.z, .09 * drift(t * .3, 2)).turn('head', a.y, .05 * drift(t * .4, 3))
      a.breathe(.006, t * 2)
    },
    boy8(a, t) {                                                   // 弟弟荡回来，两手接住背，顺着劲往前送，够不着了松开等下一回
      const b = A.boy6, th = S.angle, A0 = S.amp, go = cos(S.phase)  // go > 0 正往前走
      a.breathe(.006, t * 2.1)
      const lean = .035 + .10 * ease(go, -.2, .6) * (1 - ease(th, .05, A0)) - .13 * ease(-th, .12, .30)
      a.turn('spine', a.x, lean * .6).turn('chest', a.x, lean * .5)
      a.turn('head', a.x, -lean * .7 + .03 * drift(t * .4, 5)).turn('head', a.z, .06 * drift(t * .3, 6))
      const away = ease(th, .05, A0 * .95), L = .012 + .055 * ease(go, -.3, .5) - .13 * away          // 手最远伸到哪：往前送的时候多伸一点，弟弟荡远了就收回来
      for (const [k, s] of [['L', 1], ['R', -1]]) {
        const h = a.b['hand.' + k].at, c = b.now('swing', h.clone().addScaledVector(a.y, -BACK)).sub(h)
        const y = -L, d = c.dot(a.y) - y, y1 = y + .5 * (d + Math.sqrt(d * d + .0004)), on = ease(d, -.05, .01)          // 顶着背就跟着背走，不顶着就停在原地
        const g = h.clone().addScaledVector(a.y, y1).addScaledVector(a.z, c.dot(a.z) * .5 * on - .02 * (1 - on) - .05 * away)
        a.reach(k, g, Q().setFromAxisAngle(a.x, .16 * (1 - on) - .10 * on))
      }
    },
    猪0(a, t) {                                                    // 拱食：头一点一点的，隔一阵抬起来嚼两口
      const T = 13, u = t % T, up = ease(u, 9.6, 10.4) * (1 - ease(u, 12, 12.8)), e = 1 - up, w = TAU * 1.25 * t
      a.turn('neck', a.x, .05 * sin(w) * e - .10 * up).turn('head', a.x, .07 * sin(w - .5) * e - .16 * up + .03 * up * sin(TAU * 2.1 * t)).turn('head', a.z, .10 * drift(t * .8, 1))
      for (const [k, s] of [['L', 1], ['R', -1]]) a.turn('ear.' + k, a.x, .16 * sin(w - 1.4) * e).turn('ear.' + k, a.y, .06 * s * sin(w - 1.2))
      a.breathe(.014, t * 2.3, 'belly')
      a.turn('tail', a.z, .5 * sin(t * 3.1) * (.4 + .6 * Math.abs(drift(t * .5, 4)))).turn('tail', a.x, .2 * sin(t * 4.7))
    },
    猪1(a, t) {                                                    // 趴着打盹，肚子一起一伏，耳朵偶尔扇一下
      a.breathe(.024, t * 1.35, 'belly')
      a.turn('neck', a.x, .012 * sin(t * 1.35 - .6)).turn('head', a.z, .02 * drift(t * .2, 7))
      const u = t % 6.7, f = u < .5 ? sin(u / .5 * TAU * 2) * (1 - u / .5) : 0
      a.turn('ear.L', a.y, .35 * f).turn('ear.R', a.y, -.12 * f).turn('tail', a.z, .4 * (u > 3 && u < 4 ? sin((u - 3) * TAU * 2) : 0))
    },
    大公鸡(a, t, dt) {                                             // 头一顿一顿地看，隔一阵伸长脖子打鸣
      const every = S.time === 'dawn' ? 17 : 41, u = (t + 6) % every, crow = ease(u, 0, .5) * (1 - ease(u, 2.3, 2.9)), flap = u > every - .9 ? sin((u - every + .9) / .9 * PI) : 0
      const i = Math.floor(t / .9), look = n => (hash(n * 3.7) - .5) * 1.5 * (hash(n) > .45 ? 1 : .35), q = ease((t / .9) % 1, 0, .16)
      const yaw = (look(i - 1) * (1 - q) + look(i) * q) * (1 - crow), j = i - 1, peck = hash(Math.floor(t / 7.3) * 5.1) > .55 ? (v => ease(v, .3, .55) * (1 - ease(v, 1.5, 1.8)))(t % 7.3) * (1 - crow) : 0
      const tap = peck * Math.max(0, sin(t * 17)) * .25
      a.turn('neck0', a.z, yaw * .25).turn('neck1', a.z, yaw * .35).turn('head', a.z, yaw * .5).turn('head', a.y, (hash(j) - .5) * .3 * (1 - crow))
      a.turn('body', a.x, -.20 * crow + .52 * peck).turn('neck0', a.x, .10 * crow + .62 * peck + tap).turn('neck1', a.x, .02 * crow + .55 * peck).turn('head', a.x, -.75 * crow + .25 * peck)
      a.b.neck1.position.addScaledVector(a.z, .018 * crow); a.b.head.position.addScaledVector(a.z, .022 * crow)
      a.turn('tail', a.x, .06 * sin(t * 1.3) + .15 * crow - .3 * peck)
      for (const [k, s] of [['L', 1], ['R', -1]]) a.turn('wing.' + k, a.y, -s * flap * (.55 + .5 * sin(t * 30)))
      S.crow = crow
    },
    小鸡(a, t, dt, me) {                                           // 在自己那一小片里溜达、啄食；人走近了躲开两步
      const c = a.me ||= { x: 0, z: 0, yaw: 0, to: null, until: hash(a.o.x * 7) * 3, down: +a.peck, n: Math.floor(hash(a.o.z * 9) * 100), step: 0 }
      const r = s => hash(c.n * 13.7 + s + a.o.x)
      const ground = (x, z) => {                                    // 地不平，7 × 7 的高低
        const u = clamp(x / .1 + 3, 0, 5.999), v = clamp(-z / .1 + 3, 0, 5.999), i = Math.floor(u), j = Math.floor(v), f = u - i, g = v - j, G = a.ground
        return (G[i][j] * (1 - f) + G[i + 1][j] * f) * (1 - g) + (G[i][j + 1] * (1 - f) + G[i + 1][j + 1] * f) * g
      }
      const px = me ? a.o.x + c.x - me.x : 9, pz = me ? a.o.z + c.z - me.z : 9, near = Math.hypot(px, pz)
      if (near < .75 && !c.flee) { const k = Math.atan2(pz, px); c.to = [cos(k) * .28, sin(k) * .28]; c.flee = 1; c.until = t + 2 }
      if (near > 1.1) c.flee = 0
      if (t > c.until && !c.flee) {
        c.n++
        if (r(1) < .55) { const k = r(2) * TAU, d = .06 + r(3) * .20; c.to = [cos(k) * d, sin(k) * d]; c.until = t + 2.5 }
        else { c.to = null; c.until = t + 1.2 + r(4) * 3 }
        c.peck = !c.to && r(5) < .75
      }
      let v = 0
      if (c.to) {
        const dx = c.to[0] - c.x, dz = c.to[1] - c.z, d = Math.hypot(dx, dz)
        if (d > .012) {
          const want = Math.atan2(dx, dz) - Math.atan2(-a.y.x, -a.y.z), e = Math.atan2(sin(want - c.yaw), cos(want - c.yaw))
          c.yaw += clamp(e, -dt * 7, dt * 7)
          v = (c.flee ? .34 : .13) * Math.max(0, cos(e))
          const h = c.yaw + Math.atan2(-a.y.x, -a.y.z), x = c.x + sin(h) * v * dt, z = c.z + cos(h) * v * dt
          if (free(a.o.x + x, a.o.z + z, a)) { c.x = x; c.z = z } else { c.to = null; v = 0 }
        } else c.to = null
      }
      c.step += v * dt * 62
      c.v = (c.v || 0) + (Math.min(v / .13, 1.6) - (c.v || 0)) * (1 - exp(-dt * 12))
      const down = c.peck && !c.to ? .72 + .28 * sin(t * 11 + a.o.x) : 0
      c.down += (down - c.down) * (1 - exp(-dt * 11))
      const p = c.down - a.peck
      a.move('root', V(c.x, ground(c.x, c.z), c.z)).turn('root', a.z, c.yaw)
      a.turn('body', a.x, p * .52 + .05 * c.v).turn('body', a.y, .06 * c.v * sin(c.step)).turn('neck', a.x, p * 1.25 + .10 * c.v * sin(c.step * 2)).turn('neck', a.z, .5 * drift(t * 1.3, a.o.x) * (1 - c.down))
      a.move('body', V(0, .002 * c.v * Math.abs(sin(c.step)), 0))
      a.turn('leg.L', a.x, .55 * c.v * sin(c.step)).turn('leg.R', a.x, -.55 * c.v * sin(c.step))
    },
  }
  const chicks = Object.values(A).filter(a => a.kind === '小鸡')
  const free = (x, z, a) => walk.solids.every(b => {
    const dx = x - b.x, dz = z - b.z, u = Math.abs(dx * b.c + dz * b.s) - b.w, v = Math.abs(-dx * b.s + dz * b.c) - b.d
    return Math.hypot(Math.max(u, 0), Math.max(v, 0)) > .07 || Math.max(u, v) > .07
  }) && chicks.every(c => c === a || Math.hypot(c.o.x + (c.me?.x || 0) - x, c.o.z + (c.me?.z || 0) - z) > .10)
  if (A.boy6) {                                                    // 哪边是往前：坐着的人脸朝哪
    const d = V(...A.boy6.axis).cross(V(0, -1, 0))
    S.side = Math.sign(d.dot(A.boy6.y)) * -1
  }

  /** t：画面时间（秒）；me：人在哪（走进去的时候） */
  function update(dt, t, me) {
    S.pet += ((t < S.petOn + 5 ? 1 : 0) - S.pet) * (1 - exp(-dt * (t < S.petOn + 5 ? 5 : 2)))
    S.wag = (S.wag || 0) + dt * 1.1 * S.pet
    for (const n of ['mother', '大黄', 'father', 'girl', 'boy6', 'boy8', '猪0', '猪1', '大公鸡']) if (A[n]) { A[n].rest(); act[n](A[n], t, dt); A[n].group.updateMatrixWorld(true) }
    for (const a of chicks) { a.rest(); act.小鸡(a, t, dt, me); a.group.updateMatrixWorld(true) }
  }
  function still() { for (const a of Object.values(A)) { a.rest(); a.group.updateMatrixWorld(true) } }
  return { A, S, bind, update, still }
}
