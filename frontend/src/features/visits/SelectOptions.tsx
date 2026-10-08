// frontend/src/features/visits/SelectOptions.tsx

import { actionName, groupActions } from '@/features/visits/actions'
import { METRIC_GROUPS, type MetricSection } from '@/features/visits/metrics'

export function ActionOptions({ values }: { values: string[] }) {
    return (
        <>
            {groupActions(values).map((group) => (
                <optgroup key={group.label} label={group.label}>
                    {group.values.map((value) => (
                        <option key={value} value={value}>
                            {actionName(value)}
                        </option>
                    ))}
                </optgroup>
            ))}
        </>
    )
}

export function MetricOptions({ sections }: { sections: MetricSection[] }) {
    return (
        <>
            {sections.map((section) => (
                <optgroup key={section.group} label={METRIC_GROUPS[section.group].title}>
                    {section.fields.map((field) => (
                        <option key={field.key} value={field.key}>
                            {field.label}
                        </option>
                    ))}
                </optgroup>
            ))}
        </>
    )
}