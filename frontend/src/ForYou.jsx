import { useState } from 'react'
import { ArrowsClockwiseIcon, BookmarkSimpleIcon, CheckCircleIcon, CheckIcon, ClockCountdownIcon, EyeSlashIcon, GlobeHemisphereWestIcon, MagnifyingGlassIcon, TargetIcon } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter } from '@/components/ui/card'
import { InputGroup, InputGroupAddon, InputGroupInput } from '@/components/ui/input-group'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Toggle } from '@/components/ui/toggle'
import { Hint } from './controls'
import { daysLeft, KIND_TABS, KINDS, place, plural } from './format'
import { Deadline, Facts, Glyph, Meter, Tile } from './Pass'

const PAGE_SIZE = 24
const SOON_DAYS = 30
const FEW = 10 // fewer matches than this gets a tip on finding more
const list = (words) => [words.slice(0, -1).join(', '), words.at(-1)].filter(Boolean).join(' and ')

function MatchCard({ match, country, onStage }) {
  const { opportunity: o, fit, why, missing } = match
  return (
    <div className="paper h-full">
      <Card className="pass">
        <div className="pass-top">
          <Tile opportunity={o} />
          <span className="muted">{KINDS[o.kind]}</span>
        </div>
        <CardContent className="flex flex-1 flex-col gap-3 pt-3 pb-5">
          <div>
            <h2 className="line-clamp-2 text-[19px] leading-snug wrap-anywhere">
              <a href={`#/opportunity/${o.id}`} className="card-link">{o.title}</a>
            </h2>
            {(o.organization || o.location) && (
              <p className="mt-1 truncate text-muted-foreground">{[o.organization, place(o.location)].filter(Boolean).join(', ')}</p>
            )}
          </div>
          <p className="line-clamp-2">{why ? `${why}.` : !fit && o.description.slice(0, 200)}</p>
          {missing.length > 0 && <p className="-mt-2 truncate text-muted-foreground">Missing: {missing.slice(0, 4).join(', ')}</p>}
          <div className="mt-auto"><Facts match={match} country={country} /></div>
        </CardContent>
        <CardFooter className="pass-stub">
          <Deadline iso={o.deadline} />
          <Meter fit={fit} />
        </CardFooter>
      </Card>
      <div className="pass-actions">
        <Hint text="Not for me">
          <Button type="button" variant="ghost" size="icon" aria-label={`Not for me: ${o.title}`} onClick={() => onStage(o.id, 'dismissed')}>
            <EyeSlashIcon /><span aria-hidden="true">Not for me</span>
          </Button>
        </Hint>
        <Hint text="Save">
          <Button type="button" variant="ghost" size="icon" aria-label={`Save: ${o.title}`} onClick={() => onStage(o.id, 'saved')}>
            <BookmarkSimpleIcon /><span aria-hidden="true">Save</span>
          </Button>
        </Hint>
      </div>
    </div>
  )
}

function Quick({ on, onChange, Icon, count, text }) {
  return (
    <Toggle variant="outline" pressed={on} onPressedChange={onChange} className="quick">
      <Glyph Icon={Icon} />
      <span>
        <b>{count}</b>
        <span>{text}</span>
      </span>
      {on && <CheckCircleIcon weight="fill" className="quick-on" />}
    </Toggle>
  )
}

