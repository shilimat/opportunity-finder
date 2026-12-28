import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { analyze, checkSources, getCatalog, getMatches, updateOpportunity } from './api'
import Applications from './Applications'
import ForYou from './ForYou'
import { plural, STAGES } from './format'
import Header from './Header'
import { useProfile, useRoute, useTitle } from './hooks'
import OpportunityPage from './OpportunityPage'
import Settings from './Settings'
import Setup from './Setup'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'

/** Errors stay until they are closed. */
function notify({ text, error, undo }) {
  if (error) toast.error(text, { id: 'app', duration: Infinity, closeButton: true, action: undefined })
  else toast(text, { id: 'app', duration: 6000, closeButton: false, action: undo && { label: 'Undo', onClick: undo } })
}
const TITLES = { '': 'For you', applications: 'My applications', settings: 'Settings' }
// Addresses that belong to signed-out pages lead to the matches once someone is signed in.
const HOME = ['', 'sign-in', 'sign-up', 'listing', 'opportunity']
const BACK_TO = { applications: 'my applications', settings: 'settings' }
const sentences = (texts) => texts.map((t) => (/[.!?]$/.test(t) ? t : `${t}.`)).join(' ')
const fail = (e) => notify({ text: e.message, error: true })

function Loading() {
  return (
    <main className="page" role="status" aria-label="Loading">
      <Skeleton className="h-10 w-72" />
      <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[0, 1, 2, 3, 4, 5].map((n) => <Skeleton key={n} className="h-64 rounded-xl" />)}
      </div>
    </main>
  )
}

