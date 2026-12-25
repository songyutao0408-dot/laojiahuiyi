import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
import { loadLook, makeOutput } from './look.js'
import { softShadows } from './shadow.js'
import { glass, lit, leaf, wind } from './materials.js'

const q = new URLSearchParams(location.search)
const base = import.meta.env.BASE_URL + 'models/'
const bar = document.querySelector('#bar i'), load = document.querySelector('#load')
window.addEventListener('error', e => { document.querySelector('#err').textContent = '出错了：' + e.message })

const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' })
renderer.setPixelRatio(Math.min(devicePixelRatio, q.get('quality') === 'low' ? 1 : 2))
renderer.shadowMap.enabled = true
renderer.shadowMap.type = THREE.BasicShadowMap
renderer.toneMapping = THREE.NoToneMapping
renderer.outputColorSpace = THREE.LinearSRGBColorSpace
document.body.appendChild(renderer.domElement)

const scene = new THREE.Scene()
const camera = new THREE.PerspectiveCamera(45, 1, .05, 400)
const controls = new OrbitControls(camera, renderer.domElement)
controls.enableDamping = true
controls.maxPolarAngle = Math.PI * .53

const cam = (q.get('cam') || '-.9,1.2,.9,-2.77,1.12,-4').split(',').map(Number)
camera.position.set(...cam.slice(0, 3))
controls.target.set(...cam.slice(3))
if (q.get('fov')) camera.fov = +q.get('fov')

const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4, colorSpace: THREE.NoColorSpace })
const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)
const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2))
quad.frustumCulled = false

function resize() {
  const w = innerWidth, h = innerHeight
  renderer.setSize(w, h)
  const s = renderer.getDrawingBufferSize(new THREE.Vector2())
  rt.setSize(s.x, s.y)
  camera.aspect = w / h
  camera.updateProjectionMatrix()
}
addEventListener('resize', resize)

const app = window.__app = { THREE, scene, camera, controls, renderer, ready: false }

