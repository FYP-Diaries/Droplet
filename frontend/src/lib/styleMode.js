// Developer-only switch between the retro and flat looks (UI direction v1, section 4).
// It is a code flag, not a user setting:
//   VITE_STYLE_MODE=mix | retro | flat   in frontend/.env   (default: flat, chosen by the lead on 10 Dec)
//   ?style=retro or ?style=flat          on any URL, only while running `npm run dev`
// The value lands on <html data-style="...">, and index.css does the rest.
const MODES = ['mix', 'retro', 'flat']

export function applyStyleMode() {
  let mode = import.meta.env.VITE_STYLE_MODE
  if (import.meta.env.DEV) {
    const fromUrl = new URLSearchParams(window.location.search).get('style')
    if (fromUrl) mode = fromUrl
  }
  if (!MODES.includes(mode)) mode = 'flat'
  document.documentElement.dataset.style = mode
  return mode
}