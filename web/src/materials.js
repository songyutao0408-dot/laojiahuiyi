// 给 glb 里的材质接上光照图；树叶透光、随风摆
import * as THREE from 'three'
import { addMist, MIST } from './air.js'

export const wind = { value: 0 }
// 远处的雾：和 Blender 里远处树林的雾是一个颜色
export const haze = { value: new THREE.Color(.80, .70, .56).multiplyScalar(.62) }
const HAZE = `
  { float far = length(vViewPosition), f = 1. - exp(-far / 95.); gl_FragColor.rgb = mix(gl_FragColor.rgb, haze, f); }`
const fogged = s => {
  s.uniforms.haze = haze
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 haze;').replace('#include <opaque_fragment>', '#include <opaque_fragment>' + HAZE)
}
const misty = s => {                                              // 院子里、院外的东西隔着清晨的薄雾
  addMist(s.uniforms)
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + MIST)
    .replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.rgb = misted(gl_FragColor.rgb, cameraPosition, cameraPosition - vViewPosition * mat3(viewMatrix));')
}

// 眼睛是分着适应的：站在院子里往黑屋里看，屋里也看得见一点；站在屋里往外看，外头不会白成一片
const adapted = (s, gain) => {
  s.uniforms.gain = gain
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float gain;').replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.rgb *= gain;')
}

// 炭火多亮：跟着曝光走，怎么适应看着都是红的
export const fire = { value: 1 }
// 照进屋里的太阳压掉多少
export const beamIn = { value: 1 }

// 三维的平滑随机数，跟着东西的真实位置走
const GRAIN = `
vec2 jig = vec2(0.), jigN = vec2(0.);
float spot(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float grain(vec3 p) {
  vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(spot(i), spot(i + vec3(1,0,0)), f.x), mix(spot(i + vec3(0,1,0)), spot(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(spot(i + vec3(0,0,1)), spot(i + vec3(1,0,1)), f.x), mix(spot(i + vec3(0,1,1)), spot(i + vec3(1,1,1)), f.x), f.y), f.z);
}`

// 光照图存的是开了方的（光/最大值），8 位也不断层。u：这个区共用的一套数，换时间只改它
//   layers：能开关的光（灶火、里屋的灯、电视），各自一张图，亮多少看 layerK
export function lights(names, even) {
  const u = { lightRange: { value: 1 }, lightPow: { value: 2 }, gain: { value: 1 }, evenAt: { value: 0 }, seenK: { value: 2.2 } }
  for (let i = 0; i < names.length; i++) { u['layer' + i] = { value: black }; u['layerK' + i] = { value: 0 } }
  return { u, names, even }
}
export const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1)
black.needsUpdate = true

// 水桶里的波纹（play.js 每帧改）：圆心、水面高、半径，多大，走到哪儿了
export const pool = { at: { value: new THREE.Vector4(0, -9, 0, 0) }, amp: { value: 0 }, t: { value: 0 } }

