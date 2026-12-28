// What someone chose on the landing page, so setup doesn't ask again: { country, kinds }, only what they changed.
const LOOKING = 'looking'

export function getLooking() {
  try {
    return JSON.parse(sessionStorage.getItem(LOOKING)) ?? {}
  } catch {
    return {}
  }
}
export const setLooking = (change) => sessionStorage.setItem(LOOKING, JSON.stringify({ ...getLooking(), ...change }))
export const clearLooking = () => sessionStorage.removeItem(LOOKING)

// The listing someone picked on the landing page. Kept for this tab, because signing in with Google leaves the site.
const KEY = 'picked'

export function getPicked() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) // { id, title }
  } catch {
    return null
  }
}
export const setPicked = ({ id, title }) => sessionStorage.setItem(KEY, JSON.stringify({ id, title }))
export const clearPicked = () => sessionStorage.removeItem(KEY)
