// Developer-only preview of the logged-in shell and editor frame, without logging in.
// /styleguide/editor                      all panels open
// /styleguide/editor?closed=left,bottom   those panels start collapsed
import TopBar from '@/components/layout/TopBar'
import EditorFrame from '@/components/layout/EditorFrame'

const closed = new URLSearchParams(window.location.search).get('closed')
if (closed !== null) {
  const names = closed.split(',')
  localStorage.setItem(
    'droplet.editorFrame',
    JSON.stringify({ left: !names.includes('left'), right: !names.includes('right'), bottom: !names.includes('bottom') }),
  )
}

export default function EditorFramePreview() {
  return (
    <div className="flex h-screen flex-col bg-paper">
      <TopBar />
      <div className="min-h-0 flex-1">
        <EditorFrame
          left={<p className="p-4 text-sm text-ink-muted">Files</p>}
          center={<p className="p-4 text-ink-muted">Canvas</p>}
          right={<p className="p-4 text-sm text-ink-muted">Settings</p>}
          bottom={<p className="p-4 text-sm text-ink-muted">Status</p>}
        />
      </div>
    </div>
  )
}