import type { PartyRole } from '@/lib/api'

// Yes/no facts the checklist follows (backend/app/checks/requirements.py): a party's own, and the property's,
// which only the seller answers (backend/app/services/bookings.py PROPERTY_FACTS).
export const OWN_FACTS = ['married', 'divorced'] as const
export const PROPERTY_FACTS = ['mortgage', 'acquired_during_marriage'] as const
export type FactKey = (typeof OWN_FACTS)[number] | (typeof PROPERTY_FACTS)[number]

export function factQuestions(role: PartyRole): { key: FactKey; group: string }[] {
  return [
    ...OWN_FACTS.map((key) => ({ key, group: role as string })),
    ...(role === 'seller' ? PROPERTY_FACTS.map((key) => ({ key, group: 'property' })) : []),
  ]
}
