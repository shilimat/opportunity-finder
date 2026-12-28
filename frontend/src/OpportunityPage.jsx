import { useEffect, useRef, useState } from 'react'
import { ArrowLeftIcon, ArrowUpRightIcon, CheckCircleIcon, MinusCircleIcon, SparkleIcon } from '@phosphor-icons/react'
import { Picker } from './controls'
import { KINDS, place, STAGES } from './format'
import { Deadline, Facts, Meter, Tile } from './Pass'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'

const AI_FITS = { strong: 'Strong fit', possible: 'Possible fit', weak: 'Weak fit' }

function Points({ title, items }) {
  if (items.length === 0) return null
  return (
    <>
      <h3>{title}</h3>
      <ul className="points">{items.map((item, i) => <li key={i}>{item}</li>)}</ul>
    </>
  )
}

function Analysis({ state, onAnalyze }) {
  const result = state?.result
  return (
    <section className="section">
      <div className="split">
        <h2>{result ? AI_FITS[result.fit] : 'AI analysis'}</h2>
        {!result && (
          <Button type="button" variant="outline" onClick={onAnalyze} disabled={state?.busy}>
            <SparkleIcon />
            {state?.busy ? 'Analyzing…' : state?.error ? 'Try again' : 'Analyze fit'}
          </Button>
        )}
      </div>
      {result ? (
        <>
          <p>{result.summary}</p>
          <Points title="Strengths" items={result.strengths} />
          <Points title="Gaps" items={result.gaps} />
          <h3>Next step</h3>
          <p>{result.next_step}</p>
        </>
      ) : state?.error ? (
        <p role="alert" className="error">{state.error}</p>
      ) : (
        <p className="muted">Claude compares this listing with your profile in more depth and suggests a next step.</p>
      )}
    </section>
  )
}

/** Listings arrive as plain lines. Bullets and short questions or labels get their shape back. */
function Description({ text }) {
  const blocks = []
  for (const line of text.split('\n')) {
    if (!line.trim()) continue
    if (line.startsWith('• ')) {
      if (Array.isArray(blocks.at(-1))) blocks.at(-1).push(line.slice(2))
      else blocks.push([line.slice(2)])
    } else blocks.push(line)
  }
  return (
    <div className="description">
      {blocks.map((block, i) =>
        Array.isArray(block) ? <ul key={i} className="points">{block.map((item, n) => <li key={n}>{item}</li>)}</ul>
        : <p key={i} className={block.length < 80 && /[:?]$/.test(block) ? 'font-semibold' : undefined}>{block}</p>,
      )}
    </div>
  )
}

/** Everything about one opportunity, on a page of its own. */
export default function OpportunityPage({ match, back, profileState, onStage, onNotes, analysis, onAnalyze }) {
  const { opportunity: o, fit, checks, missing } = match
  const [opened, setOpened] = useState(false)
  const heading = useRef()
  const tracked = o.stage in STAGES
  const askApplied = opened && (o.stage === 'new' || o.stage === 'saved')
  const { profile, update } = profileState

  const apply = (
    <Button asChild>
      <a href={o.url} target="_blank" rel="noreferrer" onClick={() => setOpened(true)}>
        Apply on site
        <ArrowUpRightIcon weight="bold" />
      </a>
    </Button>
  )
  const applied = askApplied && (
    <p className="banner" role="status">
      Did you apply?{' '}
      <button type="button" className="link" onClick={() => onStage(o.id, 'applied')}>Yes, mark as applied</button>
    </p>
  )

  // Screen readers and the keyboard start at the title, like on any new page.
  useEffect(() => heading.current.focus({ preventScroll: true }), [])

  return (
    <main className="page detail">
      <a href={back.href} className="back"><ArrowLeftIcon weight="bold" />{back.text}</a>

      <header>
        <div className="mb-4 flex items-center gap-3">
          <Tile opportunity={o} />
          <span className="muted">{KINDS[o.kind]}</span>
        </div>
        <h1 ref={heading} tabIndex={-1}>{o.title}</h1>
        <p className="muted mt-1">{[o.organization, place(o.location)].filter(Boolean).join(', ') || o.source}</p>
        <div className="mt-4 grid gap-4">
          <Facts match={match} country={profile.country} />
          <Deadline iso={o.deadline} />
        </div>
        <div className="actions">
          {apply}
          {tracked ? (
            <Picker label="Stage" value={o.stage} options={STAGES} onChange={(stage) => onStage(o.id, stage)} />
          ) : (
            <>
              <Button type="button" variant="outline" onClick={() => onStage(o.id, 'saved')}>Save</Button>
              {o.stage === 'dismissed' ? (
                <span className="muted">Marked “Not for me”</span>
              ) : (
                <Button type="button" variant="outline" onClick={() => onStage(o.id, 'dismissed')}>Not for me</Button>
              )}
            </>
          )}
        </div>
        {applied}
      </header>

      <section className="section">
        <div className="split">
          <h2>How it fits</h2>
          <Meter fit={fit} />
        </div>
        {!fit && <p className="muted"><a href="#/settings/profile" className="link">Fill in your profile</a> to see how this matches.</p>}
        <ul className="checks">
          {checks.map((check) => (
            <li key={check.text}>
              {check.ok ? <CheckCircleIcon size={20} className="yes" /> : <MinusCircleIcon size={20} className="no" />}
              {check.text}
            </li>
          ))}
        </ul>
        {missing.length > 0 && (
          <>
            <h3>Also asks for</h3>
            <p className="muted">Know any of these? Add it to your profile.</p>
            <div className="chips">
              {missing.map((name) => (
                <Button
                  key={name}
                  type="button"
                  variant="outline"
                  disabled={profile.skills.some((s) => s.name === name)}
                  onClick={() => update({ skills: [...profile.skills, { name, level: 'good' }] })}
                >
                  I know {name}
                </Button>
              ))}
            </div>
          </>
        )}
      </section>

      {o.description && (
        <section className="section">
          <h2>About</h2>
          <Description text={o.description} />
          <p className="muted small">
            Found on <a href={o.url} target="_blank" rel="noreferrer" className="link">{o.source}</a>
          </p>
          {o.description.length > 1000 && <div className="actions">{apply}</div>}
        </section>
      )}

      <Analysis state={analysis} onAnalyze={onAnalyze} />

      {tracked && (
        <section className="section">
          <h2>Notes</h2>
          <Textarea
            aria-label="Notes"
            rows={4}
            maxLength={5000}
            defaultValue={o.notes}
            placeholder="Contacts, questions, what you sent"
            onBlur={(e) => e.target.value !== o.notes && onNotes(o.id, e.target.value)}
          />
        </section>
      )}
    </main>
  )
}
