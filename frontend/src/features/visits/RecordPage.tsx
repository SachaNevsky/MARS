import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ApiError } from '@/shared/api/client'
import { useCreateVisit } from '@/features/visits/api'
import {
  useCreateAnalysis,
  useCreateAnalysisForVisit,
} from '@/features/analyses/api'
import {
  actionName,
  DEFAULT_ACTION,
  FUNCTIONAL_ACTIONS,
  ROM_ACTIONS,
} from '@/features/visits/actions'
import { InstructionsPanel } from '@/features/visits/instructions'
import { Button } from '@/shared/components/ui/Button'
import { KeepVideoToggle } from '@/shared/components/ui/KeepVideoToggle'
import {
  IconBack,
  IconRecord,
  IconRedo,
  IconRun,
  IconStop,
  IconSwitchCamera,
  IconUpload,
} from '@/shared/components/ui/icons'

const HANDS = [
  { value: 'left', label: 'Left' },
  { value: 'right', label: 'Right' },
]

// Pick the best container the browser can actually record.
function pickMimeType(): string | undefined {
  const candidates = [
    'video/mp4;codecs=h264',
    'video/mp4',
    'video/webm;codecs=vp9',
    'video/webm;codecs=vp8',
    'video/webm',
  ]
  return candidates.find((t) => MediaRecorder.isTypeSupported(t))
}

// MediaRecorder writes the WebM Duration field before the length is known and
// leaves it at 0, so browsers refuse to play the blob back. The field already
// exists at the right size, so overwrite the float in place with the real
// duration. EBML: Duration is ID 0x4489, a size byte, then a 4- or 8-byte
// big-endian float in timecode-scale units (1ms by default).
async function setWebmDuration(blob: Blob, durationMs: number): Promise<Blob> {
  const buf = new Uint8Array(await blob.arrayBuffer())

  const limit = Math.min(buf.length - 4, 4096)
  for (let i = 0; i < limit; i++) {
    if (buf[i] !== 0x44 || buf[i + 1] !== 0x89) continue

    const sizeByte = buf[i + 2]
    const len = sizeByte === 0x88 ? 8 : sizeByte === 0x84 ? 4 : 0
    if (len === 0) continue

    const view = new DataView(buf.buffer, i + 3, len)
    if (len === 8) view.setFloat64(0, durationMs, false)
    else view.setFloat32(0, durationMs, false)
    return new Blob([buf], { type: blob.type })
  }
  // Field not found: return unchanged rather than corrupt the file.
  return blob
}

type Source = 'recording' | 'upload'

export function RecordPage() {
  const { patientId } = useParams()
  const [params] = useSearchParams()
  const visitId = params.get('visitId')
  if (!patientId) return <p>Missing patient id.</p>
  return <Recorder patientId={patientId} visitId={visitId} />
}

