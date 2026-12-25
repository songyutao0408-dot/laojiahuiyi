// 影子：离挡光的东西越远越虚（太阳不是一个点），贴着墙根的地方是实的
import * as THREE from 'three'

export function softShadows(quality, spread) {
  // spread：影子图上，每单位深度差对应的虚边半径（0..1 的图坐标）
  const C = THREE.ShaderChunk
  const a = C.shadowmap_pars_fragment
  const mark = 'float getShadow( sampler2D shadowMap'
  const i = a.lastIndexOf(mark)                                  // 最后一个就是 Basic 那种
  const j = a.indexOf('return mix( 1.0, shadow, shadowIntensity );', i)
  const k = a.indexOf('}', j) + 1
  const [nb, nf] = quality === 'low' ? [6, 8] : [14, 26]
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
      float reach = ${(spread * .35).toFixed(6)};
      for (int i = 0; i < ${nb}; i++) {
        float d = textureLod(shadowMap, uv + disk(i, ${nb}., phi) * reach, 0.).r;
        if (d < z - .00005) { sum += d; n += 1.; }
      }
      if (n < .5) return 1.;
      float r = clamp((z - sum / n) * ${spread.toFixed(6)}, .9 / shadowMapSize.x, reach);
      float s = 0.;
      for (int i = 0; i < ${nf}; i++) s += lit1(shadowMap, uv + disk(i, ${nf}., phi) * r, shadowMapSize, z);
      return mix(1., s / ${nf}., shadowIntensity);
    }` + a.slice(k)
}
