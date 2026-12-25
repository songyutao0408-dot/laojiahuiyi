import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
import { loadLook, makeOutput } from './look.js'
import { softShadows } from './shadow.js'
import { card, fire, glass, leaf, lit, wind } from './materials.js'
import { EYE, makeWalk, whereAt } from './walk.js'
import { makeInput } from './input.js'

const q = new URLSearchParams(location.search)
const base = import.meta.env.BASE_URL + 'models/'
const $ = s => document.querySelector(s)
const bar = $('#bar i'), load = $('#load')
const touch = matchMedia('(pointer: coarse)').matches
if (touch) document.body.classList.add('touch')
window.addEventListener('error', e => { $('#err').textContent = '出错了：' + e.message })

// ------------------------------------------------------------ 画质：高、低两档，跑不动再逐级往下降
const weak = touch || (navigator.deviceMemory || 8) < 6 || (navigator.hardwareConcurrency || 8) < 4
const low = q.get('quality') ? q.get('quality') === 'low' : weak
const auto = q.get('autoperf') !== 'off'
const LEVEL = low ? [1.5, 1.25, 1, .8, .65] : [2, 1.5, 1.2, 1, .8, .65]
let level = 0

const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', stencil: false, preserveDrawingBuffer: q.has('hold') })
renderer.setPixelRatio(Math.min(devicePixelRatio, LEVEL[0]))
renderer.shadowMap.enabled = true
renderer.shadowMap.type = THREE.BasicShadowMap
renderer.shadowMap.autoUpdate = false
renderer.toneMapping = THREE.NoToneMapping
renderer.outputColorSpace = THREE.LinearSRGBColorSpace
document.body.prepend(renderer.domElement)
const cv = renderer.domElement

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
  renderer.setPixelRatio(Math.min(devicePixelRatio, LEVEL[level]))
  renderer.setSize(w, h)
  const s = renderer.getDrawingBufferSize(new THREE.Vector2())
  rt.setSize(s.x, s.y)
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

const app = window.__app = { THREE, scene, camera, controls: orbit, renderer, input, setView, ready: false, low }

// ------------------------------------------------------------ 加载
const man = new THREE.LoadingManager()
const get = u => fetch(base + u).then(r => { if (!r.ok) throw new Error('少了文件 ' + u); return r.json() })
const raw = u => fetch(base + u).then(r => { if (!r.ok) throw new Error('少了文件 ' + u); return r.arrayBuffer() })
const time = q.get('time') || 'dusk'
const R = {}                                                      // 每个区域：范围、环境反光、曝光
let info, light, look, ktx, sun, out, pmrem
const names = { yard: '院子', far: '院外', west: '西北屋', east: '东北屋', kitchen: '厨房' }

const pano = (buf, [w, h]) => {
  const e = new THREE.DataTexture(new Uint16Array(buf), w, h, THREE.RGBAFormat, THREE.HalfFloatType)
  e.mapping = THREE.EquirectangularReflectionMapping
  e.minFilter = e.magFilter = THREE.LinearFilter
  e.wrapS = THREE.RepeatWrapping
  e.needsUpdate = true
  return e
}