async function start() {
  const man = new THREE.LoadingManager()
  man.onProgress = (_, a, b) => { bar.style.width = (100 * a / b) + '%' }
  const get = u => fetch(base + u).then(r => r.json())
  const tex = new THREE.TextureLoader(man)
  const name = q.get('set') || 'door'
  const [look, light, info, lmap, gltf, bin, env, sky] = await Promise.all([
    loadLook(base + 'look.bin'), get(name + '_dusk.json'), get(name + '.json'), tex.loadAsync(base + name + '_dusk.webp'),
    new GLTFLoader(man).setMeshoptDecoder(MeshoptDecoder).loadAsync(base + name + '.glb'), fetch(base + name + '.bin').then(r => r.arrayBuffer()),
    fetch(base + name + '_dusk_env.bin').then(r => r.arrayBuffer()),
    fetch(base + name + '_dusk_sky.bin').then(r => r.arrayBuffer()),
  ])
  lmap.colorSpace = THREE.NoColorSpace
  lmap.flipY = false
  lmap.channel = 1
  lmap.generateMipmaps = false
  lmap.minFilter = THREE.LinearFilter
  const out = quad.material = makeOutput(look)
  out.uniforms.exposure.value = 2 ** light.exposure

  // 四周：半精度的全景图，亮度和 Blender 一样
  const pano = (buf, [w, h]) => {
    const e = new THREE.DataTexture(new Uint16Array(buf), w, h, THREE.RGBAFormat, THREE.HalfFloatType)
    e.mapping = THREE.EquirectangularReflectionMapping
    e.minFilter = e.magFilter = THREE.LinearFilter
    e.wrapS = THREE.RepeatWrapping
    e.needsUpdate = true
    return e
  }
  scene.background = pano(sky, light.sky)
  scene.environment = new THREE.PMREMGenerator(renderer).fromEquirectangular(pano(env, light.env)).texture

  const sun = new THREE.DirectionalLight(new THREE.Color(...light.sun.color), light.sun.energy)
  const d = new THREE.Vector3(...light.sun.dir)
  const c = new THREE.Vector3(...light.sun.center)
  sun.position.copy(c).addScaledVector(d, -30)
  sun.target.position.copy(c)
  sun.castShadow = true
  const R = light.sun.radius
  softShadows(q.get('quality'), 69 * Math.tan((light.sun.angle || .5) * Math.PI / 360) / (2 * R))
  Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: 1, far: 70 })
  sun.shadow.mapSize.setScalar(q.get('quality') === 'low' ? 2048 : 4096)
  sun.shadow.bias = -.0001
  sun.shadow.normalBias = .008
  scene.add(sun, sun.target)

  // 大图：每页 颜色、法线、（遮挡·粗糙·金属）三张
  const ktx = new KTX2Loader(man).setTranscoderPath(import.meta.env.BASE_URL + 'basis/').detectSupport(renderer)
  const max = Math.min(8, renderer.capabilities.getMaxAnisotropy()), mats = {}
  await Promise.all(info.pages.flatMap(p => ['color', 'normal', 'orm'].map(async k => {
    const x = await ktx.loadAsync(base + p + '_' + k + '.ktx2')
    x.colorSpace = k === 'color' ? THREE.SRGBColorSpace : THREE.NoColorSpace
    x.anisotropy = max
    ;(mats[p] ||= {})[k] = x
  })))
  const material = page => {
    const cut = page.endsWith('_镂空'), m = mats[page.replace('_镂空', '')]
    const s = new THREE.MeshStandardMaterial({ map: m.color, normalMap: m.normal, roughnessMap: m.orm, metalnessMap: m.orm, roughness: 1, metalness: 1, name: page, normalScale: new THREE.Vector2(1, -1) })
    if (cut) { s.alphaTest = .5; s.side = THREE.DoubleSide }
    return s
  }
  const range = { value: light.range }
  const parts = {}
  gltf.scene.traverse(o => { if (o.isMesh) parts[o.name] = o })
  for (const o of Object.values(parts)) {
    if (o.name.startsWith('叶_')) continue
    o.material = material(o.material.name)
    lit(o.material, lmap, range)
    o.material.shadowSide = THREE.DoubleSide
    o.castShadow = o.receiveShadow = true
    o.matrixAutoUpdate = false
    scene.add(o)
  }
  for (const i of info.instances) {
    const src = parts[i.mesh]
    const m = leaf(material(src.material.name), i.through, i.sway, i.kind === '落叶', i.tint)
    m.envMapIntensity = light.leaf
    const geo = src.geometry.clone()
    geo.setAttribute('sky', new THREE.InstancedBufferAttribute(new Float32Array(bin, i.offset + i.count * 64, i.count), 1))
    const g = new THREE.InstancedMesh(geo, m, i.count)
    g.instanceMatrix.array.set(new Float32Array(bin, i.offset, i.count * 16))
    g.castShadow = i.kind !== '土粒'
    g.receiveShadow = true
    g.frustumCulled = false
    scene.add(g)
  }
  // 玻璃
  const gb = await fetch(base + name + '_dusk_glass.bin').then(r => r.arrayBuffer()), one = 512 * 256 * 8, views = []
  const dust = new THREE.Color(.43, .35, .23).multiplyScalar(light.range * .5)
  for (const [i, w] of (info.glass || []).entries()) {
    const k = light.glass[i]
    views[k] ||= pano(gb.slice(k * one, (k + 1) * one), [512, 256])
    const g = new THREE.Mesh(new THREE.PlaneGeometry(w.w, w.h), glass(views[k], dust))
    g.position.set(...w.at)
    g.rotation.y = w.rot || 0
    g.renderOrder = 5
    scene.add(g)
  }
  resize()
  controls.update()
  Object.assign(app, { sun, out, light, parts })
  renderer.setAnimationLoop(frame)
}

let last = performance.now(), n = 0
function frame() {
  const t = performance.now()
  if (!q.get('cam')) controls.update()
  draw(t / 1000)
  if (++n === 2) { load.classList.add('off'); app.ready = true }
  app.fps = 1000 / (t - last)
  last = t
}

function draw(time) {
  wind.value = time
  renderer.setRenderTarget(rt)
  renderer.render(scene, camera)
  renderer.setRenderTarget(null)
  quad.material.uniforms.tScene.value = rt.texture
  renderer.render(quad, quadCam)
}
app.draw = draw

start().catch(e => { console.error(e); document.querySelector('#err').textContent = '没加载出来：' + e.message })
