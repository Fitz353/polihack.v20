// The segmented pill style from the top-bar reference: a dark track, the active item a gold pill.
import { cn } from '@/lib/utils'

export const pillTrack = 'flex items-center gap-0.5 rounded-full bg-background/70 p-1'

export function pillItem(active: boolean, className?: string) {
  return cn(
    'inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50',
    active
      ? 'bg-primary text-primary-foreground'
      : 'text-sidebar-foreground/75 hover:bg-sidebar-accent hover:text-sidebar-foreground',
    className,
  )
}

// Outline buttons and badges inside a white card: the theme's --background/--foreground are the navy page colours.
export const outlineOnCard = 'bg-card text-card-foreground hover:bg-muted hover:text-card-foreground'
