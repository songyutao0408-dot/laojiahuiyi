// 声音：背景音乐放文件；压水、拉灯、电视沙沙这些小声音现场合成
import bgm from '../../assets/audio/bgm.mp3?url'

export function makeSound(where) {
  let ac, out, noise
  const S = {}
  const wake = () => {
    if (!ac) {
      const C = window.AudioContext || window.webkitAudioContext
      if (!C) return
      ac = new C()
      out = ac.createGain(); out.gain.value = .8; out.connect(ac.destination)
      noise = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate)
      const d = noise.getChannelData(0)
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
    }
    if (ac.state === 'suspended' && !document.hidden) ac.resume().catch(() => {})
  }
  for (const e of ['pointerdown', 'pointerup', 'keydown', 'touchend']) addEventListener(e, wake, { passive: true })

  // 离得远就小，偏哪边就从哪边响
  const ear = at => {
    const g = ac.createGain(), p = ac.createStereoPanner ? ac.createStereoPanner() : ac.createGain()
    if (at) { const { far, side } = where(at); g.gain.value = 1 / (1 + (far / 1.6) ** 2); if (p.pan) p.pan.value = side * .7 }
    g.connect(p); p.connect(out)
    return g
  }
  const env = (g, t, a, peak, d) => { g.gain.setValueAtTime(1e-4, t); g.gain.exponentialRampToValueAtTime(peak, t + a); g.gain.exponentialRampToValueAtTime(1e-4, t + a + d) }
  function hush(at, { delay = 0, a = .02, d = .2, vol = .3, type = 'bandpass', f0 = 1000, f1 = f0, q = 1 }) {      // 一阵风、水、沙沙
    if (!ac || ac.state !== 'running') return
    const t = ac.currentTime + delay, n = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain()
    n.buffer = noise; n.loop = true
    f.type = type; f.Q.value = q
    f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(f1, t + a + d)
    env(g, t, a, vol, d)
    n.connect(f); f.connect(g); g.connect(ear(at))
    n.start(t, Math.random()); n.stop(t + a + d + .05)
  }
  function tone(at, { delay = 0, a = .004, d = .1, vol = .2, type = 'sine', f0 = 200, f1 = f0, band = 0, q = 4 }) {
    if (!ac || ac.state !== 'running') return
    const t = ac.currentTime + delay, o = ac.createOscillator(), g = ac.createGain()
    o.type = type
    o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + a + d)
    env(g, t, a, vol, d)
    if (band) { const f = ac.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = band; f.Q.value = q; o.connect(f); f.connect(g) } else o.connect(g)
    g.connect(ear(at))
    o.start(t); o.stop(t + a + d + .05)
  }
  Object.assign(S, {
    creak(at, down) {                                              // 铁压杆吱呀一声
      const f = down ? 310 : 420
      tone(at, { a: .05, d: .28, vol: .05, type: 'sawtooth', f0: f, f1: f * (down ? 1.35 : .8), band: 1500, q: 5 })
      tone(at, { delay: .03, a: .05, d: .22, vol: .035, type: 'sawtooth', f0: f * 1.51, f1: f * 1.9, band: 2300, q: 6 })
      hush(at, { a: .03, d: .15, vol: .05, f0: 500, f1: 260, q: 1.5 })
    },
    water(at, k = 1) {
      hush(at, { a: .10, d: .62, vol: .22 * k, f0: 900, f1: 520, q: .8 })
      hush(at, { a: .06, d: .5, vol: .10 * k, f0: 2600, f1: 1700, q: .7 })
      for (let i = 0; i < 9; i++) { const f = 420 + Math.random() * 900; tone(at, { delay: .08 + Math.random() * .6, a: .006, d: .05, vol: .05 * k, f0: f, f1: f * 1.6 }) }
    },
    click(at) { hush(at, { a: .001, d: .018, vol: .5, f0: 2600, q: 1.4 }); hush(at, { delay: .045, a: .001, d: .026, vol: .35, f0: 1500, q: 1.6 }); tone(at, { d: .04, vol: .10, f0: 240, f1: 130 }) },
    snap(at) { hush(at, { a: .001, d: .03, vol: .35, f0: 1800, q: 1.2 }); hush(at, { delay: .03, a: .03, d: .35, vol: .12, type: 'highpass', f0: 2600 }) },
    rustle(at, vol = .2) { for (let i = 0; i < 4; i++) hush(at, { delay: i * .06 + Math.random() * .04, a: .02, d: .12, vol: vol * (.6 + Math.random() * .6), type: 'highpass', f0: 2200 + Math.random() * 1500 }) },
    knock(at) { tone(at, { d: .07, vol: .3, type: 'triangle', f0: 330, f1: 190 }); hush(at, { a: .001, d: .03, vol: .25, f0: 1300, q: 2 }) },
    thud(at) { tone(at, { d: .05, vol: .16, f0: 210 + Math.random() * 80, f1: 110 }); hush(at, { a: .001, d: .025, vol: .10, f0: 900 }) },
    pocket() { tone(null, { d: .08, vol: .05, f0: 520, f1: 780 }); hush(null, { a: .02, d: .10, vol: .05, f0: 1600 }) },
    push(at) { hush(at, { a: .10, d: .38, vol: .34, f0: 420, f1: 760, q: .7 }); tone(at, { delay: .42, d: .06, vol: .22, type: 'triangle', f0: 150, f1: 90 }) },          // 呼——嗒
    draw(at) { hush(at, { a: .16, d: .42, vol: .18, f0: 600, f1: 300, q: .7 }); hush(at, { delay: .5, a: .002, d: .03, vol: .22, f0: 700, q: 2 }) },
    scrub(at) { hush(at, { a: .10, d: .20, vol: .07, f0: 1700, f1: 1100, q: .9 }) },
    whoosh(at) { hush(at, { a: .22, d: .5, vol: .12, f0: 320, f1: 520, q: .8 }); tone(at, { delay: .1, a: .08, d: .25, vol: .02, type: 'sawtooth', f0: 210, f1: 260, band: 900, q: 6 }) },
    pant(at) { for (let i = 0; i < 9; i++) hush(at, { delay: i * .17, a: .03, d: .08, vol: .10 - i * .006, f0: i % 2 ? 1100 : 1500, q: 1.4 }) },
    tick(at, i) { hush(at, { a: .001, d: .012, vol: .10, f0: i ? 3200 : 2500, q: 3 }) },
    get on() { return ac?.state },
  })
  let snow
  S.snow = (at, v) => {                                            // 电视雪花：一直沙沙着，v 是多响
    if (!ac || ac.state !== 'running') return
    if (!snow) {
      if (v <= 0) return
      const n = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain()
      n.buffer = noise; n.loop = true; f.type = 'bandpass'; f.frequency.value = 3600; f.Q.value = .35; g.gain.value = 0
      n.connect(f); f.connect(g); g.connect(out); n.start()
      snow = g
    }
    const { far } = where(at)
    snow.gain.setTargetAtTime(v * .16 / (1 + (far / 1.6) ** 2), ac.currentTime, .06)
  }

  // ------------------------------------------------------------ 背景音乐：默认开，关了会记住
  const KEY = '老家院子_音乐'
  const read = () => { try { return localStorage.getItem(KEY) } catch { return null } }
  const m = { el: null, on: read() !== '关' }
  function make() {
    m.el = new Audio(bgm)
    m.el.loop = true; m.el.preload = 'auto'; m.el.volume = .55
  }
  m.play = async () => { m.el || make(); wake(); await m.el.play() }
  m.set = v => {
    m.on = v
    try { localStorage.setItem(KEY, v ? '开' : '关') } catch { /* 存不了就算了 */ }
    if (v) m.play().catch(() => {}); else m.el?.pause()
    m.onchange?.(v)
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { m.el?.pause(); ac?.suspend() } else { if (m.on && m.started) m.play().catch(() => {}); ac?.resume().catch(() => {}) }
  })
  S.music = m
  return S
}
