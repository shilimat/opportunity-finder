import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { getProfile, putProfile } from './api'

const CONNECT_ATTEMPTS = 10
const SAVE_DELAY = 350

function subscribe(callback) {
  window.addEventListener('hashchange', callback)
  return () => window.removeEventListener('hashchange', callback)
}

/** "#/settings/sites" -> ["settings", "sites"] */
export function useRoute() {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash)
  return hash.split('/').slice(1)
}

export function useTheme() {
  const [theme, setTheme] = useState(() => {
    const stored = localStorage.getItem('theme')
    if (stored === 'dark' || stored === 'light') return stored
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })
  useEffect(() => {
    // index.html does the same before the first paint.
    document.documentElement.classList.toggle('dark', theme === 'dark')
  }, [theme])
  function toggle() {
    const next = theme === 'dark' ? 'light' : 'dark'
    localStorage.setItem('theme', next)
    setTheme(next)
  }
  return [theme, toggle]
}

/** The name of the browser tab, so tabs, history and bookmarks can be told apart. */
export function useTitle(text) {
  useEffect(() => {
    document.title = text ? `${text} · Opportunity Finder` : 'Opportunity Finder'
  }, [text])
}

/** The profile, saved automatically shortly after each change. */
export function useProfile(onSaved) {
  const [profile, setProfile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [savedCountry, setSavedCountry] = useState(null) // null until the server has answered
  const [history, setHistory] = useState([])
  const [status, setStatus] = useState('idle') // idle, saving, saved, error
  const [loadError, setLoadError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const timer = useRef()
  const latest = useRef()
  const queue = useRef(Promise.resolve())
  const unsaved = useRef(null) // still waiting for the delay below

  useEffect(() => {
    // Someone who changes something and leaves at once shouldn't lose it.
    function saveNow() {
      if (!unsaved.current) return
      clearTimeout(timer.current)
      putProfile(unsaved.current, true).catch(() => {})
      unsaved.current = null
    }
    window.addEventListener('pagehide', saveNow)
    return () => {
      window.removeEventListener('pagehide', saveNow)
      saveNow()
    }
  }, [])

  useEffect(() => {
    let current = true
    async function load() {
      // The backend may still be starting, so keep trying for a while.
      for (let i = 1; current; i++) {
        try {
          const state = await getProfile()
          if (!current) return
          setProfile(state.profile)
          setPreview(state.preview)
          setSavedCountry(state.profile.country)
          return
        } catch (e) {
          if (i === CONNECT_ATTEMPTS) {
            if (current) setLoadError(e.message)
            return
          }
          await new Promise((resolve) => setTimeout(resolve, 1500))
        }
      }
    }
    load()
    return () => {
      current = false
    }
  }, [attempt])

  function save(next) {
    setProfile(next)
    setStatus('saving')
    latest.current = next
    unsaved.current = next
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      unsaved.current = null
      // One at a time, so an older save can never land after a newer one.
      queue.current = queue.current.then(async () => {
        try {
          const state = await putProfile(next)
          if (latest.current !== next) return
          setPreview(state.preview)
          setSavedCountry(state.profile.country)
          setStatus('saved')
          onSaved()
        } catch {
          if (latest.current === next) setStatus('error')
        }
      })
    }, SAVE_DELAY)
  }

  /** The counts also depend on the listings, so refresh them when those change. */
  const refreshPreview = useCallback(
    () => getProfile().then((state) => setPreview(state.preview), () => {}),
    [],
  )

  return {
    profile,
    preview,
    savedCountry,
    status,
    loadError,
    refreshPreview,
    reload() {
      setLoadError('')
      setAttempt((n) => n + 1)
    },
    update(patch) {
      setHistory((h) => [...h.slice(-19), profile])
      save({ ...profile, ...patch })
    },
    undo:
      history.length > 0
        ? () => {
            // Undo choices, not the fact that setup was finished.
            save({ ...history.at(-1), onboarded: profile.onboarded })
            setHistory((h) => h.slice(0, -1))
          }
        : null,
    retry: () => save(profile),
  }
}
