import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
import { loadLook, makeOutput } from './look.js'
import { decoder, get, image, raw, redirect, page } from './files.js'
import { layered, softShadows } from './shadow.js'
import { beamIn, card, fire, glass, haze, leaf, lights, lit, wind } from './materials.js'
import { makeBulb, makeSky, makeSmoke, mist } from './air.js'
import { EYE, makeWalk, whereAt } from './walk.js'
import { makeInput } from './input.js'
import { makeActs } from './act.js'
import { makePlay } from './play.js'
import { makeSound } from './sound.js'

const q = new URLSearchParams(location.search)
const $ = s => document.querySelector(s)
const bar = $('#bar i'), load = $('#load')
const touch = matchMedia('(pointer: coarse)').matches
if (touch) document.body.classList.add('touch')
window.addEventListener('error', e => { $('#err').textContent = '出错了：' + e.message })

// ------------------------------------------------------------ 画质：高清、流畅两档，页面上点一下就换（setQuality），不用重开；每档里跑不动再逐级往下降
const weak = touch || (navigator.deviceMemory || 8) < 6 || (navigator.hardwareConcurrency || 8) < 4
const asked = q.get('quality'), kept = (() => { try { return localStorage.getItem('quality') } catch { return null } })()
let picked = !!(asked || kept)                                    // 人自己挑过：不替他换
let low = asked ? asked === 'low' : kept ? kept === 'low' : weak
let lite = asked ? low : weak && low                             // 用小贴图（_s）：电脑上的“流畅”仍用大贴图，不然糊
const auto = q.get('autoperf') !== 'off'
const levels = () => [...new Set((!low ? [2, 1.5, 1.25, 1] : touch ? [1.5, 1.25, 1, .8, .65] : [1, .85, .7]).map(v => Math.min(devicePixelRatio, v)))]          // 高清不低于屏幕的一比一
let level = 0

const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', stencil: false, preserveDrawingBuffer: q.has('hold') })
renderer.shadowMap.enabled = true
renderer.shadowMap.type = THREE.BasicShadowMap
renderer.shadowMap.autoUpdate = false
renderer.toneMapping = THREE.NoToneMapping
renderer.outputColorSpace = THREE.LinearSRGBColorSpace
document.body.prepend(renderer.domElement)
const cv = renderer.domElement

const soft = /swiftshader|llvmpipe|basic render|software/i.test((g => { const x = g.getExtension('WEBGL_debug_renderer_info'); return g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER) })(renderer.getContext()))          // 没用上显卡，全靠处理器硬画
const scene = new THREE.Scene()
const camera = new THREE.PerspectiveCamera(45, 1, .05, 600)
const orbit = new OrbitControls(camera, cv)
orbit.enableDamping = true

const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: low ? 2 : 4, colorSpace: THREE.NoColorSpace })
const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)
const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2))
quad.frustumCulled = false

function resize() {
  const w = innerWidth, h = innerHeight
  const L = levels(), fine = L[level = Math.min(level, L.length - 1)], full = low ? Math.min(devicePixelRatio, 1.5) : fine
  renderer.setPixelRatio(full)
  renderer.setSize(w, h)
  const s = renderer.getDrawingBufferSize(new THREE.Vector2()).multiplyScalar(fine / full).floor()          // 流畅：场景画小一点，最后一遍放大、把边收利落
  rt.setSize(s.x, s.y)
  if (out) { out.uniforms.crisp.value = low && fine < full ? .8 : 0; out.uniforms.px.value.set(1 / s.x, 1 / s.y) }
  camera.aspect = w / h
  camera.updateProjectionMatrix()
}
addEventListener('resize', resize)

// ------------------------------------------------------------ 三种视角
const input = makeInput(cv, $('#stick'))
let view = '', walk = null, yaw = -Math.PI / 2, pitch = 0, fov = 68, bob = 0, tip = 0
const fixed = q.get('cam') ? q.get('cam').split(',').map(Number) : null

const HELP = {                                                    // 用鼠标的、用手指的
  walk: ['W A S D 或方向键走，按住 Shift 跑；按住鼠标拖动转头，滚轮看得更宽', '左下角圆盘走路，画面上滑动转头，两指捏合看得更宽'],
  orbit: ['按住鼠标拖动转着看，滚轮拉近拉远', '一根手指转着看，两指捏合拉近拉远'],
  top: ['按住鼠标拖动挪位置，滚轮拉近拉远', '一根手指挪位置，两指捏合拉近拉远'],
}

function setView(v) {
  if (v === view) return
  view = v
  document.body.dataset.view = v
  for (const b of document.querySelectorAll('#views button')) b.classList.toggle('on', b.dataset.v === v)
  input.on = v === 'walk'
  orbit.enabled = v !== 'walk'
  camera.up.set(0, 1, 0)
  $('#help').textContent = HELP[v][+document.body.classList.contains('touch')]
  $('#help').classList.add('on')
  tip = performance.now() + 6000
  if (v === 'walk') {
    camera.fov = fov = wide()
  } else if (v === 'top') {                                      // 上北，能放大、能拖
    camera.fov = 32
    const tall = innerWidth / innerHeight < .9
    orbit.target.set(0, 0, 0)
    camera.position.set(0, tall ? 52 : 38, .04)
    Object.assign(orbit, { enableRotate: false, minDistance: 8, maxDistance: 80, minPolarAngle: 0, maxPolarAngle: .001, screenSpacePanning: true })
    orbit.mouseButtons.LEFT = THREE.MOUSE.PAN
    orbit.touches.ONE = THREE.TOUCH.PAN
  } else {                                                       // 从东南斜上方看
    camera.fov = 38
    const k = innerWidth / innerHeight < .9 ? 1.6 : 1
    orbit.target.set(0, .6, -.4)
    camera.position.set(15.5 * k, 13.5 * k, 19 * k)
    Object.assign(orbit, { enableRotate: true, minDistance: 2, maxDistance: 60, minPolarAngle: .05, maxPolarAngle: Math.PI * .49, screenSpacePanning: false })
    orbit.mouseButtons.LEFT = THREE.MOUSE.ROTATE
    orbit.touches.ONE = THREE.TOUCH.ROTATE
  }
  camera.updateProjectionMatrix()
  orbit.update()
}
for (const b of document.querySelectorAll('#views button')) b.addEventListener('click', () => setView(b.dataset.v))

