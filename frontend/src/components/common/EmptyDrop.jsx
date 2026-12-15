// A friendly empty state with the Droplet drop and a soft ripple under it.
// Used when there is nothing to show yet: no workflows, no runs.
//   <EmptyDrop title="No workflows yet" text="…">{optional button}</EmptyDrop>
import DropletMark from '@/components/brand/DropletMark'

export default function EmptyDrop({ title, text, children, compact = false }) {
  return (
    <div className={`flex flex-col items-center text-center ${compact ? 'py-4' : 'py-8'}`}>
      <span className="relative mb-3 flex h-14 w-14 items-end justify-center">
        <span className="absolute bottom-0 h-2 w-12 rounded-[50%] border border-accent/30 motion-safe:animate-pulse" aria-hidden="true" />
        <DropletMark size={compact ? 32 : 40} className="relative mb-1" />
      </span>
      <p className={`${compact ? 'text-sm' : 'text-lg'} font-semibold text-ink`}>{title}</p>
      {text && <p className="mx-auto mt-1 max-w-sm text-sm text-ink-muted">{text}</p>}
      {children && <div className="mt-4">{children}</div>}
    </div>
  )
}