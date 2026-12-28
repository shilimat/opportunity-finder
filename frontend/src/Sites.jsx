import { useEffect, useState } from 'react'
import { TrashIcon } from '@phosphor-icons/react'
import { addSource, deleteSource, getSources } from './api'
import { plural } from './format'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'

export default function Sites({ onChanged }) {
  const [sites, setSites] = useState(null)
  const [url, setUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    getSources().then(setSites, (e) => setError(e.message))
  }, [])

  async function run(task) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await task()
      setSites(await getSources())
      onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  function add(e) {
    e.preventDefault()
    const link = url.trim()
    run(async () => {
      const { added } = await addSource(/^https?:\/\//i.test(link) ? link : `https://${link}`)
      setUrl('')
      setNotice(`Site added with ${plural(added, 'new opportunity', 'new opportunities')}.`)
    })
  }

  return (
    <section className="section">
      <h2>Sites to search</h2>
      <p className="muted">These free sites are connected already. Add your own by pasting a link to its listings page or RSS feed.</p>
      <form className="add-site" onSubmit={add}>
        <Input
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
                <span className="muted">{site.url}</span>
              </div>
              <Badge variant="outline">{site.method === 'feed' ? 'Free' : 'Uses Claude'}</Badge>
              <Button
                type="button"
                variant="ghost" size="icon" className="text-muted-foreground"
                aria-label={`Remove ${site.name}`}
                disabled={busy}
                onClick={() => run(() => deleteSource(site.id))}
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
    </section>
  )
}