const wide = () => innerWidth / innerHeight < .9 ? 84 : 68         // 手机竖着拿，左右看得太窄，放宽
function stroll(dt) {
  const k = .0042 * camera.fov / 68
  yaw -= input.lookX * k
  pitch = Math.max(-1.35, Math.min(1.35, pitch - input.lookY * k))
  fov = Math.max(wide(), Math.min(105, fov + input.zoom))
  input.lookX = input.lookY = input.zoom = 0
  if (Math.abs(camera.fov - fov) > .01) { camera.fov += (fov - camera.fov) * (1 - Math.exp(-dt * 10)); camera.updateProjectionMatrix() }
  const [x, y, run] = input.move()
  let moved = false
  if (x || y) {
    const v = (run ? 3.2 : 1.5) * dt, s = Math.sin(yaw), c = Math.cos(yaw)
    moved = walk.step((x * c - y * s) * v, (-x * s - y * c) * v)
  }
  walk.settle(dt)
  bob += moved ? dt * (run ? 11 : 7.4) : 0
  const p = walk.pos
  camera.position.set(p.x, p.y + EYE + (moved ? Math.sin(bob) * .012 : 0), p.z)
  camera.rotation.set(pitch, yaw, 0, 'YXZ')
}

// ------------------------------------------------------------ 声音、按钮
const quiet = q.get('music') === 'off' || q.has('hold') || q.has('cam')
const sound = makeSound(at => {
  const d = new THREE.Vector3().copy(at).sub(camera.position), r = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion)
  return { far: d.length(), side: d.length() > .01 ? d.normalize().dot(r) : 0 }
})
const note = $('#note')
sound.music.onchange = v => { note.classList.toggle('off', !v); note.setAttribute('aria-pressed', v); note.title = v ? '关掉音乐' : '打开音乐' }
if (quiet) sound.music.on = false
sound.music.onchange(sound.music.on)
note.addEventListener('click', () => { sound.music.started = true; sound.music.set(!sound.music.on) })
let shown = ''
const ui = {
  show(list) {                                                     // 底下的大按钮：站在哪儿能做什么
    const k = list.map(o => o.id + o.name).join()
    if (k === shown) return
    shown = k
    const box = $('#acts'), key = document.body.classList.contains('touch') ? '' : '<kbd>E</kbd>'
    box.replaceChildren(...list.map((o, i) => {
      const b = document.createElement('button')
      b.innerHTML = o.name + (i ? '' : key)
      b.dataset.id = o.id
      b.addEventListener('pointerdown', e => { e.preventDefault(); play.go(o.id) })
      b.addEventListener('click', e => { if (!e.detail) play.go(o.id) })          // 键盘选中按回车
      return b
    }))
  },
  bag(b) {
    const s = Object.entries(b).filter(e => e[1]).map(e => `${e[0]} ${e[1]}`).join('　')
    $('#bag').textContent = '兜里：' + s
    $('#bag').classList.toggle('on', !!s)
  },
}
addEventListener('keydown', e => { if (e.code === 'KeyE' && !e.repeat && app.ready) play?.first() })
let acts, play

const app = window.__app = { THREE, scene, camera, controls: orbit, renderer, input, setView, ready: false, get low() { return low } }

// ------------------------------------------------------------ 加载
const man = new THREE.LoadingManager().setURLModifier(redirect)
const TIMES = ['dawn', 'noon', 'dusk', 'night']
let time = TIMES.includes(q.get('time')) ? q.get('time') : 'dusk'
const LAYERS = { kitchen: ['fire'], west: ['lamp', 'tv'], yard: ['lamp', 'fire'] }       // 能开关的光照得到哪几个区
const glow = { fire: 1, lamp: +(q.get('lamp') === 'on'), tv: +(q.get('tv') === 'on') }
const TAP = { x: 0, y: 0, t: 0, n: 0 }
const R = {}                                                      // 每个区域：范围、环境反光、曝光
let info, light, layers, look, ktx, sun, shade, out, pmrem, sky, smoke
const names = { yard: '院子', far: '院外', west: '西北屋', east: '东北屋', kitchen: '厨房' }

const pano = (buf, [w, h]) => {
  const e = new THREE.DataTexture(new Uint16Array(buf), w, h, THREE.RGBAFormat, THREE.HalfFloatType)
  e.mapping = THREE.EquirectangularReflectionMapping
  e.minFilter = e.magFilter = THREE.LinearFilter
  e.wrapS = THREE.RepeatWrapping
  e.needsUpdate = true
  return e
}

// 一个区在某一档时间里的光：光照图、环境反光
async function skin(t, r, L) {
  const [lmap, env] = await Promise.all([lightmap(`${t}_${r}`), r === 'far' ? null : raw(`${t}_env_${r}.bin`)])
  return { t, lmap, env: env && pano(env, L.env) }
}
const lightmap = async f => Object.assign(await image(f + '.webp', u => new THREE.TextureLoader(man).loadAsync(u)), { colorSpace: THREE.NoColorSpace, flipY: false, channel: 1, generateMipmaps: false, minFilter: THREE.LinearFilter })

