import { useState } from 'react'
import { BookmarkSimpleIcon, MagnifyingGlassIcon } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Picker } from './controls'
import FilterBar from './FilterBar'
import { filtersFor, inUse, passes, search, sorted, withCounts } from './filters'
import { KINDS, plural, STAGES } from './format'
import { Deadline, Glyph, Tile } from './Pass'

const SORTS = { soon: 'Closing soonest', new: 'Newest', title: 'A to Z' }
const USEFUL = ['kind', 'where', 'deadline', 'site']

export default function Applications({ matches, country, onStage }) {
  const [tab, setTab] = useState('all')
  const [query, setQuery] = useState('')
  const [picked, setPicked] = useState({})
  const [sort, setSort] = useState('soon')
  const tracked = matches.filter((m) => m.opportunity.stage in STAGES)
  const inStage = (list, key) => list.filter((m) => key === 'all' || m.opportunity.stage === key)

  const everyFilter = filtersFor(tracked, country).filter((f) => USEFUL.includes(f.key))
  const searched = search(tracked, query)
  const passing = searched.filter((m) => passes(m, everyFilter, picked))
  const items = sorted(inStage(passing, tab), sort)
  const total = inStage(tracked, tab).length
  const filtering = inUse(query, picked)
  const clear = () => { setQuery(''); setPicked({}) }

  return (
    <main className="page">
      <h1>My applications</h1>
      {tracked.length === 0 ? (
        <div className="empty">
          <Glyph Icon={BookmarkSimpleIcon} />
          <h2>Nothing here yet</h2>
          <p className="muted">Save an opportunity and it shows up here, so you can follow it from saved to applied.</p>
          <Button asChild variant="outline"><a href="#/">See your matches</a></Button>
        </div>
      ) : (
        <Tabs value={tab} onValueChange={setTab} className="mt-6 gap-0">
          <TabsList aria-label="Stage" className="stages">
            {Object.entries({ all: 'All', ...STAGES }).map(([key, text]) => (
              <TabsTrigger key={key} value={key} className="stage">
                {text}<b data-none={inStage(passing, key).length === 0 || undefined}>{inStage(passing, key).length}</b>
              </TabsTrigger>
            ))}
          </TabsList>
          <TabsContent value={tab} tabIndex={-1}>
            {tracked.length > 1 && (
              <FilterBar
                filters={withCounts(everyFilter, picked, inStage(searched, tab), tracked)} picked={picked} onPick={setPicked}
                query={query} onQuery={setQuery} sorts={SORTS} sort={sort} onSort={setSort}
                summary={`${filtering ? `${items.length} of ` : ''}${plural(total, 'application')}`}
                done={`Show ${plural(items.length, 'application')}`}
                onClear={filtering && items.length > 0 ? clear : undefined}
              />
            )}
            {items.length === 0 && (total > 0 ? (
              <div className="empty">
                <Glyph Icon={MagnifyingGlassIcon} />
                <h2>No results</h2>
                <Button type="button" variant="outline" onClick={clear}>Clear filters</Button>
              </div>
            ) : <p className="muted py-16 text-center">Nothing in {STAGES[tab]} yet. Change an application's stage to move it here.</p>)}
            <ul className="mt-4 grid grid-cols-1 gap-3">
              {items.map(({ opportunity: o }) => (
                <li key={o.id} className="saved-card">
                  <Tile opportunity={o} />
                  <div className="saved-text">
                    <h2><a href={`#/opportunity/${o.id}`} className="card-link">{o.title}</a></h2>
                    <p className="muted">{[o.organization, KINDS[o.kind]].filter(Boolean).join(', ')}</p>
                    {o.stage === 'saved' && o.deadline && <Deadline iso={o.deadline} />}
                  </div>
                  <Picker
                    label={`Stage of ${o.title}`}
                    value={o.stage}
                    options={{ ...STAGES, new: 'Remove' }}
                    onChange={(next) => onStage(o.id, next)}
                  />
                </li>
              ))}
            </ul>
          </TabsContent>
        </Tabs>
      )}
    </main>
  )
}
