// The workflow editor, Step 1c: the empty frame with placeholder text.
// Ifra's canvas goes in `center`, her status row in `bottom`, and the node form
// (Step 3) in `right`.
import EditorFrame from '@/components/layout/EditorFrame'
import { StatusLabel } from '@/components/ui'

function Placeholder({ children }) {
  return <p className="p-4 text-sm text-ink-muted">{children}</p>
}

export default function EditorPage() {
  return (
    <EditorFrame
      left={<Placeholder>Your workflows and the steps you can add will be listed here.</Placeholder>}
      center={
        <div className="flex h-full items-center justify-center">
          <p className="text-ink-muted">The canvas goes here.</p>
        </div>
      }
      right={<Placeholder>Select a step on the canvas to see its settings here.</Placeholder>}
      bottom={<Placeholder>Checks, run progress and results will show here, step by step.</Placeholder>}
      bottomExtra={<StatusLabel status="draft" />}
    />
  )
}