// 换上：只换贴图和几个数，材质不用重编
function wear(r, s) {
  const me = R[r], L = light.regions[r], u = me.lights.u, was = [me.lmap, me.envRT]
  me.time = s.t
  me.lmap = s.lmap
  if (s.env) { me.envRT = pmrem.fromEquirectangular(s.env); s.env.dispose() }
  if (r === 'far' && time === 'night') me.envRT = pmrem.fromEquirectangular(sky.material.uniforms.pano.value)          // 院外照不到屋里的灯，只有天
  else if (r === 'far') me.envRT = null
  me.env = me.envRT ? me.envRT.texture : R.yard.env
  me.mean = L.mean
  u.lightRange.value = L.range
  u.lightPow.value = L.pow
  u.evenAt.value = r === 'kitchen' ? L.mean + 2 * (layers.fire?.kitchen?.mean || 0) : 0          // 灶火单烘的，也算进去；西北屋的看人站在哪间，在 expose 里
  u.seenK.value = r === 'yard' || r === 'far' ? 2.2 : .25 / Math.max(L.mean, 1e-4)               // 屋里的反光也按屋里平常的亮度比，不然铁的、瓷的、上漆的全是黑的
  me.group.traverse(o => {
    if (!o.isMesh || o.userData.pane) return
    if (o.material.lightMap) o.material.lightMap = s.lmap
    o.material.envMap = me.env
  })
  for (const w of was) if (w && w !== me.lmap && w !== me.envRT) w.dispose()
}

// 能开关的光亮多少
function shine() {
  for (const r in R) for (const [i, n] of (LAYERS[r] || []).entries()) R[r].lights.u['layerK' + i].value = glow[n] * (layers[n]?.[r]?.range || 0) * (n === 'fire' && time === 'noon' ? .55 : 1)          // 大晌午，灶火没那么显
}

// 没有自己光照格子的小件（座钟的针）：每个点去找最近的、朝向差不多的邻居，用它那格光
function small(src, group) {
  src.updateMatrix()
  const s = src.geometry, g = new THREE.BufferGeometry(), n = s.attributes.position.count, P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = new Float32Array(n * 2), V = new Float32Array(n * 2)
  const v = new THREE.Vector3(), w = new THREE.Vector3(), box = new THREE.Box3(), near = []
  for (let i = 0; i < n; i++) {
    v.fromBufferAttribute(s.attributes.position, i).applyMatrix4(src.matrix).toArray(P, i * 3); box.expandByPoint(v)
    v.fromBufferAttribute(s.attributes.normal, i).toArray(N, i * 3)
    V[i * 2] = s.attributes.uv.getX(i); V[i * 2 + 1] = s.attributes.uv.getY(i)
  }
  box.expandByScalar(.05)
  for (const o of group.children) {
    const a = o.geometry.attributes
    if (!a.uv1 || a.sky || o.isSkinnedMesh) continue
    for (let i = 0; i < a.position.count; i++) if (box.containsPoint(v.fromBufferAttribute(a.position, i).applyMatrix4(o.matrix))) near.push([v.x, v.y, v.z, a.normal.getX(i), a.normal.getY(i), a.normal.getZ(i), a.uv1.getX(i), a.uv1.getY(i)])
  }
  for (let i = 0; i < n; i++) {
    let best = 1e9
    for (const q of near) {
      const d = (q[0] - P[i * 3]) ** 2 + (q[1] - P[i * 3 + 1]) ** 2 + (q[2] - P[i * 3 + 2]) ** 2 + .004 * (1 - (q[3] * N[i * 3] + q[4] * N[i * 3 + 1] + q[5] * N[i * 3 + 2]))
      if (d < best) { best = d; U[i * 2] = q[6]; U[i * 2 + 1] = q[7] }
    }
  }
  for (const [k, a, z] of [['position', P, 3], ['normal', N, 3], ['uv', V, 2], ['uv1', U, 2]]) g.setAttribute(k, new THREE.BufferAttribute(a, z))
  g.setIndex(s.index)
  const o = new THREE.Mesh(g)
  o.name = src.name
  o.castShadow = o.receiveShadow = true
  return o
}

