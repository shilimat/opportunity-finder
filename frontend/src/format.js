export const KINDS = {
  job: 'Job',
  internship: 'Internship',
  grant: 'Grant',
  scholarship: 'Scholarship',
  other: 'Contest or programme',
}
export const KIND_TABS = {
  all: 'All',
  job: 'Jobs',
  internship: 'Internships',
  grant: 'Grants',
  scholarship: 'Scholarships',
  other: 'Contests and programmes',
}
export const FITS = { strong: 'Strong match', good: 'Good match', weak: 'Weak match' }
export const STAGES = { saved: 'Saved', applied: 'Applied', interview: 'Interview', closed: 'Closed' }

/** Some jobs name over a hundred countries. */
export function place(location) {
  const names = location.match(/^Remote \((.+)\)$/)?.[1].split(', ') ?? []
  return names.length > 3 ? `Remote (${names.length} countries)` : location
}

export const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

export const daysLeft = (iso) =>
  iso ? Math.round((new Date(`${iso}T00:00`) - new Date().setHours(0, 0, 0, 0)) / 86_400_000) : null

/** The day, and how long is left. */
export function deadlineParts(iso) {
  if (!iso) return { date: 'Not listed', left: '' }
  const days = daysLeft(iso)
  const date = new Date(`${iso}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
  const left = days < 0 ? 'closed' : days === 0 ? 'closes today' : days === 1 ? 'closes tomorrow' : `${days} days left`
  return { date, left }
}
