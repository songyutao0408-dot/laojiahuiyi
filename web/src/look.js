// 颜色：查 Blender 导出来的表，和成品图用同一套处理
import * as THREE from 'three'

const N = 48, LO = -10.0, HI = 6.5

export async function loadLook(url) {
  const raw = new Uint8Array(await (await fetch(url)).arrayBuffer())
  const d = new Uint8Array(N * N * N * 4)
  for (let i = 0; i < N * N * N; i++) { d[i * 4] = raw[i * 3]; d[i * 4 + 1] = raw[i * 3 + 1]; d[i * 4 + 2] = raw[i * 3 + 2]; d[i * 4 + 3] = 255 }
  const t = new THREE.Data3DTexture(d, N, N, N)
  t.minFilter = t.magFilter = THREE.LinearFilter
  t.unpackAlignment = 1
  t.needsUpdate = true
  return t
}

// 最后一遍全屏：曝光 → 查表 → 轻微的颗粒
export function makeOutput(lut) {
  return new THREE.ShaderMaterial({
    uniforms: { tScene: { value: null }, tBloom: { value: null }, bloom: { value: 0 }, old: { value: null }, fade: { value: 0 }, lut: { value: lut }, exposure: { value: 1 }, time: { value: 0 } },
    vertexShader: 'varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }',
    fragmentShader: `
      precision highp sampler3D;
      uniform sampler2D tScene, tBloom, old; uniform float fade; uniform sampler3D lut; uniform float exposure, time, bloom; varying vec2 v;
      float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
      void main(){
        vec3 c = texture2D(tScene, v).rgb;
        c = max(c, 0.) * exposure;
        vec3 e = (log2(max(c, 1e-6) / .18) - (${LO.toFixed(1)})) / ${(HI - LO).toFixed(1)};
        e = clamp(e, 0., 1.) * ${(N - 1).toFixed(1)}/${N.toFixed(1)} + ${(.5 / N).toFixed(6)};
        c = texture(lut, e).rgb;
        if (fade > 0.) c = mix(c, texture2D(old, v).rgb, fade);                 // 换时间：上一幅慢慢化开
        c += (hash(gl_FragCoord.xy + time) - .5) / 160.;
        gl_FragColor = vec4(c, 1.);
      }`,
    depthTest: false, depthWrite: false, toneMapped: false,
  })
}