const unpack = b => new Promise((ok, no) => ktx.parse(b, ok, no))
const doorGain = { value: 1 }                                     // 厨房的门洞算在院子里，可是人在厨房里看它，得按厨房的亮度
async function region(r, say = () => {}) {
  const I = info.regions[r]
  if (!I) return
  const jobs = I.pages.length * 3 + 3
  let n = 0
  const tick = x => { say(++n / jobs); return x }
  const inside = r !== 'yard' && r !== 'far'
  const own = LAYERS[r] || []
  let [dress, gltf, bin, tex] = await Promise.all([
    skin(time, r, light).then(tick),
    raw(r + '.glb').then(b => new GLTFLoader(man).setMeshoptDecoder(MeshoptDecoder).parseAsync(b, '')).then(tick),
    raw(r + '.bin').then(tick),
    Promise.all(own.map(n => layers[n]?.[r] ? lightmap(`${n}_${r}`) : null)),
  ])
  const mini = lite, max = Math.min(mini ? 4 : 8, renderer.capabilities.getMaxAnisotropy()), maps = {}
  await Promise.all(I.pages.flatMap(p => ['color', 'normal', 'orm'].map(async k => {
    const x = tick(await unpack(await raw(page(`${p}_${k}`, mini))))
    x.colorSpace = k === 'color' ? THREE.SRGBColorSpace : THREE.NoColorSpace
    x.anisotropy = max
    ;(maps[p] ||= {})[k] = x
  })))
  const L = lights(own, { kitchen: .3, west: +(q.get('even') ?? .28) }[r] || 0), gain = L.u.gain, group = new THREE.Group()
  own.forEach((n, i) => { if (tex[i]) L.u['layer' + i].value = tex[i] })
  const blank = R.yard?.env || new THREE.DataTexture(new Uint8Array(4), 1, 1)
  const kind = n => { const i = n.lastIndexOf('_'); return i < 0 ? [n, ''] : [n.slice(0, i), n.slice(i + 1)] }
  const material = name => {
    const [page, cut] = kind(name), m = maps[page]
    const s = new THREE.MeshStandardMaterial({ map: m.color, normalMap: m.normal, roughnessMap: m.orm, metalnessMap: m.orm, roughness: 1, metalness: 1, name, normalScale: new THREE.Vector2(1, -1), envMap: blank })
    if (cut === '镂空') { s.alphaTest = .5; s.side = THREE.DoubleSide }
    if (cut === '纱') { s.transparent = true; s.depthWrite = false; s.side = THREE.DoubleSide }
    return s
  }
  const parts = {}, rig = n => acts.A[n] || acts.A[n.replace(/\d{3}$/, '')]
  gltf.scene.traverse(o => { if (o.isMesh) parts[o.name] = o })
  for (let o of Object.values(parts)) {
    if (o.name.startsWith('叶_')) continue
    const who = o.geometry.attributes._bone && rig(o.name.slice(2))
    const cut = kind(o.material.name)[1]
    o.material = material(o.material.name)
    lit(o.material, dress.lmap, o.name.startsWith('厨房门洞') ? { ...L, u: { ...L.u, gain: doorGain } } : L, r === 'far' ? 'far' : cut === '亮' ? 'glow' : cut === '镂空' ? 'cut' : '', !inside, who ? who.kind === '井' ? '井' : '动' : '')
    o.material.shadowSide = THREE.DoubleSide
    o.castShadow = cut !== '纱' && r !== 'far' || o.name.startsWith('far')
    o.receiveShadow = true
    o.updateMatrix()
    o.matrixAutoUpdate = false
    if (cut === '纱') o.renderOrder = 6
    if (!who && !touch && !o.material.transparent && !o.material.alphaTest) front.add(twin(o))
    if (who) o = acts.bind(o, o.name.slice(2))
    group.add(o)
  }
  for (const i of I.instances) {
    const src = parts[i.mesh]
    if (!src) continue
    if (inside && i.kind === '小件') {                               // 座钟的针：光照借贴着它的那块东西的
      const o = small(src, group)
      o.material = material(src.material.name)
      lit(o.material, dress.lmap, L, '', false)
      group.add(o)
      continue
    }
    const cards = i.cut === '镂空', m = (cards ? card : leaf)(material(src.material.name), i.through, i.sway, i.kind === '落叶', i.tint, i.kind === '毛', r === 'far', gain, !inside)
    m.envMapIntensity = light.leaf
    if (/(发|刘海|睫毛)$/.test(i.mesh)) {                             // 细头发丝：半透明叠上去，不然是断断续续的黑线
      Object.assign(m, { transparent: true, alphaToCoverage: false, depthWrite: false, defines: { ...m.defines, FINE: '' } })
    }
    if (i.actor) {                                                  // 人和动物身上的头发、毛：跟着骨头走
      const n = src.geometry.attributes.position.count
      src.geometry.setAttribute('sky', new THREE.BufferAttribute(new Float32Array(n).fill(new Float32Array(bin, i.offset + 64, 1)[0]), 1))
      src.material = m
      src.castShadow = i.kind !== '毛'
      src.receiveShadow = true
      group.add(acts.bind(src, i.actor))
      continue
    }
    const count = i.count
    const geo = src.geometry.clone()
    geo.setAttribute('sky', new THREE.InstancedBufferAttribute(new Float32Array(bin, i.offset + i.count * 64, count), 1))
    const g = new THREE.InstancedMesh(geo, m, count)
    g.name = i.mesh
    g.instanceMatrix.array.set(new Float32Array(bin, i.offset, count * 16))
    src.updateMatrix()
    if (Math.abs(src.scale.x - 1) > 1e-6 || src.position.lengthSq() > 1e-12) {          // 压缩时网格缩放过，摆法里补回来
      const M = new THREE.Matrix4()
      for (let k = 0; k < count; k++) { g.getMatrixAt(k, M); g.setMatrixAt(k, M.multiply(src.matrix)) }
    }
    g.castShadow = !['土粒', '毛', '野草', '杨树'].includes(i.kind)
    g.receiveShadow = i.kind !== '杨树'
    g.computeBoundingSphere()
    if (count > 400) { grass.push({ g, count }); if (low) g.count = Math.ceil(count * .6) }
    group.add(g)
  }
  while (dress.t !== time) dress = await skin(time, r, light)           // 加载到一半换了时间
  R[r] = { gain, lights: L, group, maps, mini }
  wear(r, dress)
  shine()
  scene.add(group)
  play.added(group)
  if (inside || r === 'yard') panes(r)
  dirty = 3
}

// 窗玻璃：各映各跟前的景
let gb, views = []
function panes(r) {
  for (const o of R[r].group.children.filter(o => o.userData.pane)) { R[r].group.remove(o); o.geometry.dispose(); o.material.dispose() }
  const one = 512 * 256 * 8
  const dust = new THREE.Color(.43, .35, .23).multiplyScalar(light.regions.yard.mean * 3)
  for (const [i, w] of info.glass.entries()) {
    if (w.region !== r) continue
    const k = light.glass[i]
    views[k] ||= pano(gb.slice(k * one, (k + 1) * one), [512, 256])
    const g = new THREE.Mesh(new THREE.PlaneGeometry(w.w, w.h), glass(views[k], r === 'yard' ? dust : new THREE.Color(0, 0, 0)))
    g.position.set(...w.at)
    g.rotation.y = w.rot || 0
    g.renderOrder = 5
    g.userData.pane = true
    R[r].group.add(g)
  }
}

