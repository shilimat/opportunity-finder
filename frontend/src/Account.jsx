import { useState } from 'react'
import { changePassword } from './api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export default function Account({ user, onUserChanged, onSignOut }) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [state, setState] = useState({}) // busy, error, done
  const ways = [user.has_google && 'Google', user.has_password && 'a password'].filter(Boolean).join(' or ')

  async function submit(e) {
    e.preventDefault()
    setState({ busy: true })
    try {
      await changePassword(current, next)
      setCurrent('')
      setNext('')
      await onUserChanged()
      setState({ done: true })
    } catch (error) {
      setState({ error: error.message })
    }
  }

  return (
    <>
      <section className="section">
        <h2>Your account</h2>
        <p>{user.email}</p>
        <p className="muted">You sign in with {ways}.</p>
        <div className="actions">
          <Button type="button" variant="outline" onClick={onSignOut}>Sign out</Button>
        </div>
      </section>
      <section className="section">
        <h2>{user.has_password ? 'Change password' : 'Add a password'}</h2>
        <p className="muted">
          {user.has_password ? 'This signs you out on your other devices.' : 'Lets you sign in without Google too.'}
        </p>
        <form className="account-form" onSubmit={submit}>
          <input type="email" autoComplete="username" value={user.email} readOnly hidden />
          {user.has_password && (
            <label>
              Current password
              <Input type="password" autoComplete="current-password" required maxLength={200} value={current} onChange={(e) => setCurrent(e.target.value)} />
            </label>
          )}
          <label>
            New password
            <Input type="password" autoComplete="new-password" required minLength={8} maxLength={200} value={next} onChange={(e) => setNext(e.target.value)} />
          </label>
          {state.error && <p role="alert" className="error">{state.error}</p>}
          {state.done && <p role="status">Password saved.</p>}
          <Button disabled={state.busy}>Save password</Button>
        </form>
      </section>
    </>
  )
}
