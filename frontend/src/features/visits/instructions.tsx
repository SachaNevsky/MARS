import { useState } from 'react'
import { Button } from '@/shared/components/ui/Button'
import { IconGuides } from '@/shared/components/ui/icons'

export interface InstructionImage {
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

const HAND_LABEL: Record<string, string> = {
	left: 'left',
	right: 'right',
}

function handName(hand: string): string {
	return HAND_LABEL[hand] ?? hand
}

const CONTENT: Record<string, InstructionBuilder> = {
	drink: (hand) => ({
		summary: `Record the participant reaching for a cup with the ${handName(hand)} hand, bringing it to the mouth, and returning it to the table.`,
		steps: [
			'Seat the participant side-on to the camera so the whole arm stays visible.',
			`Place the cup within comfortable reach of the ${handName(hand)} hand.`,
			'Start recording before the movement begins and stop once the cup is back down.',
		],
		images: [],
	}),
	fugla: (hand) => ({
		summary: `Record the Fugla task performed with the ${handName(hand)} arm.`,
		steps: [
			'Frame the participant so the shoulder, elbow, and wrist stay in view throughout.',
			'Keep the camera still - put it on a stand or a stable surface.',
			'Capture the full movement from rest to rest.',
		],
		images: [],
	}),
	shoulder_rom: (hand) => ({
		summary: `Record the ${handName(
			hand,
		)} shoulder moving through its available range of motion.`,
		steps: [
			'Face the participant towards the camera with space above the head for full elevation.',
			'Ask for a slow, controlled movement to the end of the comfortable range.',
			'Keep the trunk still so the shoulder movement is isolated.',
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
			summary: 'Recording guidance for this action will appear here.',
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
		<aside className="flex flex-col gap-3 rounded-lg border border-gray-200 p-4 lg:w-1/3">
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