// 一档时间里不分区的东西：太阳、天、雾、烟、灯泡、玻璃映的景
const common = async t => {
  const L = await get(t + '.json')
  const [s, g] = await Promise.all([raw(t + '_sky.bin'), raw(t + '_glass.bin')])
  return { t, L, sky: pano(s, L.sky), glass: g }
}
const lamps = new THREE.Group()
function putOn(c) {
  time = c.t
  light = c.L
  document.body.dataset.time = time
  for (const b of document.querySelectorAll('#times button')) { b.classList.toggle('on', b.dataset.t === time); b.classList.remove('wait') }
  const { color, energy, angle, dir } = light.sun, to = new THREE.Vector3(...dir).normalize().negate(), night = time === 'night'
  sun.color.setRGB(...color)
  sun.intensity = energy
  sun.shadow.radius = 69 * Math.tan((angle || .5) * Math.PI / 360) / (2 * RAD)
  aim(sun.target.position.x, sun.target.position.z)
  const u = sky.material.uniforms
  u.pano.value?.dispose()
  u.pano.value = c.sky
  u.night.value = +night
  u.moon.value.copy(to)
  for (const v of views) v?.dispose()
  views = []
  gb = c.glass
  haze.value.setRGB(...light.haze)
  const beam = new THREE.Color(...color).multiplyScalar(energy), air = around(c.sky)
  const [d, tint] = light.mist, tc = new THREE.Color(...tint)
  mist.density.value = d
  mist.dir.value.copy(to)
  mist.sun.value.copy(beam).multiply(tc).multiplyScalar(.45)            // 有一半光让房子和树挡了
  mist.glow.value.copy(air).multiply(tc).multiplyScalar(.6)
  const m = smoke.material.uniforms
  m.amount.value = light.smoke
  m.sun.value.copy(beam).multiplyScalar(.6); m.sky.value.copy(air).multiplyScalar(.7); m.dir.value.copy(to)
  smoke.visible = light.smoke > 0
  bulbs()
}
function bulbs() {
  lamps.clear()
  for (const p of light.bulbs) lamps.add(makeBulb(p))
  if (glow.lamp) for (const b of info.bulbs) if (b.inner) lamps.add(makeBulb(b.at))
}
// 四周的天平均多亮
function around(t) {
  const { data, width: w, height: h } = t.image, c = [0, 0, 0], f = THREE.DataUtils.fromHalfFloat
  let sum = 0
  for (let y = 4; y < h; y += 16) {
    const k = Math.cos((y / h - .5) * Math.PI)
    for (let x = 0; x < w; x += 16) { sum += k; for (let i = 0; i < 3; i++) c[i] += k * f(data[(y * w + x) * 4 + i]) }
  }
  return new THREE.Color(...c.map(v => v / sum))
}

// 换时间：先在后头下好，再一下子换上，上一幅画面慢慢化开
let turn = 0, melt = 0, shot = null
async function setTime(t) {
  if (t === time && !setTime.next || t === setTime.next) return
  const me = ++turn
  setTime.next = t
  for (const b of document.querySelectorAll('#times button')) b.classList.toggle('wait', b.dataset.t === t)
  try {
    const c = await common(t), rs = Object.keys(R)
    const s = await Promise.all(rs.map(r => skin(t, r, c.L)))
    if (me !== turn) { c.sky.dispose(); for (const x of s) { x.lmap.dispose(); x.env?.dispose() } return }
    freeze()
    putOn(c)
    rs.forEach((r, i) => wear(r, s[i]))
    for (const r of rs) if (r !== 'far') panes(r)
    for (const r of Object.keys(R)) if (!rs.includes(r)) skin(t, r, light).then(x => { if (time === t) { wear(r, x); panes(r) } })      // 正好这会儿刚加载完的屋子
    shine()
    ev = null
    dirty = 3
  } catch (e) {
    console.error(e)
    if (me === turn) $('#more').textContent = '这一档没加载出来，再点一下试试', $('#more').classList.add('on'), setTimeout(() => $('#more').classList.remove('on'), 4000)
  }
  if (me === turn) {
    setTime.next = ''
    for (const b of document.querySelectorAll('#times button')) b.classList.remove('wait')
  }
}
function freeze() {
  const s = renderer.getDrawingBufferSize(new THREE.Vector2())
  if (!shot || shot.image.width !== s.x || shot.image.height !== s.y) { shot?.dispose(); shot = new THREE.FramebufferTexture(s.x, s.y) }
  draw(wind.value)
  renderer.copyFramebufferToTexture(shot)
  out.uniforms.old.value = shot
  melt = wind.value || 1e-3
}
for (const b of document.querySelectorAll('#times button')) b.addEventListener('click', () => setTime(b.dataset.t))

// 墙和墙的接缝有头发丝宽的缝，从黑屋子里看会漏进天光，一串白点：墙芯里竖几根黑条堵上
function trim() {
  // 门上头墙芯的两个窄边夹在墙里，谁也看不见，几乎侧着对人时却会透出来一道白：去掉
  const core = R.far?.group.getObjectByName('far0')
  if (core) {
    const g = core.geometry, P = g.attributes.position, I = g.index.array, v = new THREE.Vector3(), keep = []
    core.updateWorldMatrix(true, false)
    const side = i => { v.fromBufferAttribute(P, i).applyMatrix4(core.matrixWorld); return v.y > 1.8 && v.z > -4.25 && v.z < -4.05 && Math.abs(Math.abs(Math.abs(v.x) - 3.75) - .45) < .02 ? Math.sign(v.x) * (Math.abs(v.x) > 3.75 ? 2 : 1) : 0 }
    for (let i = 0; i < I.length; i += 3) { const a = side(I[i]); if (!(a && a === side(I[i + 1]) && a === side(I[i + 2]))) keep.push(I[i], I[i + 1], I[i + 2]) }
    g.setIndex(keep)
  }
}
function plug() {
  const m = new THREE.MeshBasicMaterial({ color: 0 })
  for (const [x0, x1, z0, z1, y0, y1] of info.rooms) {
    const X = [x0 - .08, x1 + .08], Z = [z0 - .08, z1 + .08], x = (x0 + x1) / 2, z = (z0 + z1) / 2
    const bar = (a, b, c, x, y, z) => { const o = new THREE.Mesh(new THREE.BoxGeometry(a, b, c), m); o.position.set(x, y, z); scene.add(o) }
    for (const a of X) for (const c of Z) bar(.1, y1 - y0, .1, a, (y0 + y1) / 2, c)
    for (const y of [y0 - .05, y1 + .05]) { for (const a of X) bar(.1, .06, z1 - z0 + .26, a, y, z); for (const c of Z) bar(x1 - x0 + .26, .06, .1, x, y, c) }
  }
}