export function lit(m, light, L, kind = '', outdoors = true, boned = '') {
  const { u, names, even } = L
  m.lightMap = light
  m.lightMapIntensity = 1
  m.envMapIntensity = 1
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u, outdoors ? {} : { beamIn })
    if (boned) {                                                    // 会动的：细颗粒跟着原来的位置走，不然一动花纹就在身上爬
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRest;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = (modelMatrix * vec4(position, 1.)).xyz;')
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vRest;')
    }
    if (boned === '井') Object.assign(s.uniforms, { pool: pool.at, poolK: pool.amp, poolT: pool.t })
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float lightRange, lightPow, evenAt, seenK, beamIn;' + (boned === '井' ? 'uniform vec4 pool; uniform float poolK, poolT;' : '') + names.map((_, i) => `uniform sampler2D layer${i}; uniform float layerK${i};`).join(' ') + GRAIN)
      .replace('#include <map_fragment>', kind === 'far' || kind === 'glow' ? '#include <map_fragment>' : `
        #ifdef USE_MAP
        { // 走近了贴图不够细：粗糙的东西（土、砖、布）掺一点真尺寸的细颗粒，压缩留下的方块也打散
          vec2 size = vec2(textureSize(map, 0));
          float step1 = length(fwidth(vMapUv * size));                        // 一个像素跨几格
          float dull = smoothstep(.72, .88, texture2D(roughnessMap, vRoughnessMapUv).g);
          vec3 at = ${boned ? 'vRest' : 'cameraPosition - vViewPosition * mat3(viewMatrix)'};
          float px = length(fwidth(at)), n = 0.;
          float big = (1. - smoothstep(.25, 1.1, step1)) * dull;
          float soft = (1. - smoothstep(1., 2.6, step1)) * dull;
          float loose = soft * smoothstep(.0016, .003, px / step1);     // 只打散粗的：土、墙；布的花纹不动，光打散起伏
          vec2 go = vec2(0.);
          if (big + soft > .01) {
            // 颗粒在屏幕上总是两三个像素大：粗了，错开的地方会连成一条条虫子似的弯道
            float oct = max(0., log2(1. / (2.4 * px * 700.))), o0 = 700. * exp2(floor(oct));
            vec3 a0 = at * o0, a1 = at * o0 * 2. + 11.7;
            go = mix(vec2(grain(a0), grain(a0.zxy + 7.3)), vec2(grain(a1), grain(a1.zxy + 7.3)), fract(oct)) - .5;
            n = (grain(at * 170.) - .5) * (1. - smoothstep(.002, .006, px)) + (grain(at * 430. + 3.1) - .5) * (1. - smoothstep(.0008, .0024, px)) * .8;
          }
          jig = go * loose * 6. / size;
          jigN = go * soft * 6. / size;
          diffuseColor *= texture2D(map, vMapUv + jig);
          diffuseColor.rgb *= 1. + n * big * .34;
        }
        #endif`)
      .replace('#include <normal_fragment_maps>', THREE.ShaderChunk.normal_fragment_maps.replaceAll('vNormalMapUv )', 'vNormalMapUv + jigN )') + (boned !== '井' ? '' : `
        { // 水面一圈圈往外走的波纹
          vec3 w = cameraPosition - vViewPosition * mat3(viewMatrix);
          vec2 d = w.xz - pool.xz; float r = length(d);
          if (poolK > .002 && r < pool.w && abs(w.y - pool.y) < .02) {
            float s = cos(r * 175. - poolT * 19.) * .8 + cos(r * 260. - poolT * 23. + d.x * 40.) * .5 + sin(d.x * 150. + poolT * 13.) * sin(d.y * 170. - poolT * 15.) * .7;
            normal = normalize(normal - (viewMatrix * vec4(d.x / max(r, .004), 0., d.y / max(r, .004), 0.)).xyz * s * .34 * poolK * (1. - .5 * r / pool.w));
          }
        }`))
      .replace('#include <roughnessmap_fragment>', THREE.ShaderChunk.roughnessmap_fragment.replaceAll('vRoughnessMapUv )', 'vRoughnessMapUv + jig )'))
      .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
        material.specularColor *= mix(1., .35, smoothstep(.55, .85, texelRoughness.g) * (1. - metalnessFactor))${kind === 'cut' ? ' * .4' : ''}; material.specularColorBlended = mix(material.specularColor, diffuseColor.rgb, metalnessFactor);      // 土、砖、布这些粗东西几乎不反光`)
      .replace('#include <lights_fragment_begin>', `#include <lights_fragment_begin>
        #if NUM_DIR_LIGHTS > 0
          { // 斜着照的时候，凹进去的地方晒不着
            float o = mix(1., texelRoughness.r, .6);                          // 缝里也有散进去的光，别压到全黑
            float dent = saturate(abs(dot(geometryNormal, directionalLights[0].direction)) + 2. * o * o - 1.);
            #ifdef USE_NORMALMAP_TANGENTSPACE
              { // 高低图上朝太阳走几步，看有没有砖沿挡着
                vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition), N = normalize(cross(px, py));
                vec2 ux = dFdx(vNormalMapUv), uy = dFdy(vNormalMapUv);
                float det = ux.x * uy.y - ux.y * uy.x;
                vec3 L = directionalLights[0].direction;
                if (dot(N, vViewPosition) < 0.) N = -N;
                float up = dot(N, L);
                if (up > .05 && abs(det) > 1e-14 && length(px) < .02) {
                  vec3 T = (px * uy.y - py * ux.y) / det, B = (py * ux.x - px * uy.x) / det;       // 贴图走一格，世界里走多远
                  vec2 go = vec2(dot(L, T) / dot(T, T), dot(L, B) / dot(B, B));                    // 朝太阳走一米，贴图上走多少
                  float h0 = texture2D(normalMap, vNormalMapUv + jigN).a, sh = 0., j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
                  for (int i = 0; i < 8; i++) {
                    float d = (float(i) + .3 + j) / 8. * .022 / max(up, .3);                         // 最多看 2 厘米高的坎
                    float h = textureLod(normalMap, vNormalMapUv + jigN + go * d, 0.).a;
                    sh = max(sh, clamp(((h - h0) * .05 - d * up - .0006) / .0016, 0., 1.));
                  }
                  dent = min(dent, 1. - sh);
                }
              }
            #endif
            ${outdoors ? '' : 'dent *= beamIn;'}
            reflectedLight.directDiffuse *= dent;
            reflectedLight.directSpecular *= dent;
          }
        #endif`)
      .replace('#include <lights_fragment_maps>', `
        #ifdef USE_LIGHTMAP
          vec3 lt = texture2D(lightMap, vLightMapUv).rgb;
          lt *= lt; if (lightPow > 3.) lt *= lt;
          lt *= lightRange;
          ${names.map((_, i) => `if (layerK${i} > 0.) { vec3 q = texture2D(layer${i}, vLightMapUv).rgb; q *= q; lt += q * q * layerK${i}; }`).join('\n')}
          vec3 lightMapIrradiance = lt * PI * texelRoughness.r;          // 天光和反弹光；砖缝里再暗一点
          ${even ? `if (evenAt > 0.) lightMapIrradiance *= pow(evenAt / (dot(lt, vec3(.333)) + evenAt * .02), ${even.toFixed(2)});      // 又黑又亮的地方，眼睛会把两头往中间拉` : ''}
          irradiance += lightMapIrradiance;
        #endif
        #if defined(USE_ENVMAP) && defined(STANDARD)
          vec3 env = getIBLRadiance(geometryViewDir, geometryNormal, material.roughness);
          float seen = texelRoughness.r * clamp(dot(lt, vec3(.333)) * seenK, 0., 1.);   // 背光、墙角里反光也暗：跟这间屋平常多亮比
          seen *= mix(1., .25, step(2.21, seenK) * smoothstep(.25, .55, texelRoughness.g) * (1. - metalnessFactor));          // 屋里：木头、布只留一点光泽，不然发白；铁、瓷、玻璃照常
          radiance += env * seen;
        #endif`)
    adapted(s, u.gain)                                             // 倒着套：先远雾，再薄雾，最后眼睛适应
    if (outdoors) misty(s)
    if (kind === 'far') fogged(s)
    if (kind === 'glow') s.uniforms.fire = fire, s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float fire;').replace('#include <opaque_fragment>', `
        outgoingLight = totalDiffuse + totalSpecular + pow(diffuseColor.rgb, vec3(1.5)) * vec3(1.5, .42, .07) * fire / gain;            // 炭火自己发亮
        #include <opaque_fragment>`)
  }
  m.customProgramCacheKey = () => ['lit', kind, names.length, even, outdoors, boned].join()
  return m
}

