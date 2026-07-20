const BASE_URL = '/api'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface RequestOptions {
  method?: string
  body?: unknown
  signal?: AbortSignal
  form?: URLSearchParams
  formData?: FormData
}

const NO_AUTO_REFRESH_PATHS = new Set([
  '/auth/login',
  '/auth/refresh',
  '/auth/logout',
])

let refreshInFlight: Promise<boolean> | null = null

async function attemptRefresh(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight

  refreshInFlight = (async () => {
    const res = await fetch(`${BASE_URL}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
    })
    return res.ok
  })().finally(() => {
    refreshInFlight = null
  })

  return refreshInFlight
}

async function doFetch(
  path: string,
  options: RequestOptions,
): Promise<Response> {
  const { method = 'GET', body, signal, form, formData } = options

  const headers: Record<string, string> = {}
  let payload: BodyInit | undefined
  if (formData) {
    payload = formData
  } else if (form) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded'
    payload = form
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  return fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: payload,
    signal,
    credentials: 'include',
  })
}

export async function apiRequest<TResponse>(
  path: string,
  options: RequestOptions = {},
): Promise<TResponse> {
  let response = await doFetch(path, options)

  if (response.status === 401 && !NO_AUTO_REFRESH_PATHS.has(path)) {
    const refreshed = await attemptRefresh()
    if (refreshed) {
      response = await doFetch(path, options)
    }
  }

  if (!response.ok) {
    let detail = `Request failed: ${response.status}`
    try {
      const data = await response.json()
      if (data?.detail) detail = data.detail
    } catch {
      // body wasn't JSON; keep the default message
    }
    throw new ApiError(response.status, detail)
  }

  if (response.status === 204) {
    return undefined as TResponse
  }

  return (await response.json()) as TResponse
}

// Fetch a binary response (e.g. a stored video) as a blob URL. Retries once
// after a token refresh, like apiRequest does.
export async function apiRequestBlob(path: string): Promise<string> {
  const fetchBlob = () =>
    fetch(`${BASE_URL}${path}`, { credentials: 'include' })

  let response = await fetchBlob()

  if (response.status === 401) {
    const refreshed = await attemptRefresh()
    if (refreshed) {
      response = await fetchBlob()
    }
  }

  if (!response.ok) {
    throw new ApiError(response.status, `Request failed: ${response.status}`)
  }

  return URL.createObjectURL(await response.blob())
}