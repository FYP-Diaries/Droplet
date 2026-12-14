// Sets the browser tab to "<page> · Droplet", or just "Droplet".
import { useEffect } from 'react'

export function pageTitle(page) {
  return page ? `${page} · Droplet` : 'Droplet'
}

export default function usePageTitle(page) {
  useEffect(() => {
    document.title = pageTitle(page)
  }, [page])
}