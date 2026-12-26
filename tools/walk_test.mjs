// 走路自检：从大门走到各处，看走不走得到；再在院子里乱走，看会不会卡进墙里。node tools/walk_test.mjs yard.json
import { readFile } from 'node:fs/promises'
import { makeWalk } from '../web/src/walk.js'
const J = JSON.parse(await readFile(process.argv[2], 'utf8')).walk
const N = { house: [-7.5, 7.5, -9, -4], kitchen: [-7.5, -4.5, -2, 3] }
const w = makeWalk(J, N), s = .1
// 铺开格子一圈圈往外找，走一步算一步（和真人走一样过碰撞）
const key = (x, z) => Math.round(x / s) + ',' + Math.round(z / s)
const start = [-8.6, 6.5], seen = new Map([[key(...start), start]]), Q = [start]
while (Q.length) {
  const [x, z] = Q.shift()
  for (const [dx, dz] of [[s, 0], [-s, 0], [0, s], [0, -s]]) {
    const k = key(x + dx, z + dz)
    if (seen.has(k) || Math.abs(x) > 9 || Math.abs(z) > 10) continue
    w.pos.x = x; w.pos.z = z
    w.step(dx, dz)
    if (Math.hypot(w.pos.x - x - dx, w.pos.z - z - dz) < .05) { seen.set(k, [w.pos.x, w.pos.z]); Q.push([w.pos.x, w.pos.z]) }
  }
}
const goal = { 影背墙前: [-4.2, 6.5], 当院: [1, 2], 压水井: [1.6, -1], 西北屋门口: [-3.75, -3], 外屋: [-3.4, -6], 里屋: [0, -6.2], 里屋炕前: [0, -6.6], 东北屋: [4, -6], 东屋床边: [3.6, -5.4], 厨房: [-5.3, -.3], 灶前: [-5, -.4], 厨房当中: [-5.7, .7], 厨房架子前: [-5.5, 1.45], 厨房西南角: [-6.9, 2.4], 厨房东南: [-5.6, 2.4], 厨房西边: [-6.9, 1], 三马车右边: [-1.5, 4.1], 茅厕: [6, 6.6], 菜地边: [4.8, 0], 秋千: [2.4, 4.3], 猪圈外: [4.7, 4.2], 大门外: [-9, 6] }
for (const [n, [x, z]] of Object.entries(goal)) {
  const near = [...seen.values()].reduce((a, p) => Math.min(a, Math.hypot(p[0] - x, p[1] - z)), 9)
  console.log(near < .35 ? '到得了' : '到不了 差' + near.toFixed(1), n)
}
let bad = 0
for (const [x, z] of seen.values()) {
  const inWall = (x > -7.5 && x < 7.5 && z > -9 && z < -4 && (x < -7.26 || x > 7.26 || z < -8.76 || (z > -4.24 && Math.abs(Math.abs(x) - 3.75) > .45)))
  bad += inWall
}
console.log('走得到', seen.size, '格，进了墙的', bad)
const X0 = -9, X1 = 7.6
for (let z = -9; z < 9.2; z += .4) console.log([...Array(Math.round((X1 - X0) / .2))].map((_, i) => { const x = X0 + i * .2; return [...Array(4)].some((_, j) => seen.has(key(x + (j % 2) * s, z + (j >> 1) * s))) ? '·' : '█' }).join(''))
