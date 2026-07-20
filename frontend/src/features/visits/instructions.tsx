import { useState } from 'react'
import { Button } from '@/shared/components/ui/Button'
import { IconGuides } from '@/shared/components/ui/icons'
import { actionLabel } from '@/features/visits/actions'

export interface InstructionImage {
  /** Put files in `frontend/public/instructions/`, then reference them
   *  as `/instructions/<file>` - no import or rebuild needed. */
  src: string
  alt: string
  caption?: string
}

export interface InstructionContent {
  summary: string
  steps: string[]
  images: InstructionImage[]
}

type InstructionBuilder = (hand: string) => InstructionContent

function handName(hand: string): string {
  return hand === 'left' || hand === 'right' ? hand : hand
}

// Shared framing advice, so each entry only states what differs.
const COMMON_STEPS = [
  'Keep the camera still - use a stand or a stable surface.',
  'Keep the shoulder, elbow, and wrist in frame for the whole movement.',
  'Start recording just before the movement and stop once it is finished.',
]

const CONTENT: Record<string, InstructionBuilder> = {
  drink_cup: (hand) => ({
    summary: `Record the participant lifting a cup to the mouth with the ${handName(
      hand,
    )} hand and returning it to the table.`,
    steps: [
      'Seat the participant side-on to the camera.',
      `Place the cup within comfortable reach of the ${handName(hand)} hand.`,
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  reach_shelf: (hand) => ({
    summary: `Record the participant reaching to a shelf above shoulder height with the ${handName(
      hand,
    )} arm.`,
    steps: [
      'Seat or stand the participant side-on so the reach is fully visible.',
      'Leave space above the head in frame for the full reach.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  pick_up_cup: (hand) => ({
    summary: `Record the participant grasping and lifting a cup from the table with the ${handName(
      hand,
    )} hand.`,
    steps: [
      'Seat the participant side-on with the cup within comfortable reach.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  comb_hair: (hand) => ({
    summary: `Record the participant combing their hair with the ${handName(
      hand,
    )} hand.`,
    steps: [
      'Face the participant towards the camera so both arms stay visible.',
      'Leave space above the head in frame.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  button_shirt: (hand) => ({
    summary: `Record the participant fastening shirt buttons, leading with the ${handName(
      hand,
    )} hand.`,
    steps: [
      'Face the participant towards the camera, framed from the head to the waist.',
      'Make sure the hands are not hidden by clothing or the table edge.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  box_and_block: (hand) => ({
    summary: `Record the box and block test performed with the ${handName(
      hand,
    )} hand.`,
    steps: [
      'Place the box side-on to the camera so both compartments are visible.',
      'Keep the whole box in frame for the full minute.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  shoulder_flexion: (hand) => ({
    summary: `Record the ${handName(
      hand,
    )} arm lifting forwards and upwards to the end of its comfortable range.`,
    steps: [
      'Position the participant side-on to the camera.',
      'Ask for a slow, controlled movement and keep the trunk still.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  shoulder_extension: (hand) => ({
    summary: `Record the ${handName(
      hand,
    )} arm moving backwards behind the body to the end of its comfortable range.`,
    steps: [
      'Position the participant side-on with clear space behind them.',
      'Keep the trunk upright and still.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  shoulder_abduction: (hand) => ({
    summary: `Record the ${handName(
      hand,
    )} arm lifting out to the side to the end of its comfortable range.`,
    steps: [
      'Face the participant towards the camera with space either side.',
      'Keep the trunk from leaning to the opposite side.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  elbow_flexion: (hand) => ({
    summary: `Record the ${handName(hand)} elbow bending as far as comfortable.`,
    steps: [
      'Position the participant side-on so the elbow angle is clearly visible.',
      'Keep the upper arm still against the side.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  elbow_extension: (hand) => ({
    summary: `Record the ${handName(
      hand,
    )} elbow straightening as far as comfortable.`,
    steps: [
      'Position the participant side-on so the elbow angle is clearly visible.',
      'Keep the upper arm still against the side.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  wrist_flexion: (hand) => ({
    summary: `Record the ${handName(hand)} wrist bending forwards.`,
    steps: [
      'Rest the forearm on a table with the hand over the edge.',
      'Frame closely enough that the hand and wrist fill much of the view.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
  wrist_extension: (hand) => ({
    summary: `Record the ${handName(hand)} wrist bending backwards.`,
    steps: [
      'Rest the forearm on a table with the hand over the edge.',
      'Frame closely enough that the hand and wrist fill much of the view.',
      ...COMMON_STEPS,
    ],
    images: [],
  }),
}

export function getInstructions(
  action: string,
  hand: string,
): InstructionContent {
  const build = CONTENT[action]
  if (!build) {
    return {
      summary: `Recording guidance for ${actionLabel(
        action,
      )} will appear here.`,
      steps: [],
      images: [],
    }
  }
  return build(hand)
}

export function InstructionsPanel({
  action,
  hand,
  showGuides,
  onToggleGuides,
  guidesDisabled,
}: {
  action: string
  hand: string
  showGuides: boolean
  onToggleGuides: () => void
  guidesDisabled?: boolean
}) {
  const { summary, steps, images } = getInstructions(action, hand)

  return (
    <aside className="flex h-full flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4">
      <h2 className="text-lg font-semibold text-gray-900 sm:text-xl">
        Instructions
      </h2>

      <Button
        variant="secondary"
        icon={<IconGuides />}
        onClick={onToggleGuides}
        disabled={guidesDisabled}
      >
        {showGuides ? 'Hide guides' : 'Show guides'}
      </Button>

      {/* Scrolls rather than pushing the page down as content grows. */}
      <div className="max-h-[45vh] space-y-3 overflow-y-auto sm:max-h-[55vh]">
        <p className="text-base text-gray-700">{summary}</p>

        {steps.length > 0 && (
          <ol className="list-decimal space-y-1 pl-5 text-base text-gray-600">
            {steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        )}

        {images.map((image) => (
          <InstructionFigure key={image.src} image={image} />
        ))}
      </div>
    </aside>
  )
}

// Hides itself if the file is missing, so half-finished content doesn't
// leave a broken-image icon in the panel.
function InstructionFigure({ image }: { image: InstructionImage }) {
  const [failed, setFailed] = useState(false)
  if (failed) return null

  return (
    <figure className="space-y-1">
      <img
        src={image.src}
        alt={image.alt}
        onError={() => setFailed(true)}
        className="w-full rounded-lg border border-gray-200"
      />
      {image.caption && (
        <figcaption className="text-sm text-gray-500">
          {image.caption}
        </figcaption>
      )}
    </figure>
  )
}
