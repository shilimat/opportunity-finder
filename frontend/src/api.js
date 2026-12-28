export const SIGNED_OUT = 'signed-out'

const FIELD_PROBLEMS = {
  email: 'Enter a full email address, like name@example.com.',
  url: "That doesn't look like a web address. Try something like https://example.org/jobs.",
  password: 'Use a password with 8 to 200 characters.',
  new: 'Use a new password with 8 to 200 characters.',
}

/** The server names the fields it couldn't accept. */
function fieldProblem(detail) {
  const fields = Array.isArray(detail) ? detail.map((problem) => problem.loc?.at(-1)) : []
  return FIELD_PROBLEMS[fields.find((field) => field in FIELD_PROBLEMS)] ?? 'Check what you entered and try again.'
}

/** keepalive lets the request finish after the page is closed. */
async function request(method, path, body, keepalive = false) {
  const isFile = body instanceof Blob
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': isFile ? 'application/pdf' : 'application/json' } : undefined,
      body: isFile || !body ? body : JSON.stringify(body),
      keepalive,
    })
  } catch {
    throw new Error('Could not reach the server.')
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    if (response.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event(SIGNED_OUT))
    if (response.status === 422) throw new Error(fieldProblem(data.detail))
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
export const deleteAccount = (proof) => request('POST', '/account/delete', { proof })
export const getCatalog = () => request('GET', '/catalog')
export const getProfile = () => request('GET', '/profile')
export const putProfile = (profile, leaving = false) => request('PUT', '/profile', profile, leaving)
export const readCv = (file) => request('POST', '/profile/from-cv', file)
export const getMatches = () => request('GET', '/matches')
export const updateOpportunity = (id, change) => request('PATCH', `/opportunities/${id}`, change)
export const analyze = (id) => request('POST', `/opportunities/${id}/analyze`)
export const getSources = () => request('GET', '/sources')
export const addSource = (url) => request('POST', '/sources', { url })
export const deleteSource = (id) => request('DELETE', `/sources/${id}`)
export const checkSources = (automatic = false) => request('POST', `/sources/check?automatic=${automatic}`)
