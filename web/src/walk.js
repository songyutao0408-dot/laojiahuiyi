// 走路：碰撞、台阶、往门洞中线靠。只算平面和脚底高度，不碰画面
const R = .17                                                  // 小孩身子的半径
export const EYE = 1.2

export function makeWalk(info, houses) {
  const S = info.solids.map(([name, x, z, w, d, a]) => ({ name, x, z, w, d, c: Math.cos(a), s: Math.sin(a) }))
  const st = info.steps, N = houses.house, K = houses.kitchen
  const pos = { x: -8.6, z: 6.5, y: 0 }
  // 北屋门前的台阶：三级；屋里、厨房里的地坪
  function floor(x, z) {
    if (x > N[0] && x < N[1] && z < N[3]) return st.top
    if (x > K[0] && x < K[1] && z > K[2] && z < K[3]) return .05
    if (x > st.x0 && x < st.x1 && z < st.z + st.count * st.run) return Math.min(st.count, Math.ceil((st.z + st.count * st.run - z) / st.run)) * st.rise
    return 0
  }
  function push(p) {                                             // 顶出去；几块挨着的来回多顶几遍
    for (let k = 0; k < 4; k++) {
      let hit = false
      for (const b of S) {
        const dx = p.x - b.x, dz = p.z - b.z
        if (dx * dx + dz * dz > (b.w + b.d + R + .1) ** 2) continue
        const u = dx * b.c + dz * b.s, v = -dx * b.s + dz * b.c
        const cu = Math.max(-b.w, Math.min(b.w, u)), cv = Math.max(-b.d, Math.min(b.d, v))
        let eu = u - cu, ev = v - cv, d = Math.hypot(eu, ev), out
        if (d >= R) continue
        hit = true
        if (d > 1e-5) { out = (R - d) / d; eu *= out; ev *= out }
        else {                                                  // 人已经在里头了，往最近的边出去
          const a = b.w - Math.abs(u), c = b.d - Math.abs(v)
          if (a < c) { eu = Math.sign(u || 1) * (a + R); ev = 0 } else { ev = Math.sign(v || 1) * (c + R); eu = 0 }
        }
        p.x += eu * b.c - ev * b.s
        p.z += eu * b.s + ev * b.c
      }
      if (!hit) return true
    }
    return S.every(b => {                                       // 还卡着就算走不过去
      const dx = p.x - b.x, dz = p.z - b.z, u = Math.abs(dx * b.c + dz * b.s) - b.w, v = Math.abs(-dx * b.s + dz * b.c) - b.d
      return Math.hypot(Math.max(u, 0), Math.max(v, 0)) > R - .02
    })
  }
  function step(dx, dz) {
    const len = Math.hypot(dx, dz)
    if (!len) return false
    for (const [mx, mz, axis, w] of info.doors) {                // 冲着门走，慢慢往门洞中线靠
      const along = axis === 'z' ? dz : dx, side = axis === 'z' ? pos.x - mx : pos.z - mz, far = axis === 'z' ? pos.z - mz : pos.x - mx
      if (Math.abs(far) < 1.1 && Math.abs(side) < w * .75 && Math.abs(along) > len * .6) {
        const k = -side * Math.min(1, len * 3.2)
        if (axis === 'z') dx += k; else dz += k
      }
    }
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / .06)), was = { x: pos.x, z: pos.z }
    for (let i = 0; i < n; i++) {
      const p = { x: pos.x + dx / n, z: pos.z + dz / n }
      if (!push(p)) break
      if (floor(p.x, p.z) - floor(pos.x, pos.z) > .32) break       // 台子侧面太高，上不去
      const out = Math.abs(p.x) > 7.5 || Math.abs(p.z) > 9            // 出了院子，离大门最远 25 米
      if (out && Math.hypot(p.x + 7.3, p.z - 6.5) > 25) break
      pos.x = p.x; pos.z = p.z
    }
    return Math.hypot(pos.x - was.x, pos.z - was.z) > 1e-4
  }
  function settle(dt) {                                          // 上下台阶，身子缓一下
    const f = floor(pos.x, pos.z)
    pos.y += (f - pos.y) * (1 - Math.exp(-dt * 11))
    if (Math.abs(f - pos.y) < .001) pos.y = f
  }
  return { pos, step, settle, floor, push, solids: S }
}

// 站在哪儿：yard 院子 / west 外屋 / inner 里屋 / east 东北屋 / kitchen 厨房
export function whereAt(x, y, z) {
  if (y > 3.3) return 'yard'
  if (x > -7.4 && x < 1.5 && z > -8.9 && z < -4.12) return x < -1.5 ? 'west' : 'inner'
  if (x > 1.5 && x < 7.4 && z > -8.9 && z < -4.12) return 'east'
  if (x > -7.4 && x < -4.62 && z > -1.9 && z < 2.9 && y < 2.2) return 'kitchen'
  return 'yard'
}