function Recorder({
  patientId,
  visitId,
}: {
  patientId: string
  visitId: string | null
}) {
  const navigate = useNavigate()

  // Form state
  const [action, setAction] = useState(DEFAULT_ACTION)
  const [hand, setHand] = useState('right')
  const [keepVideo, setKeepVideo] = useState(false)
  const [showOverlay, setShowOverlay] = useState(true)

  // Camera state
  const videoRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const recordStartRef = useRef<number>(0)
  const [durationMs, setDurationMs] = useState<number | null>(null)

  const [devices, setDevices] = useState<MediaDeviceInfo[]>([])
  const [deviceId, setDeviceId] = useState<string | null>(null)
  const [facingMode, setFacingMode] = useState<'user' | 'environment'>(
    'environment',
  )
  const [isMobile] = useState(() =>
    /Android|iPhone|iPad|iPod/i.test(navigator.userAgent),
  )

  const [recording, setRecording] = useState(false)
  const [recorded, setRecorded] = useState<Blob | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [camError, setCamError] = useState<string | null>(null)

  // Uploaded file (an alternative to recording).
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [uploaded, setUploaded] = useState<File | null>(null)

  // Which source the single Run button will submit. Recording wins by
  // default; the choice only appears when both exist.
  const [source, setSource] = useState<Source>('recording')
  const activeSource: Source = recorded
    ? uploaded
      ? source
      : 'recording'
    : 'upload'
  const canRun = recorded !== null || uploaded !== null

  // Upload hooks: existing visit vs new (draft) visit.
  const createVisit = useCreateVisit(patientId)
  const createForNewVisit = useCreateAnalysisForVisit(patientId)
  const createForVisit = useCreateAnalysis(patientId, visitId ?? '')

  const pending =
    createVisit.isPending ||
    createForNewVisit.isPending ||
    createForVisit.isPending

  const uploadError =
    createForVisit.error instanceof ApiError
      ? createForVisit.error.message
      : createForNewVisit.error instanceof ApiError
        ? createForNewVisit.error.message
        : createVisit.isError ||
          createForVisit.isError ||
          createForNewVisit.isError
          ? 'Upload failed. Try again.'
          : null

  // --- Camera setup ---
  const stopStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    // Clear srcObject: it takes precedence over src, so a stale stream would
    // stop the preview blob from ever showing.
    if (videoRef.current) videoRef.current.srcObject = null
  }, [])

  const startCamera = useCallback(async () => {
    setCamError(null)
    stopStream()
    if (!navigator.mediaDevices?.getUserMedia) {
      setCamError(
        window.isSecureContext
          ? 'This browser does not support camera capture.'
          : 'The camera needs a secure connection. Open this page over ' +
          'HTTPS (or on localhost) and try again.',
      )
      return
    }
    try {
      const constraints: MediaStreamConstraints = {
        audio: false,
        video: isMobile
          ? { facingMode, frameRate: { ideal: 30 } }
          : deviceId
            ? { deviceId: { exact: deviceId }, frameRate: { ideal: 30 } }
            : { frameRate: { ideal: 30 } },
      }
      const stream = await navigator.mediaDevices.getUserMedia(constraints)
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play().catch(() => { })
      }
      // Populate the device list (labels only appear after permission).
      const all = await navigator.mediaDevices.enumerateDevices()
      setDevices(all.filter((d) => d.kind === 'videoinput'))
    } catch (err) {
      setCamError(
        err instanceof Error
          ? `Could not access the camera: ${err.message}`
          : 'Could not access the camera.',
      )
    }
  }, [deviceId, facingMode, isMobile, stopStream])

  useEffect(() => {
    if (!recorded) void startCamera()
    return stopStream
  }, [startCamera, stopStream, recorded])

  // --- Recording ---
  const startRecording = () => {
    const stream = streamRef.current
    if (!stream) return
    chunksRef.current = []
    const mimeType = pickMimeType()
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
    rec.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data)
    }
    rec.onstop = () => {
      const ms = performance.now() - recordStartRef.current
      setDurationMs(ms)
      const raw = new Blob(chunksRef.current, {
        type: mimeType ?? 'video/webm',
      })
      stopStream()

      if (raw.type.includes('webm')) {
        void setWebmDuration(raw, ms).then((fixed) => {
          setRecorded(fixed)
          setPreviewUrl(URL.createObjectURL(fixed))
        })
      } else {
        setRecorded(raw)
        setPreviewUrl(URL.createObjectURL(raw))
      }
      setSource('recording')
    }
    recorderRef.current = rec
    recordStartRef.current = performance.now()
    // Timeslice: emit chunks during recording, not only at stop.
    rec.start(100)
    setRecording(true)
  }

  const stopRecording = () => {
    recorderRef.current?.stop()
    setRecording(false)
  }

  const discard = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setRecorded(null)
    setPreviewUrl(null)
    setDurationMs(null)
  }

  // --- Submit ---
  const submit = (file: File, measuredMs: number | null) => {
    const data = {
      video: file,
      action,
      hand,
      keepVideo,
      durationMs: measuredMs ?? undefined,
    }

    if (visitId) {
      createForVisit.mutate(data, {
        onSuccess: () =>
          navigate(`/patients/${patientId}/visits/${visitId}`, {
            replace: true,
          }),
      })
      return
    }
    // No visit yet: create it, then the analysis, then go to the visit.
    createVisit.mutate(
      { date: new Date().toISOString().slice(0, 10), notes: '' },
      {
        onSuccess: (visit) =>
          createForNewVisit.mutate(
            { visitId: visit.id, data },
            {
              onSuccess: () =>
                navigate(`/patients/${patientId}/visits/${visit.id}`, {
                  replace: true,
                }),
            },
          ),
      },
    )
  }

  const runAnalysis = () => {
    if (activeSource === 'recording' && recorded) {
      const ext = recorded.type.includes('mp4') ? 'mp4' : 'webm'
      const file = new File([recorded], `recording.${ext}`, {
        type: recorded.type,
      })
      // Only recordings need a measured duration: uploaded files already
      // carry a valid timeline.
      submit(file, durationMs)
      return
    }
    if (uploaded) submit(uploaded, null)
  }

  const backTo = visitId
    ? `/patients/${patientId}/visits/${visitId}`
    : `/patients/${patientId}`

  const selectClass =
    'w-full rounded border border-gray-300 px-3 py-2.5 text-base sm:text-lg'
  const labelClass = 'flex flex-col gap-1 text-base sm:text-lg'

  return (
    <div className="space-y-4">
      <p>
        <Link
          to={backTo}
          className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
        >
          <IconBack />
          Back
        </Link>
      </p>

      <h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
        Add a video
      </h1>

      {/* Settings (2/3) and the upload alternative (1/3). */}
      <div className="flex flex-col gap-4 lg:flex-row">
        <div className="rounded-lg border border-gray-200 bg-white p-4 lg:w-2/3">
          {/* Stacked rows; from lg the label sits left of its control. */}
          <div className="flex flex-col gap-4">
            <label className="flex flex-col gap-1 text-base sm:text-lg lg:flex-row lg:items-center lg:gap-4">
              <span className="font-medium text-gray-700 lg:w-56 lg:shrink-0">
                Action
              </span>
              <select
                value={action}
                onChange={(e) => setAction(e.target.value)}
                className={selectClass}
              >
                <optgroup label="Functional tasks">
                  {FUNCTIONAL_ACTIONS.map((a) => (
                    <option key={a.value} value={a.value}>
                      [Func] {a.name}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Range of motion">
                  {ROM_ACTIONS.map((a) => (
                    <option key={a.value} value={a.value}>
                      [RoM] {a.name}
                    </option>
                  ))}
                </optgroup>
              </select>
            </label>

            <label className="flex flex-col gap-1 text-base sm:text-lg lg:flex-row lg:items-center lg:gap-4">
              <span className="font-medium text-gray-700 lg:w-56 lg:shrink-0">
                Hand
              </span>
              <select
                value={hand}
                onChange={(e) => setHand(e.target.value)}
                className={selectClass}
              >
                {HANDS.map((h) => (
                  <option key={h.value} value={h.value}>
                    {h.label}
                  </option>
                ))}
              </select>
            </label>

            <KeepVideoToggle
              value={keepVideo}
              onChange={setKeepVideo}
              className="lg:flex-row lg:items-center lg:gap-4"
              labelClassName="lg:w-56 lg:shrink-0"
            />
          </div>
        </div>

        <div className="flex flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4 lg:w-1/3">
          <span className="text-base font-medium text-gray-700 sm:text-lg">
            Use an existing file
          </span>
          <input
            ref={fileInputRef}
            type="file"
            accept="video/*"
            onChange={(e) => setUploaded(e.target.files?.[0] ?? null)}
            className="hidden"
          />
          <Button
            variant="secondary"
            icon={<IconUpload />}
            onClick={() => fileInputRef.current?.click()}
          >
            Upload a video
          </Button>
          <span className="truncate text-base text-gray-500">
            {uploaded?.name ?? 'No file selected'}
          </span>
        </div>
      </div>

      {/* Video, controls, and instructions. On mobile this is a single column
          with the instructions last; on large screens the instructions sit
          beside the video, pinned to the first grid row. */}
      <div className="flex flex-col gap-4 lg:grid lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          <div className="relative flex justify-center overflow-hidden rounded-lg bg-black">
            {recorded && previewUrl ? (
              <video
                key="preview"
                src={previewUrl}
                controls
                playsInline
                preload="metadata"
                className="block max-h-[45vh] w-full object-contain sm:max-h-[55vh]"
                onError={(e) =>
                  console.error('preview failed', e.currentTarget.error)
                }
              />
            ) : (
              <>
                <video
                  key="live"
                  ref={videoRef}
                  muted
                  playsInline
                  className="block max-h-[45vh] w-full object-contain sm:max-h-[55vh]"
                />
                {showOverlay && (
                  <div className="pointer-events-none absolute inset-0">
                    {/* Framing guide: keep the patient inside the box. */}
                    <div className="absolute inset-[10%] rounded-2xl border-2 border-dashed border-white/80" />

                    {/* What is being recorded, so it is visible in frame. */}
                    <div className="absolute inset-x-0 bottom-0 flex justify-center p-3">
                      <span className="rounded-md bg-white/75 px-3 py-1.5 text-base font-bold text-black sm:text-lg">
                        {hand.toUpperCase()} - {actionName(action)}
                      </span>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>

          {/* Camera choice sits with the view it controls. */}
          {!recorded &&
            (isMobile ? (
              <Button
                variant="secondary"
                icon={<IconSwitchCamera />}
                onClick={() =>
                  setFacingMode((m) => (m === 'user' ? 'environment' : 'user'))
                }
              >
                {facingMode === 'user' ? 'Front camera' : 'Back camera'}
              </Button>
            ) : (
              devices.length > 1 && (
                <label className={labelClass}>
                  <span className="font-medium text-gray-700">Camera</span>
                  <select
                    value={deviceId ?? ''}
                    onChange={(e) => setDeviceId(e.target.value || null)}
                    className={`${selectClass} sm:max-w-xs`}
                  >
                    <option value="">Default camera</option>
                    {devices.map((d) => (
                      <option key={d.deviceId} value={d.deviceId}>
                        {d.label || `Camera ${d.deviceId.slice(0, 6)}`}
                      </option>
                    ))}
                  </select>
                </label>
              )
            ))}
        </div>

        {/* Record control, full width of the video column. */}
        <div className="lg:col-span-3">
          {!recorded ? (
            recording ? (
              <Button
                variant="danger"
                icon={<IconStop size={22} />}
                onClick={stopRecording}
                className="w-full py-4"
              >
                Stop recording
              </Button>
            ) : (
              <Button
                variant="secondary"
                icon={<IconRecord size={22} />}
                onClick={startRecording}
                disabled={!!camError}
                className="w-full py-4"
              >
                Start recording
              </Button>
            )
          ) : (
            <Button
              variant="danger"
              icon={<IconRedo size={22} />}
              onClick={discard}
              disabled={pending}
              className="w-full py-4"
            >
              Re-record
            </Button>
          )}
        </div>

        {/* Only ask which to use when there are genuinely two options. */}
        {recorded && uploaded && (
          <fieldset className="flex flex-col gap-2 rounded-lg border border-gray-200 bg-white p-4 sm:flex-row sm:items-center sm:gap-4 lg:col-span-2">
            <legend className="text-base font-medium text-gray-700">
              Analyse which video?
            </legend>
            {(['recording', 'upload'] as Source[]).map((option) => (
              <label
                key={option}
                className="flex items-center gap-2 text-base sm:text-lg"
              >
                <input
                  type="radio"
                  name="video-source"
                  value={option}
                  checked={source === option}
                  onChange={() => setSource(option)}
                  className="h-4 w-4"
                />
                <span className="text-gray-700">
                  {option === 'recording' ? 'Recording' : 'Uploaded file'}
                </span>
              </label>
            ))}
          </fieldset>
        )}

        <div className="lg:col-span-3">
          <Button
            variant="success"
            icon={<IconRun size={22} />}
            onClick={runAnalysis}
            disabled={!canRun || pending}
            className="w-full py-4"
          >
            {pending ? 'Uploading...' : 'Run analysis'}
          </Button>
        </div>

        {/* Last in the mobile column; pinned beside the video on desktop. */}
        <div className="order-last lg:order-0 lg:col-start-3 lg:row-start-1">
          <InstructionsPanel
            action={action}
            hand={hand}
            showGuides={showOverlay}
            onToggleGuides={() => setShowOverlay((s) => !s)}
            guidesDisabled={!!recorded}
          />
        </div>
      </div>

      {uploadError && <p className="text-base text-red-600">{uploadError}</p>}
      {camError && <p className="text-base text-red-600">{camError}</p>}
    </div>
  )
}
