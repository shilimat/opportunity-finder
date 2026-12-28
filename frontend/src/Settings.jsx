import Account from './Account'
import { NavPill } from './controls'
import Preview from './Preview'
import * as P from './ProfileSections'
import Sites from './Sites'
import { Button } from '@/components/ui/button'

const TABS = { profile: 'Profile', sites: 'Sites', dismissed: 'Dismissed', account: 'Account' }

export default function Settings({ tab = 'profile', account, profileState, catalog, matches, onStage, onSitesChanged }) {
  const current = TABS[tab] ? tab : 'profile'
  const { profile, preview, update } = profileState
  const shared = { profile, preview, update, catalog }
  const dismissed = matches.filter((m) => m.opportunity.stage === 'dismissed')

  return (
    <main className="page">
      <h1>Settings</h1>
      <nav className="tabs" aria-label="Settings">
        {Object.entries(TABS).map(([key, text]) => (
          <NavPill key={key} href={`#/settings/${key}`} current={current === key}>{text}</NavPill>
        ))}
      </nav>
      {current === 'profile' && (
        <div className="with-preview">
          <div className="stack">
            <P.CvImport {...shared} />
            <P.LookingFor {...shared} />
            <P.Country {...shared} />
            <P.Education {...shared} />
            <P.Experience {...shared} />
            <P.Skills {...shared} />
            <P.Interests {...shared} />
            <P.Where {...shared} />
            <P.Priorities {...shared} />
            <P.Hide {...shared} />
            <P.Note {...shared} />
          </div>
          <Preview preview={preview} profileState={profileState} />
        </div>
      )}
      {current === 'sites' && <div className="stack"><Sites onChanged={onSitesChanged} /></div>}
      {current === 'account' && <div className="stack"><Account {...account} /></div>}
      {current === 'dismissed' && (
        <div className="stack"><section className="section">
          <h2>Dismissed</h2>
          <p className="muted">Opportunities you marked “Not for me”.</p>
          {dismissed.length > 0 && (
            <ul className="sites">
              {dismissed.map(({ opportunity: o }) => (
                <li key={o.id}>
                  <div>
                    <strong>{o.title}</strong>
                    <span className="muted">{o.organization}</span>
                  </div>
                  <Button type="button" variant="outline" onClick={() => onStage(o.id, 'new')}>Bring back</Button>
                </li>
              ))}
            </ul>
          )}
        </section></div>
      )}
    </main>
  )
}