export default function ForYou({ matches, profile, onStage, checking, onCheck }) {
  const { country } = profile
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState('all')
  const [quick, setQuick] = useState([]) // strong, soon, open
  const [showWeak, setShowWeak] = useState(false)
  const [limit, setLimit] = useState(PAGE_SIZE)

  const fresh = matches.filter((m) => m.opportunity.stage === 'new' && !m.excluded)
  const rated = fresh.some((m) => m.fit)
  const { skills, interests, workplaces, cities } = profile
  const compared = [skills, interests, workplaces, cities].some((answers) => answers.length > 0)
  const best = fresh.filter((m) => m.fit !== 'weak')
  const tests = {
    strong: (m) => m.fit === 'strong',
    soon: (m) => {
      const days = daysLeft(m.opportunity.deadline)
      return days !== null && days >= 0 && days <= SOON_DAYS
    },
    open: (m) => m.access === 'yes',
  }
  const count = (key) => best.filter(tests[key]).length
  const flip = (key) => () => setQuick(quick.includes(key) ? quick.filter((k) => k !== key) : [...quick, key])

  const kinds = [...new Set((showWeak ? fresh : best).map((m) => m.opportunity.kind))].sort()
  const activeKind = kinds.includes(kind) ? kind : 'all'
  const words = query.toLowerCase().split(/\s+/)
  const filtered = fresh.filter((m) => {
    const o = m.opportunity
    const text = [o.title, o.organization, o.location, o.description].join(' ').toLowerCase()
    return quick.every((key) => tests[key](m)) && words.every((w) => text.includes(w))
  })
  if (quick.includes('soon')) filtered.sort((x, y) => x.opportunity.deadline.localeCompare(y.opportunity.deadline))
  const ofKind = (key, list) => list.filter((m) => key === 'all' || m.opportunity.kind === key)
  const found = ofKind(activeKind, filtered)
  const weak = found.filter((m) => m.fit === 'weak')
  const shown = showWeak ? found : found.filter((m) => m.fit !== 'weak')
  const filtering = Boolean(query) || activeKind !== 'all' || quick.length > 0
  const lacks = [
    !country && 'country', !skills.length && 'skills', !profile.degree && 'degree', profile.years === null && 'years of experience',
  ].filter(Boolean)
  const clear = () => { setQuery(''); setKind('all'); setQuick([]) }

  return (
    <main className="page">
      <header>
        <div className="matches-top">
          <div>
            <h1>
              {checking && best.length === 0 ? 'Looking for opportunities…'
              : compared ? `${plural(best.length, 'match', 'matches')} for you`
              : plural(best.length, 'opportunity', 'opportunities')}
            </h1>
            <a href="#/settings/profile" className="link mt-1 inline-block">Adjust what you see</a>
          </div>
          <Button type="button" size="lg" onClick={onCheck} disabled={checking}>
            <ArrowsClockwiseIcon weight="bold" className={checking ? 'spin' : ''} />
            {checking ? 'Checking sites…' : 'Check for new'}
          </Button>
        </div>
        {rated && (
          <div role="group" aria-label="Quick filters" className="quick-row">
            {compared && <Quick Icon={TargetIcon} count={count('strong')} text={count('strong') === 1 ? 'Strong match' : 'Strong matches'} on={quick.includes('strong')} onChange={flip('strong')} />}
            <Quick Icon={ClockCountdownIcon} count={count('soon')} text={`Closing in ${SOON_DAYS} days`} on={quick.includes('soon')} onChange={flip('soon')} />
            {country && <Quick Icon={GlobeHemisphereWestIcon} count={count('open')} text={`Open to ${country}`} on={quick.includes('open')} onChange={flip('open')} />}
          </div>
        )}
      </header>

      {lacks.length > 0 && (
        <p className="banner">
          <a href="#/settings/profile" className="link">Add your {list(lacks)}</a> to see which listings {country ? 'fit you' : 'accept you and fit you'}.
        </p>
      )}

      <Tabs value={activeKind} onValueChange={setKind} className="mt-6 gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <TabsList aria-label="Type" className="no-scrollbar max-w-full justify-start overflow-x-auto rounded-full p-1 group-data-horizontal/tabs:h-10">
            {['all', ...kinds].map((key) => (
              <TabsTrigger key={key} value={key} className="flex-none rounded-full px-3.5 data-active:bg-card">
                {KIND_TABS[key]}
                <span className="text-muted-foreground tabular-nums">
                  {ofKind(key, filtered).filter((m) => showWeak || m.fit !== 'weak').length}
                </span>
              </TabsTrigger>
            ))}
          </TabsList>
          <InputGroup className="h-10 w-full rounded-full bg-card md:w-64">
            <InputGroupInput type="search" aria-label="Search" placeholder="Search these" value={query} onChange={(e) => setQuery(e.target.value)} />
            <InputGroupAddon><MagnifyingGlassIcon weight="bold" /></InputGroupAddon>
          </InputGroup>
        </div>

        <TabsContent value={activeKind} tabIndex={-1}>
          {checking && best.length > 0 && <p role="status" className="muted mb-4">Still looking. More may show up in a moment.</p>}
          {!checking && compared && !filtering && !showWeak && best.length < FEW && (
            <p className="banner mt-0 mb-4">
              {best.length === 0 ? 'Nothing fits well yet.' : 'Only a few fit well so far.'}{' '}
              <a href="#/settings/profile" className="link">Add more skills or interests</a> to find more
              {weak.length > 0 && (
                <>, or <button type="button" className="link" onClick={() => setShowWeak(true)}>look through {plural(weak.length, 'weak match', 'weak matches')}</button></>
              )}.
            </p>
          )}
          {shown.length > 0 && (
            <ul className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {shown.slice(0, limit).map((m) => (
                <li key={m.opportunity.id}><MatchCard match={m} country={country} onStage={onStage} /></li>
              ))}
            </ul>
          )}
          {found.length === 0 && (
            <div className="empty">
              {filtering ? (
                <>
                  <Glyph Icon={MagnifyingGlassIcon} />
                  <h2>No results</h2>
                  <Button type="button" variant="outline" onClick={clear}>Clear filters</Button>
                </>
              ) : checking ? (
                <>
                  <h2>Finding opportunities…</h2>
                  <p className="muted">Reading your sites. This can take up to a minute.</p>
                </>
              ) : (
                <>
                  <Glyph Icon={CheckIcon} />
                  <h2>You're all caught up</h2>
                  <p className="muted">Add another site or widen your profile to see more.</p>
                  <Button asChild variant="outline"><a href="#/settings/sites">Add a site</a></Button>
                </>
              )}
            </div>
          )}
          <div className="mt-6 flex justify-center gap-2">
            {shown.length > limit && (
              <Button type="button" variant="outline" onClick={() => setLimit(limit + PAGE_SIZE)}>Show more</Button>
            )}
            {weak.length > 0 && shown.length <= limit && (
              <Button type="button" variant="outline" onClick={() => setShowWeak(!showWeak)}>
                {showWeak ? 'Hide weak matches' : `Show ${plural(weak.length, 'weak match', 'weak matches')}`}
              </Button>
            )}
          </div>
        </TabsContent>
      </Tabs>
    </main>
  )
}
