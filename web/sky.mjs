// 高动态全景图：每个像素 4 个半精度数，最后一个永远是 1
export const isSky = f => /_(sky|glass|env_\w+)\.bin$/.test(f)
export const sky = b => {
  const n = b.length / 8, a = new Uint16Array(b.buffer, b.byteOffset, n * 4), o = new Uint8Array(n * 6)
  for (let c = 0; c < 3; c++) for (let i = 0, was = 0; i < n; i++) {
    const v = a[i * 4 + c], d = v - was & 65535
    if (a[i * 4 + 3] !== 15360) throw new Error('透明不是 1')
    o[c * n + i] = d & 255; o[(c + 3) * n + i] = d >> 8; was = v
  }
  return o
}
