import { useEffect, useState } from 'react'
import { Brand, PasswordField } from './controls'
import { signIn, signUp } from './api'
import { useTitle } from './hooks'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

const GOOGLE_PROBLEMS = {
  cancelled: 'Google sign-in was cancelled.',
  failed: "Google sign-in didn't work. Try again.",
  exists: 'That email already has an account. Sign in with your password.',
  full: "This site isn't taking new accounts right now.",
  unavailable: "Google sign-in isn't set up yet.",
}

function GoogleLogo() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
      <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
    </svg>
  )
}

export default function SignIn({ startNew, google, open, keepsData, picked, onDone }) {
  const [isNew, setIsNew] = useState(startNew)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [forgot, setForgot] = useState(false)
  useTitle(isNew ? 'Create your account' : 'Sign in')
  // Google sends people back here with ?google=problem
  const [error, setError] = useState(
    () => GOOGLE_PROBLEMS[new URLSearchParams(window.location.search).get('google')] ?? '',
  )

  useEffect(() => {
    window.scrollTo(0, 0)
    if (window.location.search) window.history.replaceState(null, '', `${window.location.pathname}#/sign-in`)
  }, [])

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await (isNew ? signUp : signIn)(email, password)
      await onDone()
    } catch (problem) {
      setError(problem.message)
      setBusy(false)
    }
  }

  return (
    <main className="sign-in">
      <a href="#/" className="brand-link" aria-label="Opportunity Finder, home"><Brand /></a>
      <div className="panel">
      <h1>{isNew ? 'Create your account' : 'Sign in'}</h1>
      {picked && (
        <p className="muted">
          {isNew ? 'Then you can open' : 'Sign in to open'} {picked.title ? <strong className="text-foreground">{picked.title}</strong> : 'this listing'}.
        </p>
      )}
      {keepsData && <p className="muted">Your current profile and saved opportunities will move into this account.</p>}

      {isNew && !open && <p className="muted">This site isn’t taking new accounts right now.</p>}
      {google && (open || !isNew) && (
        <>
          <Button asChild variant="outline"><a href="/api/auth/google"><GoogleLogo />Continue with Google</a></Button>
          <p className="or muted small">or</p>
        </>
      )}

      {(open || !isNew) && <form onSubmit={submit}>
        <label>
          Email
          <Input type="email" autoComplete="email" placeholder="you@example.com" required maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <PasswordField
          label="Password"
          hint={isNew && 'At least 8 characters'}
          placeholder={isNew ? 'Create a password' : 'Enter your password'}
          autoComplete={isNew ? 'new-password' : 'current-password'}
          required
          minLength={isNew ? 8 : undefined}
          maxLength={200}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error && <p role="alert" className="error">{error}</p>}
        <Button disabled={busy}>
          {busy ? 'One moment…' : isNew ? 'Create account' : 'Sign in'}
        </Button>
      </form>}

      {!isNew && (
        <div>
          <button type="button" className="link" aria-expanded={forgot} onClick={() => setForgot(!forgot)}>Forgot your password?</button>
          {forgot && (
            <p className="muted small mt-1">
              This app doesn’t send emails. Ask the person who runs it to set a new password for you. If that’s you, the
              README shows how, under Accounts.
            </p>
          )}
        </div>
      )}

      <p className="muted">
        {isNew ? 'Already have an account?' : 'New here?'}{' '}
        <button type="button" className="link" onClick={() => { setIsNew(!isNew); setError('') }}>
          {isNew ? 'Sign in' : 'Create an account'}
        </button>
      </p>
      </div>
    </main>
  )
}
