import { useEffect, useRef, useState } from 'react'
import { TrashIcon } from '@phosphor-icons/react'
import { addSource, deleteSource, getSources } from './api'
import { plural } from './format'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'

export default function Sites({ onChanged }) {
  const [sites, setSites] = useState(null)
  const [url, setUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [removing, setRemoving] = useState(null) // the site they are asked about
  const [asking, setAsking] = useState(false)
  const link = useRef(null)
  const focusNext = useRef(null) // where the keyboard goes when the question closes

  useEffect(() => {
    getSources().then(setSites, (e) => setError(e.message))
  }, [])

  /** The task gives the message to show once the list is up to date. */
  async function run(task) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const message = await task()
      setSites(await getSources())
      setNotice(message)
      onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  function add(e) {
    e.preventDefault()
    const typed = url.trim()
    run(async () => {
      const { added } = await addSource(/^https?:\/\//i.test(typed) ? typed : `https://${typed}`)
      setUrl('')
      return `Site added with ${plural(added, 'new opportunity', 'new opportunities')}.`
    })
  }

  function ask(site, button) {
    focusNext.current = button
    setRemoving(site)
    setAsking(true)
  }

  function remove() {
    focusNext.current = link.current // the button that asked will be gone
    setAsking(false)
    run(async () => {
      await deleteSource(removing.id)
      return `${removing.name} was removed.`
    })
  }

  return (
    <section className="section">
      <h2>Sites to search</h2>
      <p className="muted">These free sites are connected already. Add your own by pasting the link to its listings page.</p>
      <form className="add-site" onSubmit={add}>
        <Input
          ref={link}
          type="text"
          inputMode="url"
          aria-label="Link to a site"
          placeholder="https://example.org/jobs"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
        />
        <Button disabled={busy || !url.trim()}>
          {busy ? 'Reading site…' : 'Add site'}
        </Button>
      </form>
      {error && <p role="alert" className="error">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {sites?.length > 0 && (
        <ul className="sites">
          {sites.map((site) => (
            <li key={site.id}>
              <div>
                <strong>{site.name}</strong>
                <span className="muted site-link" title={site.url}>{site.url.replace(/^https?:\/\/(www\.)?/, '')}</span>
              </div>
              <Badge variant="outline">{site.method === 'feed' ? 'Free' : 'Uses Claude'}</Badge>
              <Button
                type="button"
                variant="ghost" size="icon" className="text-muted-foreground"
                aria-label={`Remove ${site.name}`}
                disabled={busy}
                onClick={(e) => ask(site, e.currentTarget)}
              >
                <TrashIcon />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <p className="muted small">
        Free sites are checked when you open the app, at most every 6 hours. For pages marked “Uses Claude”, press Check
        for new: Claude finds the listings, which costs a little each time. Removing a site also removes its listings,
        except ones you saved.
        Sites that need a login or block automated reading won't work.
      </p>
      <Dialog open={asking} onOpenChange={setAsking}>
        <DialogContent
          showCloseButton={false}
          onCloseAutoFocus={(e) => {
            e.preventDefault()
            focusNext.current.focus()
          }}
        >
          <DialogHeader>
            <DialogTitle>Remove {removing?.name}?</DialogTitle>
            <DialogDescription>
              Its listings go too, except ones you saved. To get it back later, add its link again.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setAsking(false)}>Keep it</Button>
            <Button type="button" onClick={remove}>Remove site</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  )
}
