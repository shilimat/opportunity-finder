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
