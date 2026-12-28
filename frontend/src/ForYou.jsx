import { useState } from 'react'
import { ArrowsClockwiseIcon, BookmarkSimpleIcon, CheckCircleIcon, CheckIcon, ClockCountdownIcon, EyeSlashIcon, GlobeHemisphereWestIcon, MagnifyingGlassIcon, TargetIcon } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter } from '@/components/ui/card'
import { Toggle } from '@/components/ui/toggle'
import { Hint } from './controls'
import FilterBar from './FilterBar'
import { filtersFor, inUse, passes, search, sorted, withCounts } from './filters'
import { KINDS, place, plural } from './format'
import { Deadline, Facts, Glyph, Meter, Tile } from './Pass'

const PAGE_SIZE = 24
const SORTS = { best: 'Best match', soon: 'Closing soonest', new: 'Newest' }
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
  const [picked, setPicked] = useState({}) // filter -> its chosen options
  const [order, setOrder] = useState(null) // until they choose, it depends on the filters
  const [showWeak, setShowWeak] = useState(false)
  const [limit, setLimit] = useState(PAGE_SIZE)

  const fresh = matches.filter((m) => m.opportunity.stage === 'new' && !m.excluded)
  const rated = fresh.some((m) => m.fit)
  const { skills, interests, workplaces, cities } = profile
  const compared = [skills, interests, workplaces, cities].some((answers) => answers.length > 0)
  const best = fresh.filter((m) => m.fit !== 'weak')

  const everyFilter = filtersFor(fresh, country)
  const searched = search(fresh, query)
  // Weak matches stay out until they are asked for.
  const visible = (m) => showWeak || m.fit !== 'weak' || picked.fit?.includes('weak')
  const passing = searched.filter((m) => passes(m, everyFilter, picked))
  const sort = order ?? (['7', '30'].includes(picked.deadline?.[0]) ? 'soon' : 'best')
  const shown = sorted(passing.filter(visible), sort)
  const weak = passing.filter((m) => m.fit === 'weak')
  const filters = withCounts(everyFilter, picked, searched, fresh, (m, key) => key === 'fit' || visible(m))
  const pick = (next) => { setPicked(next); setLimit(PAGE_SIZE) }
  const filtering = inUse(query, picked)
  const clear = () => { setQuery(''); pick({}) }

  // The three cards on top are shortcuts to these filters.
  const quick = (key, option) => {
    const { test } = everyFilter.find((f) => f.key === key).options.find((o) => o.key === option)
    const on = picked[key]?.length === 1 && picked[key][0] === option
    return { count: best.filter(test).length, on, onChange: () => pick({ ...picked, [key]: on ? [] : [option] }) }
  }
  const strong = quick('fit', 'strong')
  const lacks = [
    !country && 'country', !skills.length && 'skills', !profile.degree && 'degree', profile.years === null && 'years of experience',
  ].filter(Boolean)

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
            {compared && <Quick Icon={TargetIcon} {...strong} text={strong.count === 1 ? 'Strong match' : 'Strong matches'} />}
            <Quick Icon={ClockCountdownIcon} {...quick('deadline', '30')} text="Closing in 30 days" />
            {country && <Quick Icon={GlobeHemisphereWestIcon} {...quick('access', 'yes')} text={`Open to ${country}`} />}
          </div>
        )}
      </header>

      {lacks.length > 0 && (
        <p className="banner">
          <a href="#/settings/profile" className="link">Add your {list(lacks)}</a> to see which listings {country ? 'fit you' : 'accept you and fit you'}.
        </p>
      )}

      {fresh.length > 0 && (
        <FilterBar
          filters={filters} picked={picked} onPick={pick}
          query={query} onQuery={(text) => { setQuery(text); setLimit(PAGE_SIZE) }}
          sorts={SORTS} sort={sort} onSort={setOrder} done={`Show ${plural(shown.length, 'opportunity', 'opportunities')}`}
          summary={`${filtering ? `${shown.length} of ` : ''}${plural(fresh.filter(visible).length, 'opportunity', 'opportunities')}`}
          onClear={filtering && shown.length > 0 ? clear : undefined}
        />
      )}

      <div>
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
        {shown.length === 0 && (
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
          {weak.length > 0 && !picked.fit?.length && shown.length <= limit && (
            <Button type="button" variant="outline" onClick={() => setShowWeak(!showWeak)}>
              {showWeak ? 'Hide weak matches' : `Show ${plural(weak.length, 'weak match', 'weak matches')}`}
            </Button>
          )}
        </div>
      </div>
    </main>
  )
}
