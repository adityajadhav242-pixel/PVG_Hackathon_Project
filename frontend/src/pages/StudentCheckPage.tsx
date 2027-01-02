import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, jsonBody } from '../lib/api'
import type { FieldName, FieldStatus, Scholarship } from '../lib/types'
import { StatusTag } from '../components/StatusTag'
import { toMono16kWav } from '../lib/audio'

type CheckResult = {
  message_match: boolean | null
  fields: Record<FieldName, {
    provided: string | number | null
    office: string | number | null
    message?: string | number | null
    status: FieldStatus
    origin?: string
  }>
  path?: string[]
}
type Extraction = {
  transcript: string
  language: string
  scholarship_code: string
  fee: number | null
  deadline: string | null
  office: { version: number; fee: number; deadline: string } | null
  status: Record<FieldName, FieldStatus>
  warning?: string
}

export function StudentCheckPage() {
  const [scholarship, setScholarship] = useState('')
  const [fee, setFee] = useState('')
  const [deadline, setDeadline] = useState('')
  const [messageId, setMessageId] = useState('')
  const [lastResult, setLastResult] = useState<CheckResult | null>(null)
  const [pastedText, setPastedText] = useState('')
  const [extraction, setExtraction] = useState<Extraction | null>(null)
  const [recording, setRecording] = useState(false)
  const [processingAudio, setProcessingAudio] = useState(false)
  const recorder = useRef<MediaRecorder | null>(null)
  const recordingStream = useRef<MediaStream | null>(null)
  const recordingChunks = useRef<Blob[]>([])
  const recordingTimer = useRef<number | null>(null)
  const scholarships = useQuery({ queryKey: ['scholarships'], queryFn: () => api<Scholarship[]>('/api/scholarships') })
  const aiStatus = useQuery({
    queryKey: ['ai-status'],
    queryFn: () => api<{ available: boolean; reason: string | null }>('/api/ai/status'),
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
  })
  const check = useMutation({
    mutationFn: () => {
      const body: Record<string, string | number> = { scholarship_code: scholarship }
      if (fee !== '') body.fee = Number(fee)
      if (deadline) body.deadline = deadline
      if (messageId.trim()) body.message_id = messageId.trim()
      return api<CheckResult>('/api/check', { method: 'POST', body: jsonBody(body) })
    },
    onSuccess: setLastResult,
    onError: (error) => toast.error(error.message),
  })
  const report = useMutation({
    mutationFn: () => {
      const fields = (['fee', 'deadline'] as const).filter((field) => {
        const status = lastResult?.fields[field].status
        return status === 'incorrect' || status === 'unknown'
      })
      if (!messageId.trim() || fields.length === 0) {
        throw new Error('Enter a message ID and check it before reporting.')
      }
      return api('/api/reports', {
        method: 'POST',
        body: jsonBody({ message_id: messageId.trim(), fields, comment: '' }),
      })
    },
    onSuccess: () => toast.success('Report sent to the college office.'),
    onError: (error) => toast.error(error.message),
  })
  const extractText = useMutation({
    mutationFn: () => api<Extraction>('/api/ai/extract', {
      method: 'POST',
      body: jsonBody({ text: pastedText }),
    }),
    onSuccess: setExtraction,
    onError: (error) => toast.error(error.message),
  })
  const extractVoice = useMutation({
    mutationFn: async (audio: Blob) => {
      const form = new FormData()
      form.append('file', audio, 'voice.wav')
      return api<Extraction>('/api/ai/voice', { method: 'POST', body: form })
    },
    onSuccess: setExtraction,
    onError: (error) => toast.error(error.message),
  })

  useEffect(() => () => {
    if (recordingTimer.current !== null) window.clearTimeout(recordingTimer.current)
    if (recorder.current?.state === 'recording') {
      recorder.current.onstop = null
      recorder.current.stop()
    }
    recordingStream.current?.getTracks().forEach((track) => track.stop())
  }, [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLastResult(null)
    check.mutate()
  }

  async function toggleRecording() {
    if (recording) {
      if (recordingTimer.current !== null) window.clearTimeout(recordingTimer.current)
      recorder.current?.stop()
      return
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      toast.error('This browser does not support microphone recording.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const activeRecorder = new MediaRecorder(stream)
      recordingStream.current = stream
      recorder.current = activeRecorder
      recordingChunks.current = []
      activeRecorder.ondataavailable = (event) => {
        if (event.data.size) recordingChunks.current.push(event.data)
      }
      activeRecorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop())
        recordingStream.current = null
        recordingTimer.current = null
        setRecording(false)
        setProcessingAudio(true)
        const recordingBlob = new Blob(recordingChunks.current, { type: activeRecorder.mimeType })
        void toMono16kWav(recordingBlob)
          .then((audio) => extractVoice.mutate(audio))
          .catch((error: unknown) => toast.error(error instanceof Error ? error.message : 'Could not process the recording.'))
          .finally(() => setProcessingAudio(false))
      }
      activeRecorder.start()
      setRecording(true)
      recordingTimer.current = window.setTimeout(() => activeRecorder.stop(), 30000)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Microphone access was not available.')
    }
  }

  function applyExtraction() {
    if (!extraction) return
    setScholarship(extraction.scholarship_code)
    setFee(extraction.fee === null ? '' : String(extraction.fee))
    setDeadline(extraction.deadline ?? '')
    setLastResult(null)
    if (!scholarships.data?.some((item) => item.code === extraction.scholarship_code)) {
      toast.error('Choose the matching scholarship before running the offline check.')
    }
  }

  return (
    <>
      <div className="page-heading"><div><h1>Check a scholarship message</h1><p>Compare the details in a message with the current college office record.</p></div></div>
      <div className="grid grid-two">
        <section className="panel">
          <h2>Message details</h2>
          <form className="form-grid" onSubmit={submit}>
            <div className="field">
              <label htmlFor="check-scholarship">Scholarship</label>
              <select id="check-scholarship" required value={scholarship} onChange={(event) => setScholarship(event.target.value)}>
                <option value="">Choose a scholarship</option>
                {scholarships.data?.map((item) => <option key={item.id} value={item.code}>{item.code} · {item.name}</option>)}
              </select>
            </div>
            <div className="field"><label htmlFor="check-fee">Fee (leave blank if missing)</label><input id="check-fee" type="number" min="0" step="1" value={fee} onChange={(event) => setFee(event.target.value)} /></div>
            <div className="field"><label htmlFor="check-deadline">Deadline (leave blank if missing)</label><input id="check-deadline" type="date" value={deadline} onChange={(event) => setDeadline(event.target.value)} /></div>
            <div className="field"><label htmlFor="check-message-id">Message ID (optional)</label><input id="check-message-id" value={messageId} onChange={(event) => setMessageId(event.target.value)} placeholder="M3" /></div>
            <button type="submit" className="button" disabled={check.isPending || !scholarship}>{check.isPending ? 'Checking…' : 'Check message'}</button>
          </form>
        </section>
        <section className="panel">
          <h2>How checking works</h2>
          <ul className="plain-list">
            <li>Correct, incorrect, and unknown are computed from the current office record.</li>
            <li>When you provide a message ID and matching values, you can see where a field changed.</li>
            <li>Checking never adds or edits a message.</li>
            <li>The core checker works without an internet connection.</li>
          </ul>
        </section>
      </div>
      <section className="panel ai-extraction" style={{ marginTop: 16 }}>
        <div className="page-heading">
          <div><h2>Voice or pasted text</h2><p>AI extracts candidate details; the offline checker decides correctness.</p></div>
          <button className="button button-secondary" type="button" disabled={(!aiStatus.data?.available && !recording) || extractVoice.isPending || processingAudio} onClick={() => void toggleRecording()}>
            {recording ? 'Stop recording' : extractVoice.isPending || processingAudio ? 'Transcribing…' : 'Record voice'}
          </button>
        </div>
        {!aiStatus.data?.available && (
          <p className="assistant-unavailable">
            {aiStatus.data?.reason ??
              (aiStatus.isError ? aiStatus.error.message : 'Checking AI availability…')}
          </p>
        )}
        <div className="field">
          <label htmlFor="pasted-message">Paste message text</label>
          <textarea id="pasted-message" value={pastedText} maxLength={10000} onChange={(event) => setPastedText(event.target.value)} placeholder="Paste the scholarship message here." />
        </div>
        <button className="button button-secondary" type="button" disabled={!aiStatus.data?.available || !pastedText.trim() || extractText.isPending} onClick={() => extractText.mutate()}>
          {extractText.isPending ? 'Extracting…' : 'Extract pasted text'}
        </button>
        {extraction && (
          <div className="extraction-result">
            <h3>Extracted details {extraction.language ? `· ${extraction.language}` : ''}</h3>
            {extraction.transcript && <p>{extraction.transcript}</p>}
            {extraction.warning && <p className="error-text">{extraction.warning}</p>}
            <div className="result-columns">
              {(['fee', 'deadline'] as const).map((field) => (
                <article className="result-field" key={field}>
                  <h3>{field === 'fee' ? 'Fee' : 'Deadline'}</h3>
                  <StatusTag status={extraction.status[field]} />
                  <p><strong>Extracted:</strong> {extraction[field] ?? 'Not found'}</p>
                  <p><strong>Office:</strong> {extraction.office?.[field] ?? 'Not recorded'}</p>
                </article>
              ))}
            </div>
            <button className="button" type="button" onClick={applyExtraction}>Use these details in the checker</button>
          </div>
        )}
      </section>
      {lastResult && (
        <section className="panel result-card" style={{ marginTop: 16 }}>
          <div className="page-heading">
            <div>
              <h2>Check result</h2>
              <p>{lastResult.message_match === true ? `Values match ${messageId}.` : lastResult.message_match === false ? 'Entered values differ from that message; comparison below uses the office record.' : 'Compared with the office record.'}</p>
            </div>
            {messageId && (
              <button
                type="button"
                className="button button-secondary"
                disabled={report.isPending || !Object.values(lastResult.fields).some((field) => field.status === 'incorrect' || field.status === 'unknown')}
                onClick={() => report.mutate()}
              >
                {report.isPending ? 'Sending…' : 'Report a wrong message'}
              </button>
            )}
          </div>
          <div className="result-columns">
            {(['fee', 'deadline'] as const).map((field) => {
              const details = lastResult.fields[field]
              return (
                <article className="result-field" key={field}>
                  <h3>{field === 'fee' ? 'Fee' : 'Deadline'}</h3>
                  <StatusTag status={details.status} />
                  <p><strong>Message says:</strong> {lastResult.message_match === true ? details.message ?? 'Unknown' : details.provided ?? 'Unknown'}</p>
                  <p><strong>Office says:</strong> {details.office ?? 'Not recorded'}</p>
                  {details.origin && <p><strong>Last changed by:</strong> {details.origin}</p>}
                </article>
              )
            })}
          </div>
          {lastResult.path?.length ? <p className="muted" style={{ marginTop: 12 }}><strong>Path:</strong> {lastResult.path.join(' → ')}</p> : null}
        </section>
      )}
    </>
  )
}
