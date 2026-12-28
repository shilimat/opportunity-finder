import { useEffect, useState } from 'react'
import {
  BookmarkSimpleIcon, CalendarBlankIcon, ChatCircleIcon, GlobeHemisphereWestIcon, GraduationCapIcon, MoonIcon, PaperPlaneTiltIcon,
  QuestionIcon, SunIcon,
} from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { getShowcase } from './api'
import { Brand, Choice, Picker } from './controls'
import { KINDS, STAGES } from './format'
import { useTitle } from './hooks'
import { clearPicked, getLooking, setLooking, setPicked } from './picked'
import { Deadline, Glyph, Tile } from './Pass'

const LOOKING_FOR = { scholarship: 'Scholarships', grant: 'Grants', job: 'Jobs', internship: 'Internships' }

const JOB_SITES = ['Himalayas', 'We Work Remotely', 'Remotive', 'Arbeitnow', 'UN Careers', 'African Union']
const STUDY_SITES = ['Opportunity Desk', 'Opportunities Circle', 'Opportunities For Africans', 'Opportunities for Youth', 'Scholars4Dev']

const ACCEPTS = {
  yes: [GlobeHemisphereWestIcon, (country) => `Open to ${country}`],
  unknown: [QuestionIcon, (country) => `Check if ${country} is accepted`],
}

function Listing({ listing: o, country }) {
  const [Icon, text] = ACCEPTS[o.access] ?? ACCEPTS.unknown
  return (
    <li className="paper">
      <Card className="pass">
        <div className="demo-card">
          <Tile opportunity={o} />
          <div className="min-w-0">
            <a href={`#/listing/${o.id}`} onClick={() => setPicked(o)}>{o.title}</a>
            <span className="muted">{KINDS[o.kind]} from {o.source}</span>
          </div>
        </div>
        <div className="pass-stub flex items-center">
          <span className={o.access === 'yes' ? 'demo-open' : 'demo-open muted'}>
            <Icon className={o.access === 'yes' ? 'yes' : ''} />{text(country)}
          </span>
          <Deadline iso={o.deadline} />
        </div>
      </Card>
    </li>
  )
}

/** Current listings from the built-in sites, for the country and kinds the visitor picks. */
function Demo() {
  const [country, setCountry] = useState(() => getLooking().country ?? 'Ethiopia')
  const [kinds, setKinds] = useState(() => getLooking().kinds ?? ['scholarship', 'grant', 'job'])
  const [found, setFound] = useState(null) // { listings, countries, country }
  const [error, setError] = useState('')

  useEffect(() => {
    let current = true
    getShowcase(country, kinds).then(
      (data) => {
        if (!current) return
        setFound({ ...data, country })
        setError('')
      },
      (e) => current && setError(e.message),
    )
    return () => {
      current = false
    }
  }, [country, kinds])

  function toggle(kind) {
    const next = Object.keys(LOOKING_FOR).filter((k) => (k === kind) !== kinds.includes(k))
    if (!next.length) return // at least one stays on
    setKinds(next)
    setLooking({ kinds: next })
  }
  const countries = found?.countries ?? [country]

  return (
    <section className="demo" aria-label="Current listings">
      <div className="demo-ask">
        <div className="flex items-center gap-3">
          <span>I live in</span>
          <Picker label="Country" value={country} options={Object.fromEntries(countries.map((c) => [c, c]))} onChange={(next) => { setCountry(next); setLooking({ country: next }) }} />
        </div>
        <div role="group" aria-label="Looking for" className="flex flex-wrap gap-2">
          {Object.entries(LOOKING_FOR).map(([kind, name]) => (
            <Choice key={kind} on={kinds.includes(kind)} onClick={() => toggle(kind)}>{name}</Choice>
          ))}
        </div>
      </div>
      {error ? (
        <p role="alert" className="demo-note muted">The listings couldn’t be loaded. {error}</p>
      ) : !found ? (
        <div className="demo-list" role="status" aria-label="Reading the sites">
          {[0, 1, 2].map((n) => <Skeleton key={n} className="demo-wait" />)}
        </div>
      ) : found.listings.length === 0 ? (
        <p role="status" className="demo-note muted">Nothing to show for this right now. Try another country or kind.</p>
      ) : (
        <ul className="demo-list">
          {found.listings.map((o) => <Listing key={o.id} listing={o} country={found.country} />)}
        </ul>
      )}
    </section>
  )
}

