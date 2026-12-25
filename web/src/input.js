// 键盘、鼠标拖着看、手机摇杆
export function makeInput(el, stick) {
  const keys = new Set(), s = { x: 0, y: 0, run: false, lookX: 0, lookY: 0, zoom: 0, on: false }
  const MAP = { KeyW: 'f', ArrowUp: 'f', KeyS: 'b', ArrowDown: 'b', KeyA: 'l', ArrowLeft: 'l', KeyD: 'r', ArrowRight: 'r', ShiftLeft: 'run', ShiftRight: 'run' }
  addEventListener('keydown', e => { if (MAP[e.code]) { keys.add(MAP[e.code]); if (s.on) e.preventDefault() } })
  addEventListener('keyup', e => keys.delete(MAP[e.code]))
  addEventListener('blur', () => keys.clear())

  const P = new Map()                                            // 按在画面上的手指 / 鼠标
  el.addEventListener('pointerdown', e => { if (!s.on) return; P.set(e.pointerId, [e.clientX, e.clientY]); el.setPointerCapture(e.pointerId) })
  el.addEventListener('pointermove', e => {
    const q = P.get(e.pointerId)
    if (!q) return
    const others = [...P.entries()].filter(([i]) => i !== e.pointerId)
    if (others.length) {                                         // 两指捏合：拉宽视野
      const o = others[0][1], a = Math.hypot(q[0] - o[0], q[1] - o[1]), b = Math.hypot(e.clientX - o[0], e.clientY - o[1])
      s.zoom += (a - b) * .12
    } else { s.lookX += e.clientX - q[0]; s.lookY += e.clientY - q[1] }
    q[0] = e.clientX; q[1] = e.clientY
  })
  const up = e => P.delete(e.pointerId)
  el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up)
  el.addEventListener('wheel', e => { if (s.on) { e.preventDefault(); s.zoom += Math.sign(e.deltaY) * 4 } }, { passive: false })

  let id = null
  const knob = stick.firstElementChild
  const drag = e => {
    const r = stick.getBoundingClientRect(), R = r.width / 2
    let x = (e.clientX - r.left - R) / R, y = (e.clientY - r.top - R) / R
    const n = Math.hypot(x, y)
    if (n > 1) { x /= n; y /= n }
    s.x = x; s.y = y; s.run = n > 1.5
    knob.style.transform = `translate(${x * R * .6}px,${y * R * .6}px)`
  }
  stick.addEventListener('pointerdown', e => { id = e.pointerId; stick.setPointerCapture(id); drag(e); e.preventDefault() })
  stick.addEventListener('pointermove', e => { if (e.pointerId === id) drag(e) })
  const off = e => { if (e.pointerId === id) { id = null; s.x = s.y = 0; s.run = false; knob.style.transform = '' } }
  stick.addEventListener('pointerup', off); stick.addEventListener('pointercancel', off)

  s.move = () => {
    let x = s.x + (keys.has('r') ? 1 : 0) - (keys.has('l') ? 1 : 0), y = -s.y + (keys.has('f') ? 1 : 0) - (keys.has('b') ? 1 : 0)
    const n = Math.hypot(x, y)
    if (n > 1) { x /= n; y /= n }
    return [x, y, s.run || keys.has('run')]
  }
  return s
}
