import { useState } from 'react'
import { changePassword, deleteAccount } from './api'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { PasswordField } from './controls'

function DeleteAccount({ user, onDeleted }) {
  const [open, setOpen] = useState(false)
  const [proof, setProof] = useState('')
  const [state, setState] = useState({}) // busy, error

  function toggle(next) {
    if (state.busy) return // too late to change their mind
    setOpen(next)
    setProof('')
    setState({})
  }

  async function submit(e) {
    e.preventDefault()
    setState({ busy: true })
    try {
      await deleteAccount(proof)
      await onDeleted()
    } catch (error) {
      setState({ error: error.message })
    }
  }
  const field = { required: true, value: proof, onChange: (e) => setProof(e.target.value) }

  return (
    <section className="section">
      <h2>Delete account</h2>
      <p className="muted">Removes your profile, saved applications, notes and sites for good.</p>
      <Dialog open={open} onOpenChange={toggle}>
        <div className="actions">
          <DialogTrigger asChild><Button type="button" variant="destructive">Delete my account</Button></DialogTrigger>
        </div>
        <DialogContent showCloseButton={false}>
          <form className="grid gap-4" onSubmit={submit}>
            <DialogHeader>
              <DialogTitle>Delete your account?</DialogTitle>
              <DialogDescription>
                Your profile, saved applications, notes and sites will be gone. This can’t be undone.
              </DialogDescription>
            </DialogHeader>
            {user.has_password ? (
              <>
                <input type="email" autoComplete="username" value={user.email} readOnly hidden />
                <PasswordField label="Your password" autoComplete="current-password" maxLength={200} {...field} />
              </>
            ) : (
              <label className="field">
                <span>Type <strong>{user.email}</strong> to confirm</span>
                <Input type="text" inputMode="email" autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={254} {...field} />
              </label>
            )}
            {state.error && <p role="alert" className="error">{state.error}</p>}
            <DialogFooter>
              <Button type="button" variant="outline" disabled={state.busy} onClick={() => toggle(false)}>Keep my account</Button>
              <Button variant="destructive" disabled={state.busy || !proof}>{state.busy ? 'Deleting…' : 'Delete for good'}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  )
}

export default function Account({ user, onUserChanged, onSignOut, onDeleted }) {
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
            <PasswordField label="Current password" autoComplete="current-password" required maxLength={200} value={current} onChange={(e) => setCurrent(e.target.value)} />
          )}
          <PasswordField label="New password" hint="At least 8 characters" autoComplete="new-password" required minLength={8} maxLength={200} value={next} onChange={(e) => setNext(e.target.value)} />
          {state.error && <p role="alert" className="error">{state.error}</p>}
          {state.done && <p role="status">Password saved.</p>}
          <Button disabled={state.busy}>Save password</Button>
        </form>
      </section>
      <DeleteAccount user={user} onDeleted={onDeleted} />
    </>
  )
}
