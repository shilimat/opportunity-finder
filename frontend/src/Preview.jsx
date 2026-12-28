import { Meter } from './Pass'

const LABELS = { strong: 'Strong', good: 'Good', weak: 'Weak' }

export default function Preview({ preview, profileState }) {
  const { status, undo, retry } = profileState
  const { strong, good, weak, top } = preview
  const rated = strong + good + weak > 0
  return (
    <aside className={`preview ${rated || status === 'error' ? '' : 'nothing-yet'}`} aria-label="Live preview">
      <h2>Your matches</h2>
      {rated ? (
        <dl>
          {Object.entries({ strong, good, weak }).map(([fit, count]) => (
            <div key={fit}>
              <dt><Meter fit={fit} label={LABELS[fit]} /></dt>
              <dd>{count}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="muted">Add a skill, interest or place to see how listings match.</p>
      )}
      {top && (
        <div className="preview-top">
          <p className="muted small">Top match now</p>
          <strong>{top.opportunity.title}</strong>
          {top.why && <p className="muted">{top.why}</p>}
        </div>
      )}
      <div className={`save-state ${status === 'idle' ? 'idle' : ''}`}>
        <span role="status" className={status === 'error' ? 'error' : 'muted'}>
          {{ idle: 'Saves automatically', saving: 'Saving…', saved: 'Saved', error: "Couldn't save" }[status]}
        </span>
        {status === 'error' && <button type="button" className="link" onClick={retry}>Try again</button>}
        {undo && status !== 'error' && <button type="button" className="link" onClick={undo}>Undo</button>}
      </div>
    </aside>
  )
}
