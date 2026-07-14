import { IconSettings } from '@/shared/components/ui/icons'

export function SettingsPage() {
  return (
    <div>
      <h1 className="flex items-center gap-2 text-xl font-bold text-gray-900 sm:text-2xl">
        <IconSettings size={24} />
        Settings
      </h1>
      <p className="mt-2 text-base text-gray-500">
        Settings options will appear here.
      </p>
    </div>
  )
}
