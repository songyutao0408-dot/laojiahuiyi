// 影子：离挡光的东西越远越虚（太阳不是一个点），贴着墙根的地方是实的
import * as THREE from 'three'

export function softShadows() {
  // shadowRadius 借来放：影子图上，每单位深度差对应的虚边半径（0..1 的图坐标），太阳月亮大小不一样
  const C = THREE.ShaderChunk
  const a = C.shadowmap_pars_fragment
  const mark = 'float getShadow( sampler2D shadowMap'
  const i = a.lastIndexOf(mark)                                  // 最后一个就是 Basic 那种
  const j = a.indexOf('return mix( 1.0, shadow, shadowIntensity );', i)
  const k = a.indexOf('}', j) + 1
  // 取多少个点看影子图多大：4096 是高清，2048 是流畅。这样换画质不用重编材质
  C.shadowmap_pars_fragment = a.slice(0, i) + `
    float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
    vec2 disk(int i, float n, float phi){ float r = sqrt((float(i) + .5) / n), t = float(i) * 2.39996323 + phi; return vec2(cos(t), sin(t)) * r; }
    float lit1(sampler2D m, vec2 uv, vec2 size, float z){          // 四个点之间过渡，边不发锯齿
      vec2 p = uv * size - .5, f = fract(p); vec2 b = (floor(p) + .5) / size, e = 1. / size;
      vec4 d = vec4(textureLod(m, b, 0.).r, textureLod(m, b + vec2(e.x, 0.), 0.).r, textureLod(m, b + vec2(0., e.y), 0.).r, textureLod(m, b + e, 0.).r);
      vec4 s = step(vec4(z), d);
      return mix(mix(s.x, s.y, f.x), mix(s.z, s.w, f.x), f.y);
    }
    float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
      shadowCoord.xyz /= shadowCoord.w;
      shadowCoord.z += shadowBias;
      vec2 uv = shadowCoord.xy;
      if (uv.x < 0. || uv.x > 1. || uv.y < 0. || uv.y > 1. || shadowCoord.z > 1.) return 1.;
      float phi = ign(gl_FragCoord.xy) * 6.2831853, z = shadowCoord.z, sum = 0., n = 0.;
      float reach = shadowRadius * .35;
      bool hi = shadowMapSize.x > 3000.; int nb = hi ? 14 : 6, nf = hi ? 26 : 8;
      for (int i = 0; i < 14; i++) {
        if (i >= nb) break;
        float d = textureLod(shadowMap, uv + disk(i, float(nb), phi) * reach, 0.).r;
        if (d < z - .00005) { sum += d; n += 1.; }
      }
      if (n < .5) return 1.;
      float r = clamp((z - sum / n) * shadowRadius, .9 / shadowMapSize.x, reach);
      float s = 0.;
      for (int i = 0; i < 26; i++) { if (i >= nf) break; s += lit1(shadowMap, uv + disk(i, float(nf), phi) * r, shadowMapSize, z); }
      return mix(1., s / float(nf), shadowIntensity);
    }` + a.slice(k)
}

// 影子图分两层：房子、树这些隔几帧画一次，存一份底；人和动物每帧都在动，每帧拿底子补上他们再用。
// 不这样的话，影子比人慢一两帧，荡秋千的时候自己的影子落在自己身上，衣服一下黑一下亮
export function layered(renderer, sun, scene) {
  const map = renderer.shadowMap, draw = map.render, gl = renderer.getContext(), still = 1, moving = 2
  const me = { full: true, split: true }
  let base = null, checked = false
  const pass = (layer, args, keep) => {
    const clear = renderer.clear
    if (keep) renderer.clear = () => {}                              // 底子已经在图上了，别擦
    sun.shadow.camera.layers.set(layer)
    map.needsUpdate = true
    try { draw.apply(map, args) } finally { renderer.clear = clear }
  }
  map.render = (...args) => {
    if (!args[0].length) return
    if (!me.split) { if (me.full) { sun.shadow.camera.layers.set(0); map.needsUpdate = true; draw.apply(map, args); me.full = false } return }
    if (me.full || !base) {
      scene.traverse(o => { if (o.isMesh) o.layers.enable(o.isSkinnedMesh ? moving : still) })
      pass(still, args)
      const d = sun.shadow.map.depthTexture
      if (!base || base.width !== d.image.width) {
        base?.depthTexture.dispose(); base?.dispose()
        base = new THREE.WebGLRenderTarget(d.image.width, d.image.height, { depthTexture: new THREE.DepthTexture(d.image.width, d.image.height, d.type) })
        base.depthTexture.minFilter = base.depthTexture.magFilter = THREE.NearestFilter
        renderer.initRenderTarget(base)
      }
      if (!checked) while (gl.getError()) ;
      renderer.copyTextureToTexture(d, base.depthTexture)
      if (!checked) { checked = true; if (gl.getError()) { me.split = false; me.every = true; me.full = true; return map.render(...args) } }          // 有的显卡抄不了，就老老实实每帧全画
      me.full = false
    } else renderer.copyTextureToTexture(base.depthTexture, sun.shadow.map.depthTexture)
    pass(moving, args, true)
  }
  return me
}
