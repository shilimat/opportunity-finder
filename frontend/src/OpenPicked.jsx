import { useEffect, useState } from 'react'
import { openShowcased } from './api'
import { clearPicked } from './picked'
import { Button } from '@/components/ui/button'

/** Right after signing in: puts the picked listing into the account and goes to it. */
export default function OpenPicked({ id }) {
  const [error, setError] = useState('')

  useEffect(() => {
    let current = true
    openShowcased(id).then(
      (opportunity) => {
        if (!current) return
        clearPicked()
        window.location.replace(`#/opportunity/${opportunity.id}`)
      },
      (e) => current && setError(e.message),
    )
    return () => {
      current = false
    }
  }, [id])

  if (!error) return <main className="page muted" role="status">Opening the listing…</main>
  return (
    <main className="page empty">
      <h1>That listing couldn’t be opened</h1>
      <p className="muted">{error}</p>
      <Button asChild variant="outline"><a href="#/" onClick={clearPicked}>See your matches</a></Button>
    </main>
  )
}
