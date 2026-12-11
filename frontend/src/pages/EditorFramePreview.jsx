// Developer-only preview of the logged-in shell and editor frame, without logging in.
// /styleguide/editor                      all panels open
// /styleguide/editor?closed=left,bottom   those panels start collapsed
import TopBar from '@/components/layout/TopBar'
import EditorPage from '@/pages/EditorPage'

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
        <EditorPage />
      </div>
    </div>
  )
}