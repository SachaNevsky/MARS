// frontend/src/shared/components/ui/icons.tsx

import type { ComponentType } from 'react'
import type { LucideProps } from 'lucide-react'
import {
	Activity,
	ArrowLeft,
	ArrowUp,
	ArrowDown,
	Boxes,
	Brush,
	Camera,
	Check,
	ChevronDown,
	ChevronRight,
	ChevronLeft,
	ChevronUp,
	Circle,
	CupSoda,
	Eye,
	EyeOff,
	FileDown,
	Frame,
	Hand,
	LibraryBig,
	LogOut,
	MoveHorizontal,
	Pencil,
	Play,
	RotateCcw,
	Save,
	Search,
	Settings,
	Shirt,
	Square,
	SwitchCamera,
	Trash2,
	Upload,
	User,
	UserPlus,
	X,
	LayoutList,
	ListFilter,
	NotebookText,
	Table,
	Video,
	Plus
} from 'lucide-react'

export const ICON_SIZE = 18

function wrap(Base: ComponentType<LucideProps>) {
	return function Icon({ size = ICON_SIZE, ...rest }: LucideProps) {
		return <Base size={size} strokeWidth={2} aria-hidden {...rest} />
	}
}

export const IconUpload = wrap(Upload)
export const IconCamera = wrap(Camera)
export const IconRecord = wrap(Circle)
export const IconStop = wrap(Square)
export const IconRedo = wrap(RotateCcw)
export const IconSwitchCamera = wrap(SwitchCamera)
export const IconGuides = wrap(Frame)
export const IconRun = wrap(Play)
export const IconAssessment = wrap(Activity)
export const IconPatient = wrap(User)
export const IconAddPatient = wrap(UserPlus)
export const IconEdit = wrap(Pencil)
export const IconSave = wrap(Save)
export const IconSettings = wrap(Settings)
export const IconSignOut = wrap(LogOut)
export const IconDelete = wrap(Trash2)
export const IconKeep = wrap(Check)
export const IconCancel = wrap(X)
export const IconBack = wrap(ArrowLeft)
export const IconChevron = wrap(ChevronRight)
export const IconChevronLeft = wrap(ChevronLeft)
export const IconExpand = wrap(ChevronDown)
export const IconCollapse = wrap(ChevronUp)
export const IconExport = wrap(FileDown)
export const IconSearch = wrap(Search)
export const IconShowVideo = wrap(Eye)
export const IconHideVideo = wrap(EyeOff)

export const IconCup = wrap(CupSoda)
export const IconShelf = wrap(LibraryBig)
export const IconComb = wrap(Brush)
export const IconShirt = wrap(Shirt)
export const IconBoxes = wrap(Boxes)
export const IconFlexion = wrap(ArrowUp)
export const IconExtension = wrap(ArrowDown)
export const IconAbduction = wrap(MoveHorizontal)
export const IconHand = wrap(Hand)

export const IconCards = wrap(LayoutList)
export const IconTable = wrap(Table)
export const IconNotes = wrap(NotebookText)
export const IconVideo = wrap(Video)
export const IconFilter = wrap(ListFilter)
export const IconSortUp = wrap(ArrowUp)
export const IconSortDown = wrap(ArrowDown)
export const IconMore = wrap(Plus)