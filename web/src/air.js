// 天、星星、月亮、薄雾、炊烟、亮着的灯泡
import * as THREE from 'three'

// 清晨贴着地的薄雾：越高越稀（和 Blender 里一个式子），顺着视线把一路上的雾加起来
export const mist = { density: { value: 0 }, glow: { value: new THREE.Color() }, sun: { value: new THREE.Color() }, dir: { value: new THREE.Vector3(0, 1, 0) }, time: { value: 0 }, near: { value: 0 } }
export const MIST = `
uniform float mistD, mistT, mistNear; uniform vec3 mistGlow, mistSun, mistDir;
float mistN(vec2 q) { vec2 i = floor(q), f = fract(q); f = f * f * (3. - 2. * f);
  #define MH(o) fract(sin(dot(i + o, vec2(127.1, 311.7))) * 43758.5453)
  return mix(mix(MH(vec2(0., 0.)), MH(vec2(1., 0.)), f.x), mix(MH(vec2(0., 1.)), MH(vec2(1., 1.)), f.x), f.y); }
vec3 misted(vec3 c, vec3 eye, vec3 at) {
  if (mistD <= 0.) return c;
  vec3 v = at - eye; float len = length(v); vec3 d = v / len;
  len = clamp(len - mistNear, 0., 60.); eye += d * mistNear;                      // 人在屋里：雾在门外头
  float up = d.y * .42, s = abs(up) < 1e-3 ? len : (1. - exp(-up * len)) / up;
  vec3 m = eye + d * min(len, 14.);
  float tau = mistD * exp(-.42 * max(eye.y, 0.)) * s * (.6 + .8 * mistN(m.xz * .22 + mistT * vec2(.03, .012)));
  float g = .55, k = dot(d, mistDir), hg = (1. - g * g) / (12.566 * pow(1. + g * g - 2. * g * k, 1.5));
  return mix(mistGlow + mistSun * hg, c, exp(-tau));
}`
export function addMist(u) {
  Object.assign(u, { mistD: mist.density, mistT: mist.time, mistNear: mist.near, mistGlow: mist.glow, mistSun: mist.sun, mistDir: mist.dir })
}

// 天空：全景图；夜里加星星和月亮
export function makeSky(pano) {
  const m = new THREE.ShaderMaterial({
    uniforms: { pano: { value: pano }, night: { value: 0 }, moon: { value: new THREE.Vector3(0, 1, 0) }, t: { value: 0 } },
    vertexShader: 'varying vec3 d; void main(){ d = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.); gl_Position = p.xyww; }',
    fragmentShader: `
      uniform sampler2D pano; uniform float night, t; uniform vec3 moon; varying vec3 d;
      ${MIST}
      vec3 h3(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }
      vec3 stars(vec3 v, float s, float r, float e, float px) {                // 每格一颗，大小、颜色、明暗各不相同；比像素还小就摊开、减淡，不闪
        vec3 c = floor(v * s), h = h3(c), q = c + .25 + .5 * h3(c + 17.);
        float w = max(r, px * s * .75), a = smoothstep(w, w * .3, length(v * s - q)) * min(1., r * r / (w * w) * 1.6);
        float tw = .82 + .18 * sin(t * (1.5 + 3. * h.x) + h.y * 40.);
        return mix(vec3(1., .84, .68), vec3(.72, .84, 1.), h.y) * a * h.x * h.x * h.x * e * tw;
      }
      void main() {
        vec3 v = normalize(d);
        vec3 c = textureLod(pano, vec2(atan(v.z, v.x) / 6.2831853 + .5, asin(clamp(v.y, -1., 1.)) / 3.14159265 + .5), 0.).rgb;
        if (night > 0.) {
          float px = length(fwidth(v)), up = smoothstep(.02, .3, v.y);
          vec3 s = stars(v, 95., .11, .20, px) + stars(v, 210., .16, .07, px) + stars(v, 38., .055, .6, px);
          float a = acos(clamp(dot(v, moon), -1., 1.));
          vec3 x = normalize(cross(moon, vec3(0., 1., 0.))), y = cross(x, moon);
          vec2 q = vec2(dot(v, x), dot(v, y)) / .0085;                            // 月面：深浅几块
          float sea = mistN(q * 1.6 + 5.) * .6 + mistN(q * 3.7 + 9.) * .4;
          float disc = smoothstep(.0085 + px * .7, .0085 - px * .7, a);
          c += s * up * (1. - disc) * smoothstep(.012, .12, a) * night;
          c += night * vec3(.60, .74, 1.) * (.030 * exp(-a * 34.) + .010 * exp(-a * 7.));       // 月亮边上的晕
          c = mix(c, vec3(1., .96, .86) * mix(.55, 1.05, smoothstep(.25, .62, sea)) * .85, disc * night);
        }
        gl_FragColor = vec4(misted(c, cameraPosition, cameraPosition + v * 400.), 1.);
      }`,
    side: THREE.BackSide, depthWrite: false, depthTest: false,
  })
  addMist(m.uniforms)
  const s = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), m)
  s.frustumCulled = false
  s.renderOrder = -100
  return s
}

