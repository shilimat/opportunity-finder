import { useState } from 'react'
import { BookmarkSimpleIcon } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Picker } from './controls'
import { KINDS, STAGES } from './format'
import { Deadline, Glyph, Tile } from './Pass'

export default function Applications({ matches, onStage }) {
  const [tab, setTab] = useState('all')
  const tracked = matches.map((m) => m.opportunity).filter((o) => o.stage in STAGES)
  // Nearest deadline first; no deadline goes last.
  tracked.sort((a, b) => (a.deadline ?? '9999').localeCompare(b.deadline ?? '9999'))
  const inTab = (key) => tracked.filter((o) => key === 'all' || o.stage === key)
  const items = inTab(tab)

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
        <Tabs value={tab} onValueChange={setTab} className="mt-6 gap-4">
          <TabsList aria-label="Stage" className="no-scrollbar max-w-full justify-start overflow-x-auto rounded-full p-1 group-data-horizontal/tabs:h-10">
            {Object.entries({ all: 'All', ...STAGES }).map(([key, text]) => (
              <TabsTrigger key={key} value={key} className="flex-none rounded-full px-3.5 data-active:bg-card">
                {text}<span className="text-muted-foreground tabular-nums">{inTab(key).length}</span>
              </TabsTrigger>
            ))}
          </TabsList>
          <TabsContent value={tab} tabIndex={-1}>
            {items.length === 0 && <p className="muted py-16 text-center">Nothing in {STAGES[tab]} yet. Change an application's stage to move it here.</p>}
            <ul className="grid grid-cols-1 gap-3">
              {items.map((o) => (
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
