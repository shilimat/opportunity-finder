import { CalendarBlankIcon, CheckCircleIcon, GlobeHemisphereWestIcon, GraduationCapIcon, MoneyIcon, ProhibitIcon, QuestionIcon, SuitcaseSimpleIcon } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'
import { daysLeft, deadlineParts, FITS } from './format'
import { topicIcon } from './topics'

/** A small raised square that holds an icon. */
export function Glyph({ Icon, className }) {
  return <span className={cn('glyph', className)}><Icon aria-hidden="true" /></span>
}

/** The icon for this kind of work. */
export function Tile({ opportunity, className }) {
  return <Glyph Icon={topicIcon(opportunity)} className={className} />
}

const BARS = { strong: 3, good: 2, weak: 1 }

/** How well it fits, like signal strength. */
export function Meter({ fit, label }) {
  if (!fit) return null
  return (
    <span className={`meter ${fit}`}>
      <svg viewBox="0 0 18 16" width="18" height="16" aria-hidden="true">
        {[0, 1, 2].map((i) => (
          <rect key={i} x={i * 6.5} y={10 - i * 5} width="5" height={6 + i * 5} rx="1.75" opacity={i < BARS[fit] ? 1 : 0.22} />
        ))}
      </svg>
      {label ?? FITS[fit]}
    </span>
  )
}

/** The deadline, with the time left when there is one. */
export function Deadline({ iso }) {
  if (!iso) return <span className="when muted">No deadline listed</span>
  const days = daysLeft(iso)
  const { date, left } = deadlineParts(iso)
  return (
    <span className={`when ${days >= 0 && days <= 7 ? 'urgent' : ''}`}>
      <CalendarBlankIcon aria-hidden="true" />
      <span><span className="sr-only">Deadline </span>{date}, {left}</span>
    </span>
  )
}

const ACCESS = {
  yes: { Icon: GlobeHemisphereWestIcon, className: 'met', text: (country) => `Open to ${country}` },
  no: { Icon: ProhibitIcon, className: 'muted', text: (country) => `Not open to ${country}` },
  unknown: { Icon: QuestionIcon, className: 'muted', text: (country) => `Check if ${country} is accepted` },
}
const NEEDS = { degree: GraduationCapIcon, years: SuitcaseSimpleIcon }

/** Pay, what it asks for, and whether your country is accepted. */
export function Facts({ match, country }) {
  const { opportunity: o, needs } = match
  const access = ACCESS[match.access]
  if (!o.pay && needs.length === 0 && !access) return null
  return (
    <ul className="facts">
      {o.pay && <li><MoneyIcon />{o.pay}</li>}
      {access && <li className={access.className}><access.Icon />{access.text(country)}</li>}
      {needs.map(({ kind, text, ok }) => {
        const Icon = ok ? CheckCircleIcon : NEEDS[kind]
        return (
          <li key={kind} className={ok ? 'met' : ok === false ? 'unmet' : ''}>
            <Icon />
            {text}
            {ok === false && <span className="sr-only"> (you don't meet this)</span>}
          </li>
        )
      })}
    </ul>
  )
}