// 炊烟：一张朝着人的片，片上每个点顺着视线往里走，把烟一层层加起来；飘法和成品图是一个式子
export function makeSmoke(at, low) {
  const H = 4.6, n = low ? 12 : 24
  const m = new THREE.ShaderMaterial({
    uniforms: { at: { value: new THREE.Vector3(...at) }, amount: { value: 0 }, t: { value: 0 }, sun: { value: new THREE.Color() }, sky: { value: new THREE.Color() }, dir: { value: new THREE.Vector3() } },
    vertexShader: `varying vec3 w; void main(){
      vec3 c = (modelMatrix * vec4(0., 0., 0., 1.)).xyz, r = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]), u = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
      w = c + (r * position.x + u * position.y) * 4.2; gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.); }`,
    fragmentShader: `
      uniform vec3 at, sun, sky, dir; uniform float amount, t; varying vec3 w;
      float h(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
      float ns(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
        return mix(mix(mix(h(i), h(i + vec3(1,0,0)), f.x), mix(h(i + vec3(0,1,0)), h(i + vec3(1,1,0)), f.x), f.y),
                   mix(mix(h(i + vec3(0,0,1)), h(i + vec3(1,0,1)), f.x), mix(h(i + vec3(0,1,1)), h(i + vec3(1,1,1)), f.x), f.y), f.z); }
      float fb(vec3 p) { return ns(p) * .5 + ns(p * 2.1 + 3.) * .27 + ns(p * 4.3 + 7.) * .15${low ? '' : ' + ns(p * 8.9 + 1.) * .08'}; }
      float smoke(vec3 p, out float up) {
        vec3 q = p - at; float s = (q.y + .06) / ${H.toFixed(1)}; up = s;
        if (s <= 0. || s >= 1.) return 0.;
        float dr = pow(s, 1.35), bend = min(s * 3., 1.) * 1.3;
        vec2 sway = (vec2(ns(vec3(3., q.y * .9 - t * .35, 1.)), ns(vec3(9., q.y * .9 - t * .35, 5.))) - .5) * bend;
        float r = length(q.xz - vec2(dr * 3.1, dr * 2.6) - sway), R = .15 + pow(s, .75);
        if (r > R * 1.7) return 0.;
        float e = 1. - r / R;
        vec3 f = p * 2.3 - vec3(dr * 3.1, 0., dr * 2.6) * 1.2 - vec3(0., t * 1.5, 0.);
        return smoothstep(.18, .95, e + (fb(f) - .5) * 2.2) * smoothstep(0., .01, s) * pow(1. - s, 1.6) * 2.9 * amount / (.16 + s);
      }
      void main() {
        vec3 d = normalize(w - cameraPosition), a = at + vec3(-1., -.05, -1.), b = at + vec3(5., ${H.toFixed(1)}, 4.6);
        vec3 p0 = (a - cameraPosition) / d, p1 = (b - cameraPosition) / d, lo = min(p0, p1), hi = max(p0, p1);
        float s0 = max(max(lo.x, lo.y), max(lo.z, .1)), s1 = min(hi.x, min(hi.y, hi.z));
        if (s1 <= s0) discard;
        float mid = (s0 + s1) * .5, hz = max(dot(d.xz, d.xz), 1e-4);                 // 只在烟柱跟前走，步子才能细
        float tall = 0.;
        for (int i = 0; i < 3; i++) {
          tall = clamp((cameraPosition.y + d.y * mid - at.y + .06) / 4.6, 0., 1.);
          float dr = pow(tall, 1.35);
          mid = clamp(dot(at.xz + vec2(dr * 3.1, dr * 2.6) - cameraPosition.xz, d.xz) / hz, s0, s1);
        }
        float wide = ((.15 + pow(tall, .75)) * 1.7 + min(tall * 3., 1.) * .45 + .1) / sqrt(hz);
        s0 = max(s0, mid - wide); s1 = min(s1, mid + wide);
        if (s1 <= s0) discard;
        float st = (s1 - s0) / ${n}., s = s0 + st * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), T = 1., up;
        float g = .25, k = dot(d, dir), hg = (1. - g * g) / (12.566 * pow(1. + g * g - 2. * g * k, 1.5));
        vec3 L = vec3(0.);
        for (int i = 0; i < ${n}; i++, s += st) {
          vec3 p = cameraPosition + d * s; float q = smoke(p, up);
          if (q <= .001) continue;
          float x = exp(-q * st), sh = exp(-smoke(p + dir * .22, up) * .35);
          L += T * (1. - x) * .95 * (sky + sun * hg * sh); T *= x;
          if (T < .02) break;
        }
        if (T > .995) discard;
        gl_FragColor = vec4(L, 1. - T);
      }`,
    transparent: true, depthWrite: false, premultipliedAlpha: true,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
  })
  const s = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m)
  s.position.set(at[0] + 1.5, at[1] + 2.2, at[2] + 1.3)
  s.frustumCulled = false
  s.renderOrder = 8
  return s
}

// 亮着的灯泡：灯丝一点白，外头一圈暖光
export function makeBulb(at) {
  const m = new THREE.ShaderMaterial({
    uniforms: { k: { value: 1 } },
    vertexShader: 'varying vec2 v; void main(){ v = position.xy; vec4 p = modelViewMatrix * vec4(0., 0., 0., 1.); p.xy += position.xy * .30; p.z += .04; gl_Position = projectionMatrix * p; }',
    fragmentShader: `uniform float k; varying vec2 v; void main(){ float r = length(v) * .30; if (r > .3) discard;
      float core = smoothstep(.032, .012, r), halo = .0009 / (r * r + .0016) * smoothstep(.30, .05, r);
      gl_FragColor = vec4((vec3(1., .72, .40) * core * 4. + vec3(1., .55, .22) * halo * .55) * k, 1.); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  })
  const s = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m)
  s.position.set(...at)
  s.renderOrder = 7
  return s
}
