import { mkdirSync, existsSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// Original, locally synthesized instrumental loops. No remote audio or copyrighted recordings.
const directory = new URL('../public/audio/', import.meta.url)
mkdirSync(directory, { recursive: true })
const rate = 22050,
  seconds = 32,
  frames = rate * seconds
const chords = [
  [
    [130.81, 164.81, 196],
    [110, 130.81, 164.81],
    [87.31, 110, 130.81],
    [98, 123.47, 146.83],
  ],
  [
    [146.83, 174.61, 220],
    [130.81, 164.81, 196],
    [116.54, 146.83, 174.61],
    [110, 138.59, 164.81],
  ],
  [
    [164.81, 196, 246.94],
    [146.83, 185, 220],
    [130.81, 164.81, 196],
    [123.47, 155.56, 185],
  ],
]
for (let clip = 0; clip < chords.length; clip++) {
  const path = new URL(`demo-${clip + 1}.wav`, directory)
  if (existsSync(path)) continue
  const buffer = Buffer.alloc(44 + frames * 2)
  buffer.write('RIFF')
  buffer.writeUInt32LE(36 + frames * 2, 4)
  buffer.write('WAVEfmt ', 8)
  buffer.writeUInt32LE(16, 16)
  buffer.writeUInt16LE(1, 20)
  buffer.writeUInt16LE(1, 22)
  buffer.writeUInt32LE(rate, 24)
  buffer.writeUInt32LE(rate * 2, 28)
  buffer.writeUInt16LE(2, 32)
  buffer.writeUInt16LE(16, 34)
  buffer.write('data', 36)
  buffer.writeUInt32LE(frames * 2, 40)
  for (let i = 0; i < frames; i++) {
    const t = i / rate,
      beat = t % 0.5,
      chord = chords[clip][Math.floor(t / 4) % 4]
    const envelope = Math.sin(Math.PI * Math.min(1, beat / 0.02)) * Math.exp(-beat * 5)
    const note = chord[Math.floor(t * 2) % 3] * (Math.floor(t * 2) % 5 === 0 ? 4 : 2)
    const keys = chord.reduce(
      (sum, f) =>
        sum + Math.sin(2 * Math.PI * f * t) * 0.035 + Math.sin(2 * Math.PI * f * 2 * t) * 0.01,
      0,
    )
    const melody =
      (Math.sin(2 * Math.PI * note * t) + Math.sin(2 * Math.PI * note * 2 * t) * 0.25) *
      envelope *
      0.1
    const bass = Math.sin(((2 * Math.PI * chord[0]) / 2) * t) * 0.06
    const pulse = Math.sin(2 * Math.PI * 55 * t) * Math.exp(-(t % 1) * 30) * 0.055
    const fade = Math.min(1, t / 0.8, (seconds - t) / 1.2)
    buffer.writeInt16LE(
      Math.round(Math.max(-1, Math.min(1, (keys + melody + bass + pulse) * fade)) * 32767),
      44 + i * 2,
    )
  }
  writeFileSync(path, buffer)
  console.log(`Created original demo audio: ${fileURLToPath(path)}`)
}
