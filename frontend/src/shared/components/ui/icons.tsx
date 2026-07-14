import type { ComponentType } from 'react'
import type { LucideProps } from 'lucide-react'
import {
  Activity,
  ArrowLeft,
  Camera,
  Check,
  ChevronRight,
  Circle,
  Frame,
  LogOut,
  Pencil,
  Play,
  Save,
  Search,
  Settings,
  Square,
  SwitchCamera,
  Trash2,
  Upload,
  User,
  UserPlus,
  X,
} from 'lucide-react'

// One size for every icon in the app. Buttons scale their text at `sm:`,
// but the icons stay legible and tap-friendly at this size on mobile too.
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
export const IconSearch = wrap(Search)