async function region(r, say = () => {}) {
  const I = info.regions[r]
  if (!I) return
  const jobs = I.pages.length * 3 + 3
  let n = 0
  const tick = x => { say(++n / jobs); return x }
  const inside = r !== 'yard' && r !== 'far'
  const [lmap, gltf, bin, env] = await Promise.all([
    new THREE.TextureLoader(man).loadAsync(`${base}${time}_${r}.webp`).then(tick),
    new GLTFLoader(man).setMeshoptDecoder(MeshoptDecoder).loadAsync(`${base}${r}.glb`).then(tick),
    raw(r + '.bin').then(tick),
    r === 'far' ? null : raw(`${time}_env_${r}.bin`),
  ])
  Object.assign(lmap, { colorSpace: THREE.NoColorSpace, flipY: false, channel: 1, generateMipmaps: false, minFilter: THREE.LinearFilter })
  const envMap = env ? pmrem.fromEquirectangular(pano(env, light.env)).texture : R.yard.env
  const max = Math.min(low ? 4 : 8, renderer.capabilities.getMaxAnisotropy()), maps = {}
  await Promise.all(I.pages.flatMap(p => ['color', 'normal', 'orm'].map(async k => {
    const x = tick(await ktx.loadAsync(`${base}${p}_${k}${low ? '_s' : ''}.ktx2`))
    x.colorSpace = k === 'color' ? THREE.SRGBColorSpace : THREE.NoColorSpace
    x.anisotropy = max
    ;(maps[p] ||= {})[k] = x
  })))
  const L = light.regions[r], range = { value: L.range }, gain = { value: 1 }
  R[r] = { gain, env: envMap, range: L.range, mean: L.mean, group: new THREE.Group() }
  const kind = n => { const i = n.lastIndexOf('_'); return i < 0 ? [n, ''] : [n.slice(0, i), n.slice(i + 1)] }
  const material = name => {
    const [page, cut] = kind(name), m = maps[page]
    const s = new THREE.MeshStandardMaterial({ map: m.color, normalMap: m.normal, roughnessMap: m.orm, metalnessMap: m.orm, roughness: 1, metalness: 1, name, normalScale: new THREE.Vector2(1, -1), envMap })
    if (cut === '镂空') { s.alphaTest = .5; s.side = THREE.DoubleSide }
    if (cut === '纱') { s.transparent = true; s.depthWrite = false; s.side = THREE.DoubleSide }
    return s
  }
  const parts = {}
  gltf.scene.traverse(o => { if (o.isMesh) parts[o.name] = o })
  for (const o of Object.values(parts)) {
    if (o.name.startsWith('叶_')) continue
    const cut = kind(o.material.name)[1]
    o.material = material(o.material.name)
    lit(o.material, lmap, range, r === 'far' ? 'far' : cut === '亮' ? 'glow' : cut === '镂空' ? 'cut' : '', L.pow || 2, gain, r === 'kitchen' ? L.mean : 0)
    o.material.shadowSide = THREE.DoubleSide
    o.castShadow = cut !== '纱' && r !== 'far' || o.name.startsWith('far')
    o.receiveShadow = true
    o.updateMatrix()
    o.matrixAutoUpdate = false
    if (cut === '纱') o.renderOrder = 6
    R[r].group.add(o)
  }
  for (const i of I.instances) {
    const src = parts[i.mesh]
    if (!src) continue
    const cards = i.cut === '镂空', m = (cards ? card : leaf)(material(src.material.name), i.through, i.sway, i.kind === '落叶', i.tint, i.kind === '毛', r === 'far', gain)
    m.envMapIntensity = light.leaf
    if (/(发|刘海|睫毛)$/.test(i.mesh)) {                             // 细头发丝：半透明叠上去，不然是断断续续的黑线
      Object.assign(m, { transparent: true, alphaToCoverage: false, depthWrite: false, defines: { ...m.defines, FINE: '' } })
    }
    const count = low && i.count > 400 ? Math.ceil(i.count * .6) : i.count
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
    R[r].group.add(g)
  }
  scene.add(R[r].group)
  if (inside || r === 'yard') await panes(r)
  dirty = 3
}