// 门扇：人走近了自己推开
const leaves = []
function hang() {
  for (const m of info.moving || []) {
    const o = Object.values(R).map(r => r.group.getObjectByName('动_' + m.name)).find(Boolean)
    if (!o) continue
    const box = new THREE.Box3().setFromObject(o), c = box.getCenter(new THREE.Vector3())
    const g = new THREE.Group(), at = new THREE.Vector3(...m.at)
    g.position.copy(at)
    o.position.sub(at)
    o.updateMatrix()
    o.parent.add(g)
    g.add(o)
    const now = Math.atan2(-(c.z - at.z), c.x - at.x), to = Math.atan2(-m.inward[1], m.inward[0])
    let turn = to - now
    turn = Math.atan2(Math.sin(turn), Math.cos(turn))
    const same = leaves.find(l => l.at.distanceTo(at) < .01)      // 门上贴的福字跟着门板转，各算各的会陷进木头里
    leaves.push({ g, at, full: same ? same.full : turn - Math.sign(turn) * .14, k: 0 })
  }
}
function swing(dt) {
  if (view !== 'walk') return
  for (const l of leaves) {
    const near = Math.hypot(walk.pos.x - l.at.x, walk.pos.z - l.at.z) < 1.7 || walk.pos.z < l.at.z && walk.pos.z > l.at.z - 2.2 && Math.abs(walk.pos.x - l.at.x) < 1.2
    const k = l.k + ((near ? 1 : 0) - l.k) * (1 - Math.exp(-dt * (near ? 5 : 1.6)))
    if (Math.abs(k - l.k) > 1e-4) { l.k = k; l.g.rotation.y = l.full * k; dirty = Math.max(dirty, 1) }
  }
}

let dirty = 3
const RAD = 14.5                                                 // 影子图罩多大
async function start() {
  resize()
  const [first, ...more] = await Promise.all([common(time), raw('look.bin').then(loadLook), get('yard.json'), get('layers.json')])
  ;[look, info, layers] = more
  out = quad.material = makeOutput(look)
  resize()
  pmrem = new THREE.PMREMGenerator(renderer)
  ktx = new KTX2Loader(man).setTranscoderPath(decoder).detectSupport(renderer)
  plug()
  sky = makeSky(null)
  smoke = makeSmoke(info.chimney, low)
  scene.add(sky, smoke, lamps)

  sun = new THREE.DirectionalLight()
  sun.castShadow = true
  softShadows()
  Object.assign(sun.shadow.camera, { left: -RAD, right: RAD, top: RAD, bottom: -RAD, near: 1, far: 70 })
  sun.shadow.mapSize.setScalar(low ? 2048 : 4096)
  sun.shadow.bias = -.00012
  sun.shadow.normalBias = .012
  scene.add(sun, sun.target)
  shade = layered(renderer, sun, scene)
  putOn(first)

  walk = makeWalk(info.walk, { house: [-7.5, 7.5, -9, -4], kitchen: [-7.5, -4.5, -2, 3] })
  acts = makeActs(info, scene, walk)
  play = makePlay({ app, info, scene, camera, acts, walk, sound, glow, shine, ui, time: () => time, exposure: () => out.uniforms.exposure.value,
    relight: () => { bulbs(); shine(); dirty = 3; blink = true } })
  if (glow.lamp) bulbs()
  const share = { yard: 0, far: 0 }
  const say = () => { bar.style.width = (100 * (share.yard * .92 + share.far * .08)) + '%' }
  await region('yard', x => { share.yard = x; say() })
  await region('far', x => { share.far = x; say() })
  trim()
  hang()
  if (q.get('fov')) { camera.fov = +q.get('fov'); camera.updateProjectionMatrix() }
  setView(fixed ? 'orbit' : q.get('view') || 'walk')
  if (fixed) {
    orbit.enabled = false
    camera.fov = +q.get('fov') || 45
    camera.updateProjectionMatrix()
    camera.position.set(...fixed.slice(0, 3))
    camera.lookAt(...fixed.slice(3))
  }
  Object.assign(app, { sun, out, rt, info, walk, acts, play, sound, glow, setTime, regions: R, whereAt, setQuality, look: (a, b) => { yaw = a; pitch = b } })
  Object.defineProperties(app, { yaw: { get: () => yaw }, pitch: { get: () => pitch }, view: { get: () => view }, light: { get: () => light }, time: { get: () => time } })
  const rest = (async () => { for (const r of ['kitchen', 'west', 'east']) await region(r); $('#more').classList.remove('on'); app.all = true; if (!low && Object.values(R).some(r => r.mini)) sharper() })()
  if (fixed || q.get('wait')) await rest
  else { $('#more').classList.add('on'); rest.catch(fail) }
  // 自检拍照用：摆好机位画一张
  app.shoot = (c, f, e) => {
    renderer.setAnimationLoop(null)
    load.style.display = 'none'
    resize()
    camera.fov = f; camera.updateProjectionMatrix()
    camera.position.set(...c.slice(0, 3)); camera.lookAt(...c.slice(3))
    const at = whereAt(...c.slice(0, 3))
    if (R.west) R.west.lights.u.evenAt.value = usual(at === 'inner' ? 'inner' : 'west')
    out.uniforms.exposure.value = 2 ** (light.exposure + (at === 'yard' ? e : EV(at)))            // 屋里按人眼适应后的亮度
    dazzle()
    dirty = 1
    draw(8)
    renderer.getContext().finish()
    return JSON.stringify(renderer.info.render)
  }
  if (!q.get('hold')) renderer.setAnimationLoop(frame)
}

