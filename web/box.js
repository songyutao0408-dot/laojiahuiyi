// 单文件版自带的小仓库：文件都以文字存在页面里（<script type="text/plain" data-f="名字" data-z="怎么压的">），用到哪个拆哪个
// data-z：空 = 原样；z = gzip；h = 高动态全景图（去掉透明、记和前一个像素的差、高低字节分开，再 gzip），比原样小六倍
window.__box = (() => {
  const slot = n => { const e = document.querySelector(`script[data-f="${n}"]`); if (!e) throw new Error('少了文件 ' + n); return e }
  const text = s => {
    if (Uint8Array.fromBase64) return Uint8Array.fromBase64(s)
    const b = atob(s), a = new Uint8Array(b.length)
    for (let i = 0; i < a.length; i++) a[i] = b.charCodeAt(i)
    return a
  }
  const once = /\.(ktx2|glb)$|^(yard|far|west|east|kitchen|look)\.bin$/           // 只用一回的，拆完就扔，省内存；换时间要用的留着
  const now = n => { const e = slot(n), a = text(e.textContent); if (once.test(n)) e.remove(); return a }
  const unzip = async a => new Uint8Array(await new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
  const sky = b => {
    const n = b.length / 6, out = new Uint16Array(n * 4), m = n * 3
    for (let c = 0; c < 3; c++) for (let i = 0, v = 0, at = c * n; i < n; i++, at++) out[i * 4 + c] = v = v + (b[at] | b[m + at] << 8) & 65535
    for (let i = 3; i < out.length; i += 4) out[i] = 15360
    return out
  }
  const take = async n => {
    const how = slot(n).dataset.z, a = now(n)
    if (!how) return a.buffer
    if (!window.DecompressionStream) throw new Error('这个浏览器太旧了，换新一点的 Chrome、Edge 或 Safari 打开')
    const b = await unzip(a)
    return (how === 'h' ? sky(b) : b).buffer
  }
  return { now, take, has: n => !!document.querySelector(`script[data-f="${n}"]`) }
})()
