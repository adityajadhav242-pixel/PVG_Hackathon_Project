const TARGET_SAMPLE_RATE = 16000

function writeText(view: DataView, offset: number, value: string) {
  for (let index = 0; index < value.length; index += 1) {
    view.setUint8(offset + index, value.charCodeAt(index))
  }
}

export async function toMono16kWav(recording: Blob): Promise<Blob> {
  const context = new AudioContext()
  try {
    const decoded = await context.decodeAudioData(await recording.arrayBuffer())
    const frameCount = Math.ceil(decoded.length * TARGET_SAMPLE_RATE / decoded.sampleRate)
    const mono = new Float32Array(frameCount)
    for (let channel = 0; channel < decoded.numberOfChannels; channel += 1) {
      const channelData = decoded.getChannelData(channel)
      for (let frame = 0; frame < frameCount; frame += 1) {
        const sourcePosition = Math.min(
          frame * decoded.sampleRate / TARGET_SAMPLE_RATE,
          channelData.length - 1,
        )
        const lower = Math.floor(sourcePosition)
        const upper = Math.min(lower + 1, channelData.length - 1)
        const fraction = sourcePosition - lower
        mono[frame] += ((channelData[lower] ?? 0) * (1 - fraction) + (channelData[upper] ?? 0) * fraction)
          / decoded.numberOfChannels
      }
    }

    const bytes = new ArrayBuffer(44 + frameCount * 2)
    const view = new DataView(bytes)
    writeText(view, 0, 'RIFF')
    view.setUint32(4, 36 + frameCount * 2, true)
    writeText(view, 8, 'WAVE')
    writeText(view, 12, 'fmt ')
    view.setUint32(16, 16, true)
    view.setUint16(20, 1, true)
    view.setUint16(22, 1, true)
    view.setUint32(24, TARGET_SAMPLE_RATE, true)
    view.setUint32(28, TARGET_SAMPLE_RATE * 2, true)
    view.setUint16(32, 2, true)
    view.setUint16(34, 16, true)
    writeText(view, 36, 'data')
    view.setUint32(40, frameCount * 2, true)
    for (let frame = 0; frame < frameCount; frame += 1) {
      const sample = Math.max(-1, Math.min(1, mono[frame] ?? 0))
      view.setInt16(44 + frame * 2, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true)
    }
    return new Blob([bytes], { type: 'audio/wav' })
  } finally {
    await context.close()
  }
}
