import { useEffect, useRef, useState } from 'react'
import Preview from './Preview'
import * as P from './ProfileSections'
import { Progress } from '@/components/ui/progress'
import Sites from './Sites'
import { Button } from '@/components/ui/button'

const STEPS = ['What are you looking for?', 'What are you good at?', 'What do you care about?', 'Where should we look?']

export default function Setup({ profileState, catalog, onSitesChanged }) {
  const [step, setStep] = useState(0)
  const heading = useRef(null)
  const { profile, preview, update } = profileState
  const shared = { profile, preview, update, catalog }
  const last = step === STEPS.length - 1

  useEffect(() => {
    window.scrollTo(0, 0)
    heading.current.focus()
  }, [step])

  return (
    <main className="page setup">
      <div className="setup-head">
        <p className="muted">Step {step + 1} of {STEPS.length}</p>
        <button type="button" className="link" onClick={() => update({ onboarded: true })}>Skip setup</button>
      </div>
      <Progress value={((step + 1) / STEPS.length) * 100} aria-hidden="true" className="mt-3 mb-8 h-1.5" />
      <h1 ref={heading} tabIndex={-1}>{STEPS[step]}</h1>
      <div className="with-preview">
        <div>
          <div className="stack">
          {step === 0 && <><P.LookingFor {...shared} /><P.Country {...shared} /><P.Education {...shared} /><P.Experience {...shared} /></>}
          {step === 1 && <><P.CvImport {...shared} /><P.Skills {...shared} /></>}
          {step === 2 && <><P.Interests {...shared} /><P.Where {...shared} /></>}
          {step === 3 && <Sites onChanged={onSitesChanged} />}
          </div>
          <div className="setup-nav">
            {step > 0 && <Button type="button" variant="outline" onClick={() => setStep(step - 1)}>Back</Button>}
            <Button
              type="button"
              onClick={() => (last ? update({ onboarded: true }) : setStep(step + 1))}
            >
              {last ? 'See my matches' : 'Continue'}
            </Button>
          </div>
        </div>
        <Preview preview={preview} profileState={profileState} />
      </div>
    </main>
  )
}