// 叶片卡：一张带透明边的小片，边上按清楚程度羽化，远了不闪
export function card(m, through, sway, dry, tint, hair, far, gain, outdoors) {
  return leaf(m, through, sway, dry, tint, hair, far, gain, outdoors, true)
}

export function leaf(m, through, sway, dry, tint, hair = false, far = false, gain = { value: 1 }, outdoors = true, cut = false) {
  m.side = THREE.DoubleSide
  if (!cut) m.normalMap = null
  if (cut) { m.alphaTest = 0; m.alphaToCoverage = true }
  m.roughness = .55
  m.roughnessMap = m.metalnessMap = null
  m.metalness = 0
  m.onBeforeCompile = s => {
    s.uniforms.wind = wind
    s.uniforms.through = { value: through }
    s.uniforms.tintA = { value: new THREE.Vector3(...tint[0]) }
    s.uniforms.tintB = { value: new THREE.Vector3(...tint[1]) }
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float wind; attribute float sky; varying float vTint, vSky;')
      .replace('#include <begin_vertex>', `
        vec3 transformed = vec3(position);
        vSky = sky;
        vTint = 0.;
        #ifdef USE_INSTANCING
          vec3 at = instanceMatrix[3].xyz;
          vTint = fract(sin(dot(at, vec3(12.9898, 78.233, 37.719))) * 43758.5453);
          #if ${sway > 0 ? 1 : 0}
            float gust = .6 + .4 * sin(wind * .35 + at.x * .3 + at.z * .2);
            float w = sin(wind * 1.7 + at.x * 1.9 + at.y * 1.3 + vTint * 6.28) * gust;
            float w2 = sin(wind * 3.1 + vTint * 12. + position.z * 3.) * gust;
            transformed.y += (w * .10 + w2 * .05) * abs(position.z) * ${sway.toFixed(2)};
            transformed.x += w2 * .05 * abs(position.z) * ${sway.toFixed(2)};
          #endif
        #endif`)
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float through; uniform vec3 tintA, tintB; varying float vTint, vSky;')
      .replace('#include <normal_fragment_begin>', hair ? THREE.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', '1.0') : '#include <normal_fragment_begin>')      // 毛按皮的朝向受光，不分正反面
      .replace('#include <map_fragment>', `${cut ? `
        vec2 tx = vMapUv * vec2(textureSize(map, 0));
        float lodAt = .5 * log2(max(max(dot(dFdx(tx), dFdx(tx)), dot(dFdy(tx), dFdy(tx))), 1e-6));
        diffuseColor *= textureLod(map, vMapUv, clamp(lodAt - .3, 0., ${hair ? '3.' : '4.'}));      // 缩得太小会混进图集里旁边东西的颜色` : '#include <map_fragment>'}
        #ifdef FINE
          diffuseColor.a = opacity * textureLod(map, vMapUv, clamp(lodAt, 0., 5.)).a;
        #endif
        diffuseColor.rgb *= mix(tintA, tintB, vTint);
        ${cut ? `{ // 越远贴图越小，叶子会变瘦，补回来；边上按一个像素的宽度过渡
          vec2 px = vMapUv * vec2(textureSize(map, 0));
          float lod = max(0., .5 * log2(max(dot(dFdx(px), dFdx(px)), dot(dFdy(px), dFdy(px)))));
          float a = diffuseColor.a * (1. + lod * .22);
          diffuseColor.a = clamp((a - .45) / max(fwidth(a), .02) + .5, 0., 1.);
          #ifdef FINE
            diffuseColor.a = smoothstep(.12, .8, a) * .7;
          #endif
          if (diffuseColor.a < .02) discard;
        }` : ''}`)
      .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
        material.specularColor *= ${hair ? '.3' : '.8'}; material.specularColorBlended = mix(material.specularColor, diffuseColor.rgb, metalnessFactor);`)
      .replace('#include <lights_fragment_begin>', `
        vec3 keepColor = material.diffuseColor;
        material.diffuseColor *= 1. - through;
        #include <lights_fragment_begin>
        #if NUM_DIR_LIGHTS > 0
          { // 光从背面透过来
            float back = saturate(dot(-geometryNormal, directionalLights[0].direction));
            float sh = 1.;
            #if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
              sh = getShadow(directionalShadowMap[0], directionalLightShadows[0].shadowMapSize, directionalLightShadows[0].shadowIntensity, directionalLightShadows[0].shadowBias, directionalLightShadows[0].shadowRadius, vDirectionalShadowCoord[0]);
            #endif
            reflectedLight.directDiffuse += back * sh * directionalLights[0].color * BRDF_Lambert(keepColor * ${dry ? 'vec3(1.1, 1.08, .85)' : 'vec3(1.8, 1.95, 1.2)'}) * through;
          }
        #endif
        material.diffuseColor = keepColor;`)
      .replace('#include <lights_fragment_maps>', `#include <lights_fragment_maps>
        irradiance *= ${hair ? '.62 + .38 * vSky' : '.12 + vSky * (.35 + .75 * vSky)'};                      // 看不见天的地方暗
        radiance *= vSky;`)
    adapted(s, gain)
    if (outdoors) misty(s)
    if (far) fogged(s)
  }
  m.customProgramCacheKey = () => ['leaf', sway, dry, hair, far, cut, outdoors].join()
  return m
}

// 旧玻璃：越斜着看越映天，落着土；pano 是窗户跟前的一圈景
export function glass(pano, dust) {
  return new THREE.ShaderMaterial({
    uniforms: { pano: { value: pano }, dust: { value: dust } },
    vertexShader: 'varying vec3 p, n; varying vec2 v; void main(){ v = uv; vec4 w = modelMatrix * vec4(position, 1.); p = w.xyz; n = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: `
      uniform sampler2D pano; uniform vec3 dust; varying vec3 p, n; varying vec2 v;
      float h(vec2 q){ return fract(sin(dot(q, vec2(127.1, 311.7))) * 43758.5453); }
      float ns(vec2 q){ vec2 i = floor(q), f = fract(q); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1., 0.)), f.x), mix(h(i + vec2(0., 1.)), h(i + 1.), f.x), f.y); }
      float fb(vec2 q){ return ns(q) * .5 + ns(q * 2.1) * .25 + ns(q * 4.3) * .15 + ns(q * 9.) * .1; }
      void main(){
        vec3 d = normalize(p - cameraPosition), m = normalize(n);
        if (dot(d, m) > 0.) m = -m;
        vec2 q = p.xy + p.zz * vec2(1., .3);
        m = normalize(m + (vec3(ns(q * 3.5), ns(q * 3.5 + 9.), ns(q * 3.5 + 23.)) - .5) * .035);          // 老玻璃不平
        vec3 r = reflect(d, m);
        vec2 u = vec2(atan(r.z, r.x) / 6.2831853 + .5, asin(clamp(r.y, -1., 1.)) / 3.14159265 + .5);
        vec3 sky = textureLod(pano, u, 0.).rgb;
        float c = 1. - abs(dot(d, m)), F = .055 + .945 * c * c * c * c * c;
        F = min(1., F * 1.7);                                                                             // 前后两面都映
        float k = smoothstep(.4, .75, fb(q * 5.)) * .4;
        gl_FragColor = vec4(mix(sky * F, dust, k), mix(1. - (1. - F) * .82, 1., k));
      }`,
    transparent: true, premultipliedAlpha: true, toneMapped: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
  })
}
