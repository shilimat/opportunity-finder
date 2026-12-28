import { useCallback, useEffect, useState } from 'react'
import { getMe, SIGNED_OUT, signOut } from './api'
import App from './App'
import { useRoute, useTheme } from './hooks'
import Landing from './Landing'
import OpenPicked from './OpenPicked'
import { getPicked } from './picked'
import SignIn from './SignIn'
import { Button } from '@/components/ui/button'

const CONNECT_ATTEMPTS = 10

/** Shows the app to signed-in people, and the landing or sign-in page to everyone else. */
export default function Gate() {
  const themeState = useTheme()
  const [page = '', detail] = useRoute()
  const [me, setMe] = useState(null) // { user, google, open, keeps_data }
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [deleted, setDeleted] = useState(false) // just now, so the landing page can say so

  const refresh = useCallback(() => getMe().then(setMe), [])

  useEffect(() => {
    let current = true
    async function load() {
      // The backend may still be starting, so keep trying for a while.
      for (let i = 1; current; i++) {
        try {
          const found = await getMe()
          if (current) setMe(found)
          return
        } catch (e) {
          if (i === CONNECT_ATTEMPTS) {
            if (current) setError(e.message)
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

  useEffect(() => {
    // The session ended, here or in another tab.
    const onSignedOut = () => refresh().catch(() => {})
    window.addEventListener(SIGNED_OUT, onSignedOut)
    return () => window.removeEventListener(SIGNED_OUT, onSignedOut)
  }, [refresh])

  // Google brings people back to the front page, so the pick is also remembered.
  const picked = getPicked()
  const pickedId = page === 'listing' ? detail : page === '' ? picked?.id : null

  if (me?.user && pickedId) return <OpenPicked key={pickedId} id={pickedId} />
  if (me?.user) {
    return (
      <App
        key={me.user.id}
        user={me.user}
        onUserChanged={refresh}
        onSignOut={async () => {
          await signOut()
          window.location.hash = ''
          await refresh()
        }}
        onDeleted={async () => {
          window.location.hash = ''
          await refresh()
          setDeleted(true)
        }}
        themeState={themeState}
      />
    )
  }
  if (me) {
    // Google sends people back with ?google=problem. A link to a page inside the app asks to sign in first.
    if (!page && !window.location.search.includes('google=')) return <Landing themeState={themeState} deleted={deleted} />
    return (
      <SignIn
        key={page === 'sign-up'}
        startNew={page === 'sign-up' || (page !== 'sign-in' && me.keeps_data)}
        google={me.google}
        open={me.open}
        keepsData={me.keeps_data}
        picked={page === 'listing' && String(picked?.id) !== detail ? {} : picked}
        onDone={async () => {
          const found = await getMe()
          // Changed quietly, so the landing page doesn't flash by.
          if (page === 'sign-in' || page === 'sign-up') window.history.replaceState(null, '', '#/')
          setDeleted(false)
          setMe(found)
        }}
      />
    )
  }
  if (error) {
    return (
      <main className="page empty">
        <h1>Can't reach the app's server</h1>
        <p className="muted">{error}</p>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            setError('')
            setAttempt((n) => n + 1)
          }}
        >
          Try again
        </Button>
      </main>
    )
  }
  return <main className="page muted" role="status">Loading…</main>
}
