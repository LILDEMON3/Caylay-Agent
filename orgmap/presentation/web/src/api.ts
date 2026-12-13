import { useEffect, useState } from 'react'
import { api } from './constants'
import type { Organization, Resource } from './types'

export async function request<T>(
  path: string,
  key?: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const headers = new Headers()
  if (key) headers.set('X-API-Key', key)
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  const response = await fetch(path.startsWith('/') ? path : api + path, {
    headers,
    method: body === undefined ? 'GET' : 'POST',
    body: JSON.stringify(body),
    signal,
    credentials: 'omit',
    redirect: 'error',
  })
  const data = await response.json().catch(() => {
    throw Error('The console could not read the API response.')
  })
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail
          .map((d: { loc: string[]; type: string }) => d.loc.join(' ') + ' ' + d.type)
          .join(', ')
      : data.detail
    throw Error(detail || 'Request failed (' + response.status + ')')
  }
  return data
}
export const orgPath = (org: Organization) => encodeURIComponent(org.organization_id)
export const message = (e: unknown) =>
  e instanceof Error ? e.message : 'Unable to complete the request.'
export function useData<T>(
  path?: string,
  org?: Organization,
  revision = 0,
  interval = 0,
): Resource<T> {
  const [result, set] = useState<Resource<T> & { path?: string; org?: Organization }>({
    pending: true,
  })
  useEffect(() => {
    if (!path) return
    const c = new AbortController()
    let timer: number
    const load = async () => {
      set((old) => ({ ...old, pending: true }))
      try {
        const data = await request<T>(path, org?.key, undefined, c.signal)
        if (!c.signal.aborted) set({ org, path, data, pending: false })
      } catch (e) {
        if (!c.signal.aborted) set({ org, path, error: message(e), pending: false })
      }
      if (interval && !c.signal.aborted) timer = window.setTimeout(load, interval)
    }
    load()
    return () => {
      c.abort()
      clearTimeout(timer)
    }
  }, [org, path, revision, interval])
  return result.path === path && result.org === org ? result : { pending: !!path }
}