// 窗玻璃：各映各跟前的景
let gb
async function panes(r) {
  gb ||= await raw(time + '_glass.bin')
  const one = 512 * 256 * 8, views = panes.views ||= []
  const dust = new THREE.Color(.43, .35, .23).multiplyScalar(R.yard.range * .5)
  for (const [i, w] of info.glass.entries()) {
    if (w.region !== r) continue
    const k = light.glass[i]
    views[k] ||= pano(gb.slice(k * one, (k + 1) * one), [512, 256])
    const g = new THREE.Mesh(new THREE.PlaneGeometry(w.w, w.h), glass(views[k], r === 'yard' ? dust : new THREE.Color(0, 0, 0)))
    g.position.set(...w.at)
    g.rotation.y = w.rot || 0
    g.renderOrder = 5
    R[r].group.add(g)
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
async function start() {
  resize()
  ;[look, light, info] = await Promise.all([loadLook(base + 'look.bin'), get(time + '.json'), get('yard.json')])
  out = quad.material = makeOutput(look)
  pmrem = new THREE.PMREMGenerator(renderer)
  ktx = new KTX2Loader(man).setTranscoderPath(import.meta.env.BASE_URL + 'basis/').detectSupport(renderer)
  scene.background = pano(await raw(time + '_sky.bin'), light.sky)

  sun = new THREE.DirectionalLight(new THREE.Color(...light.sun.color), light.sun.energy)
  sun.castShadow = true
  const rad = 14.5
  softShadows(low ? 'low' : 'high', 69 * Math.tan((light.sun.angle || .5) * Math.PI / 360) / (2 * rad))
  Object.assign(sun.shadow.camera, { left: -rad, right: rad, top: rad, bottom: -rad, near: 1, far: 70 })
  sun.shadow.mapSize.setScalar(low ? 2048 : 4096)
  sun.shadow.bias = -.00012
  sun.shadow.normalBias = .012
  aim(0, 0)
  scene.add(sun, sun.target)

  walk = makeWalk(info.walk, { house: [-7.5, 7.5, -9, -4], kitchen: [-7.5, -4.5, -2, 3] })
  const share = { yard: 0, far: 0 }
  const say = () => { bar.style.width = (100 * (share.yard * .92 + share.far * .08)) + '%' }
  await region('yard', x => { share.yard = x; say() })
  await region('far', x => { share.far = x; say() })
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
  Object.assign(app, { sun, out, rt, light, info, walk, regions: R, whereAt, look: (a, b) => { yaw = a; pitch = b } })
  Object.defineProperties(app, { yaw: { get: () => yaw }, pitch: { get: () => pitch }, view: { get: () => view } })
  const rest = (async () => { for (const r of ['kitchen', 'west', 'east']) await region(r); $('#more').classList.remove('on'); app.all = true })()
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
    out.uniforms.exposure.value = 2 ** (light.exposure + (at === 'yard' ? e : EV(at)))            // 屋里按人眼适应后的亮度
    fire.value = 2.2 / out.uniforms.exposure.value
    dirty = 1
    draw(8)
    renderer.getContext().finish()
    return JSON.stringify(renderer.info.render)
  }
  if (!q.get('hold')) renderer.setAnimationLoop(frame)
}

// 影子图跟着人走：院子整个罩得住，走出大门才挪
function aim(x, z) {
  const d = new THREE.Vector3(...light.sun.dir), c = new THREE.Vector3(x, 0, z)
  sun.position.copy(c).addScaledVector(d, -34)
  sun.target.position.copy(c)
  sun.target.updateMatrixWorld()
}

// ------------------------------------------------------------ 每一帧
let last = performance.now(), n = 0, slow = 0, ema = 0, ev = null
const EV = at => {                                               // 屋里亮多少：按烘出来的光自己算，太黑的（傍晚的厨房）也不硬提到发灰
  if (at === 'yard') return 0
  const L = light.regions[at === 'inner' ? 'west' : at]
  return Math.max(0, Math.min(7, Math.log2(.2 / L.mean) - .5)) + ({ inner: .6, kitchen: 1.1 }[at] || 0)
}
function frame() {
  const t = performance.now(), dt = Math.min((t - last) / 1000, .1)
  last = t
  tick(dt, t)
  if (dt > 0) ema = ema ? ema * .95 + dt * .05 : dt
  app.fps = 1 / ema
  if (auto && !fixed && n > 90 && !document.hidden) {             // 连着两秒低于 28 帧就降一级
    slow = app.fps < 28 ? slow + dt : 0
    if (slow > 2 && level < LEVEL.length - 1) { level++; slow = 0; ema = 1 / 40; resize() }
  }
}

const face = new THREE.Vector3()
function tick(dt, t) {
  if (!fixed) view === 'walk' ? stroll(dt) : orbit.update()
  swing(dt)
  expose(dt)
  draw(t / 1000)
  if (++n === 2) { load.classList.add('off'); app.ready = true }
  if (tip && t > tip) { tip = 0; $('#help').classList.remove('on') }
  camera.getWorldDirection(face)
  $('#compass i').style.transform = `rotate(${view === 'top' ? 0 : -Math.atan2(face.x, -face.z)}rad)`
}
app.tick = tick

// 从院子进屋，眼睛慢慢适应：屋里暗，自动亮上去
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
  if (time === 'night') want = light.exposure
  ev = ev === null || fixed ? want : ev + (want - ev) * (1 - Math.exp(-dt * 3))
  out.uniforms.exposure.value = 2 ** ev
  const now = ev - light.exposure
  for (const r in R) {                                           // 别的屋子各按各的亮度，往现在的亮度上靠一半
    const own = r === (at === 'inner' ? 'west' : at) ? now : EV(r === 'far' ? 'yard' : r)
    R[r].gain.value = view === 'walk' && !fixed ? 2 ** ((own - now) * (r === 'yard' || r === 'far' ? .35 : .5)) : 1
  }
  fire.value = 2.2 / out.uniforms.exposure.value
}

function draw(time) {
  wind.value = time
  if (dirty > 0 || n % (low ? 3 : 2) === 0) { renderer.shadowMap.needsUpdate = true; dirty-- }
  renderer.setRenderTarget(rt)
  renderer.render(scene, camera)
  renderer.setRenderTarget(null)
  out.uniforms.tScene.value = rt.texture
  renderer.render(quad, quadCam)
}
app.draw = draw
const fail = e => { console.error(e); $('#err').textContent = '没加载出来：' + e.message }
start().catch(fail)
