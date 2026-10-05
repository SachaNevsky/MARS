// frontend/src/shared/api/client.ts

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

async function toApiError(response: Response): Promise<ApiError> {
	const fallback = `Request failed: ${response.status}`
	try {
		const data: unknown = await response.json()
		if (
			typeof data === 'object' &&
			data !== null &&
			'detail' in data &&
			typeof data.detail === 'string'
		) {
			return new ApiError(response.status, data.detail)
		}
	} catch {
		return new ApiError(response.status, fallback)
	}
	return new ApiError(response.status, fallback)
}

async function fetchWithRefresh(
	path: string,
	options: RequestOptions,
): Promise<Response> {
	let response = await doFetch(path, options)

	if (response.status === 401 && !NO_AUTO_REFRESH_PATHS.has(path)) {
		const refreshed = await attemptRefresh()
		if (refreshed) {
			response = await doFetch(path, options)
		}
	}

	if (!response.ok) {
		throw await toApiError(response)
	}
	return response
}

export async function apiRequest<TResponse>(
	path: string,
	options: RequestOptions = {},
): Promise<TResponse> {
	const response = await fetchWithRefresh(path, options)

	if (response.status === 204) {
		return undefined as TResponse
	}

	return (await response.json()) as TResponse
}

/** Fetches a binary response and returns an object URL for it. The caller revokes it. */
export async function apiRequestBlob(
	path: string,
	options: RequestOptions = {},
): Promise<string> {
	const response = await fetchWithRefresh(path, options)
	return URL.createObjectURL(await response.blob())
}