export default function App({ user, onUserChanged, onSignOut, onDeleted, themeState }) {
  const [page = '', detail] = useRoute()
  const [theme, toggleTheme] = themeState
  const [catalog, setCatalog] = useState(null)
  const [matches, setMatches] = useState(null)
  const [analyses, setAnalyses] = useState({}) // id -> { busy, result, error }
  const [checks, setChecks] = useState(0) // running now
  const checking = checks > 0
  const checkedFor = useRef({}) // the country and skills sites were last read for

  const reloadMatches = useCallback(() => getMatches().then(setMatches, fail), [])
  const profileState = useProfile(() => {
    setAnalyses({}) // written for the old profile
    reloadMatches()
  })
  const { profile, preview, saved, loadError, reload, refreshPreview } = profileState
  const listingsChanged = useCallback(() => {
    refreshPreview()
    return reloadMatches()
  }, [refreshPreview, reloadMatches])
  const connected = profile !== null

  useEffect(() => {
    if (!connected) return
    getCatalog().then(setCatalog, fail)
    reloadMatches()
  }, [connected, reloadMatches])

  // Wait for the save: that is what connects the sites for a country, and tells them the skills to look for.
  const country = saved?.country
  const skills = saved?.skills.map((s) => s.name).join()
  const settled = saved?.onboarded && page === '' // not while they are still filling in skills
  useEffect(() => {
    if (country === undefined) return
    const last = checkedFor.current
    if (last.country === country && (!settled || last.skills === skills)) return
    checkedFor.current = { country, skills: settled ? skills : undefined }
    // Free sites are read again when the last look was a while ago, or was for other skills.
    setChecks((n) => n + 1)
    checkSources(true)
      .then(({ added, errors }) => {
        if (errors.length > 0) notify({ text: sentences(errors), error: true })
        if (added > 0) return listingsChanged()
      }, fail)
      .finally(() => setChecks((n) => n - 1))
  }, [country, skills, settled, listingsChanged])

  // The page you came from stays loaded behind an opportunity, with its filters and position.
  const isOpportunity = page === 'opportunity'
  const [base, setBase] = useState(['', undefined])
  if (!isOpportunity && (base[0] !== page || base[1] !== detail)) setBase([page, detail])
  const [basePage, baseDetail] = base
  const basePosition = useRef(0)
  const opened = useRef(null)

  useEffect(() => {
    window.history.scrollRestoration = 'manual' // done below instead
    return () => { window.history.scrollRestoration = 'auto' }
  }, [])
  // Before the browser reports the jump to the top as a scroll.
  useLayoutEffect(() => {
    if (isOpportunity) return
    const remember = () => { basePosition.current = window.scrollY }
    window.addEventListener('scroll', remember)
    return () => window.removeEventListener('scroll', remember)
  }, [isOpportunity])
  useLayoutEffect(() => {
    if (isOpportunity) {
      opened.current = detail
      window.scrollTo(0, 0)
    } else if (opened.current) {
      window.scrollTo(0, basePosition.current)
      document.querySelector(`a[href="#/opportunity/${opened.current}"]`)?.focus({ preventScroll: true })
      opened.current = null
    }
  }, [isOpportunity, detail])
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [basePage, baseDetail])

  const patch = async (id, change) => {
    const opportunity = await updateOpportunity(id, change)
    setMatches((all) => all.map((m) => (m.opportunity.id === id ? { ...m, opportunity } : m)))
    if (change.stage) refreshPreview()
  }

  async function setStage(id, stage) {
    const before = matches.find((m) => m.opportunity.id === id).opportunity.stage
    try {
      await patch(id, { stage })
      const text =
        stage === 'dismissed' ? 'Marked as not for you'
        : stage === 'new' ? 'Moved back to For you'
        : `Moved to ${STAGES[stage]}`
      notify({ text, undo: () => patch(id, { stage: before }).catch(fail) })
    } catch (e) {
      fail(e)
    }
  }

  async function check() {
    setChecks((n) => n + 1)
    toast.dismiss()
    try {
      const { added, errors } = await checkSources()
      await listingsChanged()
      const found = plural(added, 'new opportunity', 'new opportunities')
      notify({
        text: errors.length === 0 ? found : sentences(added > 0 ? [found, ...errors] : errors),
        error: errors.length > 0,
      })
    } catch (e) {
      fail(e)
    } finally {
      setChecks((n) => n - 1)
    }
  }

  async function runAnalysis(id) {
    // Ignore a late answer if the profile was changed in the meantime.
    const pending = { busy: true }
    const finish = (entry) => setAnalyses((all) => (all[id] === pending ? { ...all, [id]: entry } : all))
    setAnalyses((all) => ({ ...all, [id]: pending }))
    try {
      finish({ result: await analyze(id) })
    } catch (e) {
      finish({ error: e.message })
    }
  }

  const leave = () => onSignOut().catch(fail)

  function renderPage() {
    if (loadError) {
      return (
        <main className="page empty">
          <h1>Can't reach the app's server</h1>
          <p className="muted">{loadError}</p>
          <Button type="button" variant="outline" onClick={reload}>Try again</Button>
        </main>
      )
    }
    if (!profile || !catalog || !matches) return <Loading />
    if (!profile.onboarded) {
      return <Setup profileState={profileState} catalog={catalog} />
    }
    if (basePage === 'applications') return <Applications matches={matches} country={profile.country} onStage={setStage} />
    if (basePage === 'settings') {
      return (
        <Settings
          tab={baseDetail}
          account={{ user, onUserChanged, onSignOut: leave, onDeleted }}
          profileState={profileState}
          catalog={catalog}
          matches={matches}
          onStage={setStage}
          onSitesChanged={listingsChanged}
        />
      )
    }
    if (!HOME.includes(basePage)) {
      return (
        <main className="page empty">
          <h1>Page not found</h1>
          <p className="muted">There is nothing at this address.</p>
          <Button asChild variant="outline"><a href="#/">See your matches</a></Button>
        </main>
      )
    }
    return <ForYou matches={matches} profile={profile} onStage={setStage} checking={checking} onCheck={check} />
  }

  const ready = Boolean(profile?.onboarded && preview && matches && catalog)
  const match = ready && isOpportunity && matches.find((m) => m.opportunity.id === Number(detail))
  const missing = ready && isOpportunity && !match
  useTitle(
    match ? match.opportunity.title
    : missing ? 'Opportunity not found'
    : profile && !profile.onboarded ? 'Set up your profile'
    : TITLES[HOME.includes(basePage) ? '' : basePage] ?? 'Page not found',
  )
  return (
    <TooltipProvider>
      <Header page={basePage} matches={matches} user={user} ready={ready} theme={theme} onTheme={toggleTheme} onSignOut={leave} />
      <div hidden={Boolean(match) || missing}>{renderPage()}</div>
      {missing && (
        <main className="page empty">
          <h1>This opportunity is gone</h1>
          <Button asChild variant="outline"><a href="#/">See your matches</a></Button>
        </main>
      )}
      {match && (
        <OpportunityPage
          key={detail}
          match={match}
          back={{ href: `#/${base.filter(Boolean).join('/')}`, text: `Back to ${BACK_TO[basePage] ?? 'your matches'}` }}
          profileState={profileState}
          onStage={setStage}
          onNotes={(id, notes) => patch(id, { notes }).catch(fail)}
          analysis={analyses[detail]}
          onAnalyze={() => runAnalysis(detail)}
        />
      )}
      <Toaster theme={theme} position="bottom-center" />
    </TooltipProvider>
  )
}
