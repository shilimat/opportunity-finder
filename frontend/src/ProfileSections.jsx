import { useRef, useState } from 'react'
import { FileTextIcon, MinusIcon, PlusIcon, XIcon } from '@phosphor-icons/react'
import { readCv } from './api'
import { AddBox, Choice, ChoiceCard, Removable, Segmented } from './controls'
import { Glyph } from './Pass'
import { KIND_ICONS } from './topics'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Input } from '@/components/ui/input'

const KIND_CARDS = [
  ['job', 'Jobs', 'Paid roles'],
  ['internship', 'Internships', 'Learn on the job'],
  ['grant', 'Grants', 'Money for a project'],
  ['scholarship', 'Scholarships', 'Money for study'],
]
const LEVELS = { learning: 'Learning', good: 'Good', expert: 'Expert' }
const DEGREES = { school: 'High school', diploma: 'Diploma', bachelor: "Bachelor's", master: "Master's", phd: 'PhD' }
const MAX_YEARS = 60
const yearsText = (n) => `${n} ${n === 1 ? 'year' : 'years'} of experience`
const WORKPLACES = { remote: 'Remote', hybrid: 'Hybrid', onsite: 'On-site' }
const WEIGHTS = { low: 'Low', medium: 'Medium', high: 'High' }

const toggle = (list, item) => (list.includes(item) ? list.filter((i) => i !== item) : [...list, item])
const lower = (s) => s.toLowerCase()

function Section({ title, hint, children }) {
  return (
    <section className="section">
      <h2>{title}</h2>
      {hint && <p className="muted">{hint}</p>}
      {children}
    </section>
  )
}

export function LookingFor({ profile, update }) {
  return (
    <Section title="Looking for" hint="Pick any. Leave all off to see everything.">
      <div className="cards">
        {KIND_CARDS.map(([kind, title, text]) => (
          <ChoiceCard
            key={kind}
            on={profile.kinds.includes(kind)}
            onClick={() => update({ kinds: toggle(profile.kinds, kind) })}
          >
            <Glyph Icon={KIND_ICONS[kind]} />
            <strong>{title}</strong>
            <span>{text}</span>
          </ChoiceCard>
        ))}
      </div>
    </Section>
  )
}

export function Country({ profile, update, catalog }) {
  return (
    <Section title="Your country" hint="Used to check which opportunities accept you.">
      {profile.country ? (
        <div className="chips">
          <Removable name={profile.country} onRemove={() => update({ country: '' })}>{profile.country}</Removable>
        </div>
      ) : (
        <AddBox
          label="Your country"
          placeholder="Choose your country"
          options={catalog.countries}
          taken={[]}
          onlyListed
          onAdd={(country) => update({ country })}
        />
      )}
    </Section>
  )
}

export function Education({ profile, update }) {
  return (
    <Section title="Highest degree" hint="Count only finished degrees. Listings that need a higher one move to your weak matches.">
      <Segmented
        label="Highest degree"
        options={DEGREES}
        value={profile.degree}
        onChange={(degree) => update({ degree })}
      />
    </Section>
  )
}

export function Experience({ profile, update }) {
  const { years } = profile
  const set = (value) => update({ years: value === null ? null : Math.min(MAX_YEARS, Math.max(0, value)) })
  return (
    <Section title="Years of experience" hint="Paid, freelance or volunteer work in your field. Enter 0 if you're just starting.">
      <div className="stepper">
        <Button type="button" variant="outline" size="icon" aria-label="One year less" disabled={!years} onClick={() => set(years - 1)}>
          <MinusIcon weight="bold" />
        </Button>
        <Input
          className="w-16 text-center"
          inputMode="numeric"
          aria-label="Years of experience"
          placeholder="–"
          maxLength={2}
          value={years ?? ''}
          onChange={(e) => {
            const digits = e.target.value.replace(/\D/g, '')
            set(digits ? Number(digits) : null)
          }}
        />
        <Button type="button" variant="outline" size="icon" aria-label="One year more" disabled={years >= MAX_YEARS} onClick={() => set((years ?? 0) + 1)}>
          <PlusIcon weight="bold" />
        </Button>
        <span className="muted">{years === 1 ? 'year' : 'years'}</span>
      </div>
    </Section>
  )
}

