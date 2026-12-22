#!/usr/bin/env node
// Record a working HTML interface frame by frame, and write down when each action happens.
//
//   node record.mjs page.html silent.mp4 --seconds 8
//   node record.mjs page.html silent.mp4 --loop
//
// Writes silent.mp4 and silent.cues.json. The page reports its own actions by calling window.cue?.('click').
// Time is faked: timers, requestAnimationFrame, performance.now and every CSS or WAAPI animation move by exactly
// one frame between screenshots, so a slow computer gives the same film as a fast one.
import { spawn } from 'node:child_process'
import { existsSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { resolve, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'

const HELP = `node record.mjs <page.html | http://localhost…> <out.mp4> (--seconds N | --loop)
  --seconds N    film length for a page that plays once
  --loop         film one whole loop. The page calls window.cue('loop') where each loop starts
  --width 1600 --height 1200 --fps 60
  --scale 2      capture at this pixel density, then scale down for clean edges
  --crf 16       lower is larger and cleaner
  --query a=1    query string added to the page address
  --skip 0       seconds to play before filming (with --seconds)
  --max 60       stop with an error if a loop is longer than this`

const fail = m => { console.error(m); process.exit(1) }
let args
try {
  args = parseArgs({
    allowPositionals: true,
    options: {
      seconds: { type: 'string' }, loop: { type: 'boolean' }, width: { type: 'string', default: '1600' },
      height: { type: 'string', default: '1200' }, fps: { type: 'string', default: '60' }, scale: { type: 'string', default: '2' },
      crf: { type: 'string', default: '16' }, query: { type: 'string', default: '' }, skip: { type: 'string', default: '0' },
      max: { type: 'string', default: '60' }, help: { type: 'boolean', short: 'h' },
    },
  })
} catch (e) { fail(e.message + '\n\n' + HELP) }
const { values: o, positionals: [page, out] } = args
if (o.help) { console.log(HELP); process.exit(0) }
if (!page || !out || !out.endsWith('.mp4') || !o.seconds === !o.loop) fail(HELP)
if (existsSync(out)) fail(`${out} exists. Choose a new name.`)
const [width, height, fps, scale, crf, skip, max] = ['width', 'height', 'fps', 'scale', 'crf', 'skip', 'max'].map(k => Number(o[k]))
const seconds = Number(o.seconds || 0)
if (![width, height, fps, scale, crf, skip, max, seconds].every(Number.isFinite) || width % 2 || height % 2 || fps <= 0 || scale <= 0 || (!o.loop && seconds * fps < 1))
  fail('Use even sizes and positive numbers.')

const isUrl = /^https?:\/\//.test(page)
if (!isUrl && !existsSync(page)) fail(`No such page: ${page}`)
const url = new URL(isUrl ? page : pathToFileURL(resolve(page)))
for (const [k, v] of new URLSearchParams(o.query)) url.searchParams.set(k, v)

// Playwright may be installed beside the user's project or beside this skill.
let chromium
for (const base of [join(process.cwd(), 'x.js'), import.meta.url]) {
  try { ({ chromium } = createRequire(base)('playwright')); break } catch (e) { if (e.code !== 'MODULE_NOT_FOUND') throw e }
}
if (!chromium) fail('Playwright is missing. Run: npm install playwright@1.63.0 && npx playwright install chromium')

const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {})
const DT = 1000 / fps, errors = []
let ffmpeg, done = false
try {
  const p = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale })
  p.on('pageerror', e => errors.push(e.message))
  await p.addInitScript(() => {
    const list = []
    window.cue = (type, options = {}) => { list.push({ type, at: performance.now(), ...options }) }
    window.__rec = {
      now: () => performance.now(),
      cues: () => list.slice(),
      loops: () => list.filter(c => c.type === 'loop').map(c => c.at),
      // Hold every animation still, then move it by one frame. A new one is held at its first frame.
      advance(dt) {
        for (const a of document.getAnimations()) {
          if (!a.__held) { a.__held = true; a.pause(); a.currentTime = 0; continue }
          const end = Number(a.effect?.getComputedTiming().endTime ?? 0), t = Number(a.currentTime ?? 0) + dt
          if (t >= end) a.finish(); else a.currentTime = t
        }
      },
    }
  })
  await p.clock.install({ time: 0 })
  await p.clock.pauseAt(1000)
  await p.goto(url.href)
  await p.evaluate(() => document.fonts.ready.then(() => true))
  const tick = async () => { await p.clock.runFor(DT); await p.evaluate(dt => window.__rec.advance(dt), DT) }
  const loops = () => p.evaluate(() => window.__rec.loops())

  // A loop is filmed from its second pass, when everything left over from page load has settled.
  if (o.loop) {
    for (let n = 0; (await loops()).length < 2; n++) {
      await tick()
      if (n > max * 2 * fps) throw new Error(`No second loop within ${max * 2} s. Does the page call window.cue('loop')?`)
    }
  } else for (let n = 0; n < Math.round(skip * fps); n++) await tick()

  const start = o.loop ? (await loops())[1] : await p.evaluate(() => window.__rec.now())
  ffmpeg = spawn('ffmpeg', ['-v', 'error', '-n', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
    '-vf', `scale=${width}:${height}:flags=lanczos:out_color_matrix=bt709,format=yuv420p`, '-c:v', 'libx264', '-preset', 'slow', '-crf', String(crf),
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] })
  const closed = new Promise((ok, no) => { ffmpeg.on('close', c => c ? no(new Error('FFmpeg could not write the film')) : ok()); ffmpeg.on('error', no) })
  closed.catch(() => {}); ffmpeg.stdin.on('error', () => {})

  let frames = 0
  const total = Math.round(seconds * fps)
  for (;;) {
    const png = await p.screenshot({ type: 'png', timeout: 120000 })
    if (!ffmpeg.stdin.write(png)) await Promise.race([new Promise(r => ffmpeg.stdin.once('drain', r)), closed])
    frames++
    await tick()
    if (o.loop ? (await loops()).length >= 3 : frames >= total) break
    if (frames > max * fps) throw new Error(`The loop is longer than ${max} s. Raise --max or shorten it.`)
    if (frames % (fps * 2) === 0) console.log(`${(frames / fps).toFixed(0)} s filmed`)
  }
  ffmpeg.stdin.end(); await closed

  const length = frames / fps
  const cues = (await p.evaluate(() => window.__rec.cues())).filter(c => c.type !== 'loop')
    .map(({ at, ...c }) => ({ time: Math.round(at - start) / 1000, ...c })).filter(c => c.time >= 0 && c.time < length)
  const sheet = out.replace(/\.mp4$/, '.cues.json')
  writeFileSync(sheet, JSON.stringify({ seconds: length, fps, frames, loop: !!o.loop, cues }, null, 1) + '\n')
  done = true
  console.log(`${frames} frames · ${length.toFixed(3)} s · ${cues.length} cues · ${out} · ${sheet}`)
  if (!cues.length) console.log("No cues. Call window.cue?.('click') in the page where each action happens.")
} catch (e) { console.error(e.message) } finally {
  if (!done && ffmpeg) { ffmpeg.kill(); await new Promise(r => ffmpeg.exitCode === null && ffmpeg.signalCode === null ? ffmpeg.on('close', r) : r()); rmSync(out, { force: true }) }
  await browser.close()
}
if (errors.length) console.error('The page threw errors:\n' + [...new Set(errors)].join('\n'))
process.exit(done && !errors.length ? 0 : 1)