// 换画质：当场换，人还站在原地。流畅省的是影子的细腻、抗锯齿和画的大小
const grass = []
let hinted = false, told = false
function setQuality(v, by) {
  if (by) { picked = true; try { touch && v === 'high' ? localStorage.removeItem('quality') : localStorage.setItem('quality', v) } catch {} }          // 手机不记高清：万一内存不够，重开还是能进
  const to = v === 'low'
  if (to !== low) {
    low = to; level = slow = 0; ema = 0; n = Math.min(n, 3)
    rt.dispose(); rt.samples = low ? 2 : 4
    resize()
    for (const { g, count } of grass) g.count = low ? Math.ceil(count * .6) : count
    if (sun) {
      sun.shadow.mapSize.setScalar(low ? 2048 : 4096)
      sun.shadow.map?.dispose(); sun.shadow.map = null
      const s = makeSmoke(info.chimney, low).material
      s.uniforms = smoke.material.uniforms; smoke.material.dispose(); smoke.material = s
    }
    dirty = 3
  }
  marks()
  if (!low) return sharper()
}
const marks = () => { for (const b of document.querySelectorAll('#quality button')) { const on = (b.dataset.q === 'low') === low; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on) } }
for (const b of document.querySelectorAll('#quality button')) b.addEventListener('click', () => setQuality(b.dataset.q, '人'))
marks()
// 原来用的小贴图，换高清时一张张换成大的；手机内存小，只换颜色那张
let busy = null
function sharper() {
  lite = false
  return busy ||= (async () => {
    const b = $('#quality [data-q=high]')
    b.classList.add('wait')
    try {
      for (const r in R) if (R[r].mini) {
        for (const [p, m] of Object.entries(R[r].maps)) for (const k of touch ? ['color'] : ['color', 'normal', 'orm']) {
          if (low) return
          const from = page(`${p}_${k}`, false), x = m[k]
          if (from === page(`${p}_${k}`, true) || x.userData.big) continue
          const y = await unpack(await raw(from)), { colorSpace } = x
          x.dispose(); x.copy(y); x.colorSpace = colorSpace; x.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); x.userData.big = true; x.needsUpdate = true
        }
        R[r].mini = false
      }
    } catch (e) { console.error(e); say('高清贴图没下完，过会儿再点一次「高清」') } finally { b.classList.remove('wait'); busy = null }
  })()
}
const say = s => { $('#help').textContent = s; $('#help').classList.add('on'); tip = performance.now() + 7000 }

// 影子图跟着人走：院子整个罩得住，走出大门才挪
function aim(x, z) {
  const d = new THREE.Vector3(...light.sun.dir), c = new THREE.Vector3(x, 0, z)
  sun.position.copy(c).addScaledVector(d, -34)
  sun.target.position.copy(c)
  sun.target.updateMatrixWorld()
}

// 电脑上先把墙、地这些实心的只画一遍远近，后面被挡住的就不用再算颜色和影子。往后让一点点，两遍算得有出入也不会露窟窿
const front = new THREE.Scene(), flat = new THREE.MeshBasicMaterial({ colorWrite: false, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 4 })
front.matrixWorldAutoUpdate = false
function twin(o) {
  const m = new THREE.Mesh(o.geometry, flat)
  m.matrixWorld = o.matrixWorld                                    // 同一个矩阵：门开了跟着动
  m.userData.of = o
  return m
}
app.front = front

// ------------------------------------------------------------ 每一帧
let last = performance.now(), n = 0, slow = 0, ema = 0, ev = null
const usual = at => {                                            // 站在这屋里，四周平常多亮：按烘出来的光自己算
  if (at === 'inner' && glow.lamp) return .067 + light.regions.west.mean                         // 里屋灯拉着了：跟夜里点灯的东北屋一样亮
  const L = light.regions[at === 'inner' ? 'west' : at === 'west' && time === 'night' ? 'east' : at]          // 夜里外屋和东北屋一样的灯，里屋黑着，不能一起平均
  return Math.max(L.mean, Math.sqrt(L.mean * L.range * .012)) + (at === 'west' && time !== 'night' ? glow.lamp * .0018 + glow.tv * .0012 : 0)                       // 太阳直接照进来的屋子，眼睛睁不了那么大
}
const EV = at => {                                               // 屋里亮多少：太黑的（傍晚的厨房）也不硬提到发灰
  if (at === 'yard') return time === 'night' && view === 'walk' && !fixed ? .35 : 0          // 夜里在院子里站一会儿，眼睛也会适应一点
  const e = Math.log2(.2 / usual(at)) - .3 - light.exposure, up = (UP[at] || 0) * ({ dusk: .4, night: 1 }[time] || (at === 'west' ? 1.6 : 1))          // 傍晚太阳照得进屋，本来就亮
  if (at === 'inner' && glow.lamp) return time === 'night' ? Math.max(-4, e * .8) : Math.max(-1, e)
  if (time === 'night') return Math.max(-4, Math.min(1, e * .8)) + up * .7 + ({ inner: 1.6 }[at] || 0)          // 夜里屋里点着灯，反倒比院子亮
  return Math.max(0, Math.min({ dusk: 7, dawn: 8, noon: 8.6 }[time], e)) + up + ({ inner: .6, kitchen: 1.1 }[at] || 0)
}
const UP = { west: +(q.get('up') ?? .8), inner: +(q.get('up') ?? .8) }                                        // 西北屋摆的东西颜色深，再睁大一点才看得清
function frame() {
  const t = performance.now(), dt = Math.min((t - last) / 1000, .1)
  last = t
  tick(dt, t)
  if (dt > 0) ema = ema ? ema * .95 + dt * .05 : dt
  app.fps = 1 / ema
  if (auto && !fixed && n > 90 && !document.hidden) {             // 连着两秒低于 28 帧就降一级
    slow = app.fps < 28 ? slow + dt : 0
    if (slow > 2) {
      slow = 0
      if (soft && !told) { told = true; say('浏览器没用上显卡，所以卡：到浏览器设置里打开「硬件加速」（图形加速），再重开浏览器') }
      if (level < levels().length - 1) { level++; ema = 1 / 40; resize() }
      else if (!low && picked) { if (!hinted && !soft) say('觉得卡，就点一下「流畅」'); hinted = true }
      else if (!low) {
        setQuality('low')
        if (!soft) say('这台机器跑高清有点吃力，先换成了「流畅」；想看高清，点一下「高清」就换回来')
      }
    }
  }
}