const CHECKS = [
  [GlobeHemisphereWestIcon, 'Who can apply', 'It looks for the countries each listing accepts. When a listing doesn’t say, you’re told to check.'],
  [GraduationCapIcon, 'What they ask for', 'The degree and years of experience they want are compared with yours, so you see what you don’t meet yet.'],
  [CalendarBlankIcon, 'How long you have', 'Deadlines show the days left, and one click narrows the list to what closes in the next 30 days.'],
]

const STEPS = [
  [BookmarkSimpleIcon, STAGES.saved, 'You want to apply'],
  [PaperPlaneTiltIcon, STAGES.applied, 'Sent, waiting to hear'],
  [ChatCircleIcon, STAGES.interview, 'They want to talk'],
]

export default function Landing({ themeState: [theme, toggleTheme], deleted }) {
  const dark = theme === 'dark'
  useTitle('')
  useEffect(clearPicked, []) // back here without signing in
  return (
    <div className="landing">
      <header className="top">
        <div>
          <Brand />
          <div className="top-actions">
            <Button type="button" variant="ghost" size="icon" className="text-muted-foreground" aria-label={dark ? 'Light theme' : 'Dark theme'} onClick={toggleTheme}>
              {dark ? <SunIcon /> : <MoonIcon />}
            </Button>
            <Button asChild variant="outline"><a href="#/sign-in">Sign in</a></Button>
          </div>
        </div>
      </header>
      {deleted && <p role="status" className="banner mx-auto max-w-fit">Your account and everything in it were deleted.</p>}

      <main>
        <div className="hero">
          <div>
            <h1>Jobs, scholarships and grants that are open to your country</h1>
            <p>
              Plenty of “worldwide” listings turn out not to be. Opportunity Finder reads the sites for you, checks who
              each listing accepts, and puts the ones that fit you first.
            </p>
            <Button asChild size="lg"><a href="#/sign-up">Create an account</a></Button>
          </div>
          <Demo />
        </div>

        <section className="band">
          <h2>Checked before you spend an evening applying</h2>
          <div className="paper still">
            <ul className="wide-pass">
              {CHECKS.map(([Icon, title, text]) => (
                <li key={title}>
                  <Glyph Icon={Icon} />
                  <h3>{title}</h3>
                  <p className="muted">{text}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="band pair">
          <div>
            <h2>Follow each application to the end</h2>
            <p className="muted">
              Save what you like and move it along as things happen, from saved to applied to interview. Keep your notes
              with it, so names, questions and what you sent are in one place.
            </p>
          </div>
          <ul className="tracked">
            {STEPS.map(([Icon, stage, text]) => (
              <li key={stage}>
                <Glyph Icon={Icon} className="small" />
                <strong>{stage}</strong>
                <span className="muted">{text}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="band pair">
          <div>
            <h2>Eleven sites from the start, plus any you add</h2>
            <p className="muted">
              Choosing your country can add more. You can also paste a link to a listings page or feed you already follow.
            </p>
          </div>
          <dl className="sources">
            <div><dt>Jobs</dt><dd>{JOB_SITES.join(', ')}</dd></div>
            <div><dt>Scholarships, grants and internships</dt><dd>{STUDY_SITES.join(', ')}</dd></div>
          </dl>
        </section>

        <section className="closing">
          <h2>See what’s open to you</h2>
          <p className="muted">Answer a few questions about what you want and what you know. Your matches come next.</p>
          <Button asChild size="lg"><a href="#/sign-up">Create an account</a></Button>
        </section>
      </main>
    </div>
  )
}
