// 给 glb 里的材质接上光照图；树叶透光、随风摆
import * as THREE from 'three'

export const wind = { value: 0 }
// 远处的雾：和 Blender 里远处树林的雾是一个颜色
export const haze = { value: new THREE.Color(.80, .70, .56).multiplyScalar(.62) }
const HAZE = `
  { float far = length(vViewPosition), f = 1. - exp(-far / 95.); gl_FragColor.rgb = mix(gl_FragColor.rgb, haze, f); }`
const fogged = s => {
  s.uniforms.haze = haze
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 haze;').replace('#include <opaque_fragment>', '#include <opaque_fragment>' + HAZE)
}

// 光照图存的是 sqrt(光/最大值)，8 位也不断层
export function lit(m, light, range, kind = '', pow = 2) {
  m.lightMap = light
  m.lightMapIntensity = 1
  m.envMapIntensity = 1
  m.onBeforeCompile = s => {
    s.uniforms.lightRange = range
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float lightRange;')
      .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
        material.specularColor *= mix(1., .35, smoothstep(.55, .85, texelRoughness.g) * (1. - metalnessFactor)); material.specularColorBlended = mix(material.specularColor, diffuseColor.rgb, metalnessFactor);      // 土、砖、布这些粗东西几乎不反光`)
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
                  float h0 = texture2D(normalMap, vNormalMapUv).a, sh = 0., j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
                  for (int i = 0; i < 8; i++) {
                    float d = (float(i) + .3 + j) / 8. * .022 / max(up, .3);                         // 最多看 2 厘米高的坎
                    float h = textureLod(normalMap, vNormalMapUv + go * d, 0.).a;
                    sh = max(sh, clamp(((h - h0) * .05 - d * up - .0006) / .0016, 0., 1.));
                  }
                  dent = min(dent, 1. - sh);
                }
              }
            #endif
            reflectedLight.directDiffuse *= dent;
            reflectedLight.directSpecular *= dent;
          }
        #endif`)
      .replace('#include <lights_fragment_maps>', `
        #ifdef USE_LIGHTMAP
          vec3 lt = texture2D(lightMap, vLightMapUv).rgb;
          ${pow === 4 ? 'lt *= lt;' : ''}
          vec3 lightMapIrradiance = lt * lt * lightRange * PI * texelRoughness.r;          // 天光和反弹光；砖缝里再暗一点
          irradiance += lightMapIrradiance;
        #endif
        #if defined(USE_ENVMAP) && defined(STANDARD)
          vec3 env = getIBLRadiance(geometryViewDir, geometryNormal, material.roughness);
          float seen = texelRoughness.r * clamp(dot(lt * lt * lightRange, vec3(.333)) * 2.2, 0., 1.);   // 背光、墙角里反光也暗
          radiance += env * seen;
        #endif`)
    if (kind === 'far') fogged(s)
    if (kind === 'glow') s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', `
        outgoingLight = totalDiffuse + totalSpecular + diffuseColor.rgb * diffuseColor.rgb * 6.;            // 炭火自己发亮
        #include <opaque_fragment>`)
  }
  m.customProgramCacheKey = () => 'lit' + kind + pow
  return m
}

// 叶片卡：一张带透明边的小片，边上按清楚程度羽化，远了不闪
export function card(m, through, sway, dry, tint, hair, far) {
  return leaf(m, through, sway, dry, tint, hair, far, true)
}

export function leaf(m, through, sway, dry, tint, hair = false, far = false, cut = false) {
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
      .replace('#include <map_fragment>', `${cut ? `
        vec2 tx = vMapUv * vec2(textureSize(map, 0));
        float lodAt = .5 * log2(max(max(dot(dFdx(tx), dFdx(tx)), dot(dFdy(tx), dFdy(tx))), 1e-6));
        diffuseColor *= textureLod(map, vMapUv, clamp(lodAt - .3, 0., ${hair ? '3.' : '4.'}));      // 缩得太小会混进图集里旁边东西的颜色` : '#include <map_fragment>'}
        diffuseColor.rgb *= mix(tintA, tintB, vTint);
        ${cut ? `{ // 越远贴图越小，叶子会变瘦，补回来；边上按一个像素的宽度过渡
          vec2 px = vMapUv * vec2(textureSize(map, 0));
          float lod = max(0., .5 * log2(max(dot(dFdx(px), dFdx(px)), dot(dFdy(px), dFdy(px)))));
          float a = diffuseColor.a * (1. + lod * .22);
          diffuseColor.a = clamp((a - .45) / max(fwidth(a), .02) + .5, 0., 1.);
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
        irradiance *= .12 + vSky * (.35 + .75 * vSky);                      // 看不见天的地方暗
        radiance *= vSky;`)
    if (far) fogged(s)
  }
  m.customProgramCacheKey = () => ['leaf', sway, dry, hair, far, cut].join()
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
