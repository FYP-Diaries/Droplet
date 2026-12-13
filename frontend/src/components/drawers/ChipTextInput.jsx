// A text box that can hold "chips": results from earlier steps, shown as small
// labelled blocks inside the text (for example: Hi team, [Run by hand · Start time]).
//
// How it works:
//   * The box is a contentEditable <div>. Plain text is typed as normal; each chip
//     is a <span contenteditable="false"> carrying the step id and output key.
//   * On every edit the box is read back into "pieces", the shape stored in the
//     node's config: [{ text: "Hi team, " }, { chip: { node_id, output } }].
//   * The box is filled from the pieces only when it first appears (the parent
//     gives it a new key per step), so typing never moves the cursor.
//   * "Insert a result" lists the earlier steps' outputs and puts the chosen one
//     where the cursor was.
import { useEffect, useRef, useState } from 'react'

const CHIP_CLASS =
  'mx-0.5 inline-block rounded-sm border border-accent/40 bg-mist px-1.5 font-mono text-xs leading-5 text-ink align-baseline select-none'

function toPieces(value) {
  if (Array.isArray(value)) return value
  if (typeof value === 'string' && value) return [{ text: value }]
  return []
}

function makeChip(chip, label) {
  const span = document.createElement('span')
  span.contentEditable = 'false'
  span.dataset.node = chip.node_id
  span.dataset.output = chip.output
  span.className = CHIP_CLASS
  span.textContent = label
  return span
}

// Reads the box back into pieces. Line breaks become "\n".
function readPieces(root) {
  const pieces = []
  const pushText = (t) => {
    if (!t) return
    const last = pieces.at(-1)
    if (last && 'text' in last) last.text += t
    else pieces.push({ text: t })
  }
  const walk = (node, isFirstBlock) => {
    for (const child of node.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) pushText(child.textContent.replace(/\u200b/g, ''))
      else if (child.dataset?.node) pieces.push({ chip: { node_id: child.dataset.node, output: child.dataset.output } })
      else if (child.nodeName === 'BR') pushText('\n')
      else if (child.nodeName === 'DIV' || child.nodeName === 'P') {
        if (!(isFirstBlock && pieces.length === 0)) pushText('\n')
        walk(child, false)
      } else walk(child, false)
    }
  }
  walk(root, true)
  // A trailing line break that the browser adds by itself is not the user's text.
  const last = pieces.at(-1)
  if (last && 'text' in last) {
    last.text = last.text.replace(/\n$/, '')
    if (!last.text) pieces.pop()
  }
  return pieces
}

export default function ChipTextInput({ value, onChange, results, multiline = false, placeholder, a11y }) {
  const boxRef = useRef(null)
  const rangeRef = useRef(null)
  const [empty, setEmpty] = useState(() => toPieces(value).length === 0)
  const labelFor = (chip) => {
    const r = results.find((x) => x.nodeId === chip.node_id && x.key === chip.output)
    return r ? `${r.stepLabel} · ${r.label}` : 'Missing result'
  }

  // Fill the box once, from the stored pieces.
  useEffect(() => {
    const box = boxRef.current
    box.replaceChildren()
    for (const piece of toPieces(value)) {
      if (piece.chip) box.append(makeChip(piece.chip, labelFor(piece.chip)))
      else {
        const lines = String(piece.text ?? '').split('\n')
        lines.forEach((line, i) => {
          if (i > 0) box.append(document.createElement('br'))
          if (line) box.append(document.createTextNode(line))
        })
      }
    }
    // Only on mount: the parent remounts this box for each step.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function emit() {
    const pieces = readPieces(boxRef.current)
    setEmpty(pieces.length === 0)
    onChange(pieces)
  }

  function rememberCursor() {
    const sel = window.getSelection()
    if (sel.rangeCount && boxRef.current.contains(sel.getRangeAt(0).startContainer)) {
      rangeRef.current = sel.getRangeAt(0).cloneRange()
    }
  }

  function insertResult(e) {
    const r = results[Number(e.target.value)]
    e.target.value = ''
    if (!r) return
    const box = boxRef.current
    const chip = makeChip({ node_id: r.nodeId, output: r.key }, `${r.stepLabel} · ${r.label}`)
    const range = rangeRef.current
    if (range && box.contains(range.startContainer)) {
      range.deleteContents()
      range.insertNode(chip)
      range.setStartAfter(chip)
      range.collapse(true)
      const sel = window.getSelection()
      sel.removeAllRanges()
      sel.addRange(range)
      rangeRef.current = range.cloneRange()
    } else {
      box.append(chip)
    }
    box.focus()
    emit()
  }

  function onKeyDown(e) {
    if (e.key === 'Enter' && !multiline) e.preventDefault()
  }

  // Paste as plain text only, so formatting from other apps never sneaks in.
  function onPaste(e) {
    e.preventDefault()
    const text = e.clipboardData.getData('text/plain')
    document.execCommand('insertText', false, multiline ? text : text.replace(/\n/g, ' '))
  }

  const { className, ...aria } = a11y
  return (
    <div className="space-y-2">
      <div className="relative">
        <div
          ref={boxRef}
          role="textbox"
          aria-labelledby={`${aria.id}-label`}
          aria-multiline={multiline}
          contentEditable
          suppressContentEditableWarning
          onInput={emit}
          onKeyUp={rememberCursor}
          onMouseUp={rememberCursor}
          onBlur={rememberCursor}
          onKeyDown={onKeyDown}
          onPaste={onPaste}
          className={`${className} whitespace-pre-wrap break-words ${multiline ? 'min-h-24' : 'min-h-10'}`}
          {...aria}
        />
        {empty && placeholder && (
          <span className="pointer-events-none absolute left-3 top-2 text-base text-ink-muted/70">{placeholder}</span>
        )}
      </div>
      {results.length > 0 ? (
        <select
          aria-label="Insert a result from an earlier step"
          defaultValue=""
          onMouseDown={rememberCursor}
          onChange={insertResult}
          className="hold w-full cursor-pointer bg-card px-2 py-1 text-sm text-accent"
        >
          <option value="" disabled>
            + Insert a result from an earlier step
          </option>
          {results.map((r, i) => (
            <option key={`${r.nodeId}.${r.key}`} value={i}>
              {r.stepLabel} · {r.label}
            </option>
          ))}
        </select>
      ) : (
        <p className="text-xs text-ink-muted">Wire an earlier step into this one to use its results here.</p>
      )}
    </div>
  )
}