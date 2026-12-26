// 文件从哪儿来：网站上按网址取；单文件版（web/single.mjs 打的）全装在页面里，拆出来用
import bgm from '../../assets/audio/bgm.mp3?url'
import { unsky, unzip } from './unsky.js'

const base = import.meta.env.BASE_URL, box = window.__box          // 单文件才有
export const page = (n, low) => `${n}${(box ? !box.has(n + '.ktx2') : low) ? '_s' : ''}.ktx2`          // 大图：手机用小的（_s）；单文件里装的哪套就用哪套
const fetched = async u => { const r = await fetch(base + 'models/' + u); if (!r.ok) throw new Error('少了文件 ' + u); return r }
const packed = import.meta.env.VITE_SKY === 'z'                     // 放到网上的那份（web/site.mjs）全景图是压过的
export const raw = async u => {
  if (box) return box.take(u)
  const sky = packed && /_(sky|glass|env_\w+)\.bin$/.test(u), b = await (await fetched(sky ? u + 'z' : u)).arrayBuffer()
  return sky ? unsky(await unzip(b)) : b
}
export const get = u => box ? box.take(u).then(b => JSON.parse(new TextDecoder().decode(b))) : fetched(u).then(r => r.json())
// 只认网址的（图片、音乐、解码器）：单文件里现做一个临时网址
const made = {}
const blob = (n, type) => made[n] ||= URL.createObjectURL(new Blob([box.now(n)], { type }))
export const image = async (u, load) => {
  if (!box) return load(base + 'models/' + u)
  const at = URL.createObjectURL(new Blob([box.now(u)], { type: 'image/webp' }))
  try { return await load(at) } finally { URL.revokeObjectURL(at) }
}
export const music = () => box ? blob('bgm.mp3', 'audio/mpeg') : bgm
export const decoder = base + 'basis/'
export const redirect = u => !box ? u : u.endsWith('basis_transcoder.js') ? blob('basis_transcoder.js', 'text/javascript') : u.endsWith('basis_transcoder.wasm') ? blob('basis_transcoder.wasm', 'application/wasm') : u
