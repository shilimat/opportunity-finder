import { daysLeft, FITS, KIND_TABS } from './format'

const isWork = (m) => ['job', 'internship'].includes(m.opportunity.kind)
const closesWithin = (days) => (m) => {
  const left = daysLeft(m.opportunity.deadline)
  return left !== null && left >= 0 && left <= days
}
const option = (key, label, test) => ({ key, label, test })

/** Every filter, with its choices. Choices within one filter widen it, different filters narrow each other. */
export function filtersFor(matches, country) {
  const kinds = Object.entries(KIND_TABS).filter(([key]) => key !== 'all')
  const sites = [...new Set(matches.map((m) => m.opportunity.source))].sort((x, y) => x.localeCompare(y))
  return [
    { key: 'kind', label: 'Type', options: kinds.map(([key, label]) => option(key, label, (m) => m.opportunity.kind === key)) },
    {
      key: 'where', label: 'Place', options: [
        option('remote', 'Remote', (m) => m.where === 'remote'),
        option('home', `In ${country}`, (m) => m.where === 'home'),
        option('abroad', country ? 'In another country' : 'On site', (m) => m.where === 'abroad'),
        option('unsaid', 'Not stated', (m) => !m.where),
      ],
    },
    {
      key: 'access', label: 'Who can apply', options: [
        option('yes', `Open to ${country}`, (m) => m.access === 'yes'),
        option('unknown', 'Not clear, check first', (m) => m.access === 'unknown'),
        option('no', `Not open to ${country}`, (m) => m.access === 'no'),
      ],
    },
    { key: 'fit', label: 'Match', options: Object.entries(FITS).map(([key, label]) => option(key, label, (m) => m.fit === key)) },
    {
      key: 'deadline', label: 'Deadline', single: 'Any time', options: [
        option('7', 'In the next 7 days', closesWithin(7)),
        option('30', 'In the next 30 days', closesWithin(30)),
        option('unsaid', 'Not listed', (m) => !m.opportunity.deadline),
      ],
    },
    {
      key: 'years', label: 'Experience', options: [
        option('low', 'Up to 2 years', (m) => m.years !== null && m.years <= 2),
        option('mid', '3 to 5 years', (m) => m.years >= 3 && m.years <= 5),
        option('high', '6 years or more', (m) => m.years >= 6),
        option('unsaid', 'Not stated', (m) => isWork(m) && m.years === null),
      ],
    },
    {
      key: 'pay', label: 'Pay', options: [
        option('stated', 'Shows the pay', (m) => m.opportunity.pay && m.opportunity.pay !== 'Unpaid'),
        option('unpaid', 'Unpaid', (m) => m.opportunity.pay === 'Unpaid'),
        option('unsaid', 'Not stated', (m) => isWork(m) && !m.opportunity.pay),
      ],
    },
    { key: 'site', label: 'Site', options: sites.map((name) => option(name, name, (m) => m.opportunity.source === name)) },
  ]
}

/** Does this match pass every filter in use, leaving one out? That one's own choices are counted this way. */
export const passes = (m, filters, picked, except) =>
  filters.every(({ key, options }) =>
    key === except || !picked[key]?.length || options.some((o) => picked[key].includes(o.key) && o.test(m)))

/** The filters worth showing, with how many matches each choice would give next to the other filters. */
export const withCounts = (filters, picked, searched, all, visible = () => true) =>
  filters.map((f) => {
    const others = searched.filter((m) => visible(m, f.key) && passes(m, filters, picked, f.key))
    const pool = all.filter((m) => visible(m, f.key))
    const options = f.options.filter((o) => picked[f.key]?.includes(o.key) || pool.some(o.test))
    return { ...f, options: options.map((o) => ({ ...o, count: others.filter(o.test).length })) }
  }).filter((f) => f.options.length > 1 || picked[f.key]?.length)

export function search(matches, query) {
  const words = query.toLowerCase().split(/\s+/)
  return matches.filter(({ opportunity: o }) => {
    const text = [o.title, o.organization, o.location, o.description].join(' ').toLowerCase()
    return words.every((w) => text.includes(w))
  })
}

export const inUse = (query, picked) => Boolean(query.trim()) || Object.values(picked).some((keys) => keys.length > 0)

// Open ones first, then those without a date, then the ones that have closed.
const urgency = ({ opportunity: { deadline } }) => (!deadline ? '9998' : daysLeft(deadline) < 0 ? `9999${deadline}` : deadline)
export const sorted = (matches, sort) =>
  sort === 'soon' ? matches.toSorted((x, y) => urgency(x).localeCompare(urgency(y)))
  : sort === 'title' ? matches.toSorted((x, y) => x.opportunity.title.localeCompare(y.opportunity.title))
  : sort === 'new' ? matches.toSorted((x, y) => y.opportunity.id - x.opportunity.id)
  : matches