export function Skills({ profile, update, catalog, preview }) {
  const { skills } = profile
  const add = (name) => update({ skills: [...skills, { name, level: 'good' }] })
  const owned = skills.map((s) => lower(s.name))
  const suggested = preview.suggested_skills.filter((s) => !owned.includes(lower(s)))
  return (
    <Section title="Skills" hint="Set how well you know each one. Better-known skills count for more.">
      {skills.length > 0 && (
        <ul className="skills">
          {skills.map((skill) => (
            <li key={skill.name}>
              <span>{skill.name}</span>
              <Segmented
                label={`${skill.name} level`}
                options={LEVELS}
                value={skill.level}
                onChange={(level) =>
                  update({ skills: skills.map((s) => (s === skill ? { ...s, level } : s)) })
                }
              />
              <Button
                type="button"
                variant="ghost" size="icon" className="text-muted-foreground"
                aria-label={`Remove ${skill.name}`}
                onClick={() => update({ skills: skills.filter((s) => s !== skill) })}
              >
                <XIcon weight="bold" />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <AddBox
        label="Add a skill"
        placeholder="Add a skill"
        options={catalog.skills}
        taken={skills.map((s) => s.name)}
        onAdd={add}
      />
      {suggested.length > 0 && (
        <>
          <p className="muted small">Suggestions</p>
          <div className="chips">
            {suggested.map((name) => <Choice key={name} on={false} onClick={() => add(name)}>{name}</Choice>)}
          </div>
        </>
      )}
    </Section>
  )
}

export function Interests({ profile, update, catalog }) {
  const { interests } = profile
  const own = interests.filter((i) => !catalog.interests.includes(i))
  return (
    <Section title="Interests" hint="Topics you'd enjoy working on.">
      <div className="chips">
        {[...catalog.interests, ...own].map((topic) => (
          <Choice
            key={topic}
            on={interests.includes(topic)}
            onClick={() => update({ interests: toggle(interests, topic) })}
          >
            {topic}
          </Choice>
        ))}
      </div>
      <AddBox
        label="Add another interest"
        placeholder="Add another interest"
        options={catalog.interests}
        taken={interests}
        onAdd={(topic) => update({ interests: [...interests, topic] })}
      />
    </Section>
  )
}

function Terms({ items, onChange, label }) {
  return (
    <>
      {items.length > 0 && (
        <div className="chips">
          {items.map((item) => (
            <Removable key={item} name={item} onRemove={() => onChange(items.filter((i) => i !== item))}>
              {item}
            </Removable>
          ))}
        </div>
      )}
      <AddBox label={label} placeholder={label} taken={items} onAdd={(item) => onChange([...items, item])} />
    </>
  )
}

export function Where({ profile, update }) {
  return (
    <Section title="Where" hint="Cities apply to hybrid and on-site work.">
      <div className="chips">
        {Object.entries(WORKPLACES).map(([key, text]) => (
          <Choice
            key={key}
            on={profile.workplaces.includes(key)}
            onClick={() => update({ workplaces: toggle(profile.workplaces, key) })}
          >
            {text}
          </Choice>
        ))}
      </div>
      <Terms items={profile.cities} label="Add a city or country" onChange={(cities) => update({ cities })} />
    </Section>
  )
}

export function Priorities({ profile, update }) {
  return (
    <Section title="What matters most" hint="How much each one counts in your ranking.">
      <div className="priorities">
        {['skills', 'interests', 'location'].map((key) => (
          <div key={key}>
            <span>{key.charAt(0).toUpperCase() + key.slice(1)}</span>
            <Segmented
              label={`Importance of ${key}`}
              options={WEIGHTS}
              value={profile.weights[key]}
              onChange={(value) => update({ weights: { ...profile.weights, [key]: value } })}
            />
          </div>
        ))}
      </div>
    </Section>
  )
}

export function Hide({ profile, update }) {
  return (
    <Section title="Never show me" hint="Listings with any of these words or organizations are hidden.">
      <Terms items={profile.hidden} label="Add a word or organization" onChange={(hidden) => update({ hidden })} />
    </Section>
  )
}

export function Note({ profile, update }) {
  return (
    <Section title="Anything else?" hint="Optional. Only AI analysis uses this.">
      <Textarea
        // A new key shows the restored text after Undo.
        key={profile.note}
        aria-label="Anything else?"
        rows={3}
        maxLength={5000}
        defaultValue={profile.note}
        placeholder="I'm moving into data work and can start in June."
        onBlur={(e) => e.target.value !== profile.note && update({ note: e.target.value })}
      />
    </Section>
  )
}

export function CvImport({ profile, update }) {
  const [state, setState] = useState({}) // busy, error, found
  const file = useRef(null)

  async function upload(e) {
    const [pdf] = e.target.files
    e.target.value = ''
    if (!pdf) return
    setState({ busy: true })
    try {
      const { skills, interests, degree, years } = await readCv(pdf)
      const owned = profile.skills.map((s) => lower(s.name))
      const found = [
        ...skills
          .filter((s) => !owned.includes(lower(s.name)))
          .map((s) => ({ type: 'skill', text: `${s.name} · ${LEVELS[s.level]}`, value: s })),
        ...interests
          .filter((i) => !profile.interests.includes(i))
          .map((i) => ({ type: 'interest', text: i, value: i })),
        ...(degree && degree !== profile.degree ? [{ type: 'degree', text: DEGREES[degree], value: degree }] : []),
        ...(years !== null && years !== profile.years ? [{ type: 'years', text: yearsText(years), value: years }] : []),
      ]
      setState({ found: found.map((f) => ({ ...f, on: true })) })
    } catch (error) {
      setState({ error: error.message })
    }
  }

  function accept() {
    const picked = (type) => state.found.filter((f) => f.on && f.type === type).map((f) => f.value)
    update({
      skills: [...profile.skills, ...picked('skill')],
      interests: [...new Set([...profile.interests, ...picked('interest')])],
      degree: picked('degree')[0] ?? profile.degree,
      years: picked('years')[0] ?? profile.years,
    })
    setState({})
  }

  const flip = (item) =>
    setState({ found: state.found.map((f) => (f === item ? { ...f, on: !f.on } : f)) })

  return (
    <section className="section cv">
      <div className="cv-head">
        <Glyph Icon={FileTextIcon} />
        <div>
          <strong>Start from your CV</strong>
          <p className="muted">Claude reads the PDF and suggests entries for you to confirm. The app doesn't keep the file.</p>
        </div>
        <Button type="button" variant="outline" disabled={state.busy} onClick={() => file.current.click()}>
          {state.busy ? 'Reading…' : 'Choose PDF'}
        </Button>
        <input ref={file} type="file" accept="application/pdf" hidden onChange={upload} />
      </div>
      {state.error && <p role="alert" className="error">{state.error}</p>}
      {state.found?.length === 0 && <p role="status">Nothing new found in that CV.</p>}
      {state.found?.length > 0 && (
        <>
          <p>Turn off anything that isn't right, then add the rest.</p>
          <div className="chips">
            {state.found.map((item) => (
              <Choice key={`${item.type}${item.text}`} on={item.on} onClick={() => flip(item)}>{item.text}</Choice>
            ))}
          </div>
          <div className="actions">
            <Button type="button" onClick={accept}>Add to profile</Button>
            <Button type="button" variant="outline" onClick={() => setState({})}>Discard</Button>
          </div>
        </>
      )}
    </section>
  )
}
