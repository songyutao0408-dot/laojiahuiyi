// 高动态全景图的压法（web/sky.mjs 压）：去掉透明、记和前一个像素的差、高低字节分开，再 gzip，比原样小六倍。这里还原
export const unzip = async b => {
  if (!window.DecompressionStream) throw new Error('这个浏览器太旧了，换新一点的 Chrome、Edge 或 Safari 打开')
  return new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
}
export const unsky = b => {
  const n = b.length / 6, out = new Uint16Array(n * 4), m = n * 3
  for (let c = 0; c < 3; c++) for (let i = 0, v = 0, at = c * n; i < n; i++, at++) out[i * 4 + c] = v = v + (b[at] | b[m + at] << 8) & 65535
  for (let i = 3; i < out.length; i += 4) out[i] = 15360
  return out.buffer
}
