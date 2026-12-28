export const SIGNED_OUT = 'signed-out'

async function request(method, path, body) {
  const isFile = body instanceof Blob
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': isFile ? 'application/pdf' : 'application/json' } : undefined,
      body: isFile || !body ? body : JSON.stringify(body),
    })
  } catch {
    throw new Error('Could not reach the server.')
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    if (response.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event(SIGNED_OUT))
    if (response.status === 422) throw new Error('Check what you entered and try again.')
    const detail = data?.detail
    throw new Error(
      typeof detail === 'string' ? detail : `The backend isn't responding properly (${response.status}).`,
    )
  }
  return data
}

export const getMe = () => request('GET', '/auth/me')
export const getShowcase = (country, kinds) =>
  request('GET', `/showcase?${new URLSearchParams([['country', country], ...kinds.map((k) => ['kind', k])])}`)
export const openShowcased = (id) => request('POST', `/showcase/${id}`)
export const signIn = (email, password) => request('POST', '/auth/sign-in', { email, password })
export const signUp = (email, password) => request('POST', '/auth/sign-up', { email, password })
export const signOut = () => request('POST', '/auth/sign-out')
export const changePassword = (current, next) => request('POST', '/auth/password', { current, new: next })
export const getCatalog = () => request('GET', '/catalog')
export const getProfile = () => request('GET', '/profile')
export const putProfile = (profile) => request('PUT', '/profile', profile)
export const readCv = (file) => request('POST', '/profile/from-cv', file)
export const getMatches = () => request('GET', '/matches')
export const updateOpportunity = (id, change) => request('PATCH', `/opportunities/${id}`, change)
export const analyze = (id) => request('POST', `/opportunities/${id}/analyze`)
export const getSources = () => request('GET', '/sources')
export const addSource = (url) => request('POST', '/sources', { url })
export const deleteSource = (id) => request('DELETE', `/sources/${id}`)
export const checkSources = (automatic = false) => request('POST', `/sources/check?automatic=${automatic}`)