// 加载完了：先试着放音乐；浏览器不让自己出声，就等人点一下“进入院子”
async function enter() {
  const go = () => load.classList.add('off'), b = $('#enter'), M = sound.music
  if (!M.on) return go()
  M.started = true
  const p = M.play().then(() => 'ok', () => 'no'), r = await Promise.race([p, new Promise(y => setTimeout(y, 1500, 'slow'))])          // slow：音乐还没下完，人先进来
  if (r !== 'no') {
    go()
    if (r === 'slow' && await p === 'no') addEventListener('pointerup', () => { if (M.on) M.play().catch(() => {}) }, { once: true })
    return
  }
  $('#bar').style.display = 'none'
  b.hidden = false
  b.focus()
  b.addEventListener('click', () => { M.play().catch(() => {}); go(); b.blur() }, { once: true })
}

// 点一下画面（没拖动）：点中跟前的东西就动手
cv.addEventListener('pointerdown', e => { TAP.n++; Object.assign(TAP, { x: e.clientX, y: e.clientY, t: performance.now() }) })
addEventListener('pointerup', e => {
  TAP.n = Math.max(0, TAP.n - 1)
  if (e.target === cv && Math.hypot(e.clientX - TAP.x, e.clientY - TAP.y) < 12 && performance.now() - TAP.t < 450) play?.tap(e.clientX, e.clientY)
})

const face = new THREE.Vector3()
function tick(dt, t) {
  if (!fixed) view === 'walk' ? stroll(dt) : orbit.update()
  swing(dt)
  expose(dt)
  acts.update(dt, t / 1000, view === 'walk' && !fixed ? walk.pos : null)
  play.update(dt, t / 1000)
  if (blink) expose(0)                                           // 灯是这一步才拉亮的，眼睛当场跟上，不然有一帧全白
  draw(t / 1000)
  if (++n === 2) { app.ready = true; enter() }
  if (tip && t > tip) { tip = 0; $('#help').classList.remove('on') }
  camera.getWorldDirection(face)
  $('#compass i').style.transform = `rotate(${view === 'top' ? 0 : -Math.atan2(face.x, -face.z)}rad)`
}
app.tick = tick

// 从院子进屋，眼睛慢慢适应：屋里暗，自动亮上去
let blink = false                                                // 刚拉灯、开电视：只晃一下眼，别白成一片
function expose(dt) {
  const c = camera.position, at = whereAt(c.x, c.y, c.z)
  app.at = at
  let e = EV(at)
  if (at === 'yard' && view === 'walk') {                        // 走到门口往里看，眼睛先适应一半，不会一脚迈进黑屋子
    camera.getWorldDirection(face)
    for (const [r, x, z, dx, dz] of [['west', -3.75, -4.1, 0, -1], ['east', 3.75, -4.1, 0, -1], ['kitchen', -4.6, -.75, -1, 0]]) {
      const near = 1 - Math.min(1, Math.max(0, Math.hypot(c.x - x, c.z - z) - .4) / 1.5), at = Math.max(0, (face.x * dx + face.z * dz - .3) / .7)
      e = Math.max(e, Math.min(EV(r), 1.2) * near * at)
    }
  }
  let want = light.exposure + (q.get('ev') ? +q.get('ev') : e)
  if (q.get('ev') && at === 'yard') want = light.exposure + +q.get('ev')
  ev = ev === null || fixed ? want : ev + (want - ev) * (1 - Math.exp(-dt * 3))
  if (blink) { ev = Math.min(ev, want + 1.1); blink = false }
  out.uniforms.exposure.value = 2 ** ev
  const now = ev - light.exposure
  app.ev = now
  if (R.west) { const u = R.west.lights.u.evenAt, to = usual(at === 'inner' ? 'inner' : 'west'); u.value = fixed || !u.value ? to : u.value + (to - u.value) * (1 - Math.exp(-dt * 3)) }
  for (const r in R) {                                           // 别的屋子各按各的亮度，往现在的亮度上靠一半
    const own = r === (at === 'inner' ? 'west' : at) ? now : EV(r === 'far' ? 'yard' : r)
    R[r].gain.value = view === 'walk' && !fixed ? 2 ** ((own - now) * (r === 'yard' || r === 'far' ? .45 : .5)) : 1
  }
  if (R.yard) doorGain.value = at === 'kitchen' ? 2 ** ((time === 'dawn' ? -.2 : -.08) * Math.max(0, now)) : R.yard.gain.value
  dazzle()
}
// 屋里眼睛睁得大，照进来的那块太阳不能白成一片；炭火跟着曝光走
function dazzle() {
  const c = camera.position
  mist.near.value = whereAt(c.x, c.y, c.z) === 'yard' ? 0 : 3.5
  const x = out.uniforms.exposure.value
  fire.value = 2.2 / x
  beamIn.value = Math.min(1, 4 / (x * sun.intensity * .1))
}

function draw(s) {
  wind.value = mist.time.value = sky.material.uniforms.t.value = smoke.material.uniforms.t.value = s
  for (const b of lamps.children) b.material.uniforms.k.value = fire.value
  const k = melt ? 1 - (s - melt) / 1.2 : 0
  out.uniforms.fade.value = k > 0 ? k * k * (3 - 2 * k) : 0
  if (k <= 0) melt = 0
  if (dirty > 0 || n % (low ? 6 : 2) === 0 || shade.every) { shade.full = true; dirty-- }
  renderer.setRenderTarget(rt)
  if (front.children.length && front.visible) {
    scene.updateMatrixWorld()
    for (const m of front.children) m.visible = m.userData.of.visible
    renderer.render(front, camera)
    renderer.autoClear = false
  }
  renderer.render(scene, camera)
  renderer.autoClear = true
  renderer.setRenderTarget(null)
  out.uniforms.tScene.value = rt.texture
  renderer.render(quad, quadCam)
}
app.draw = draw
const fail = e => { console.error(e); $('#err').textContent = '没加载出来：' + e.message }
start().catch(fail)
