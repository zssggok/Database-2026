import type { Envelope, FieldError } from './contracts'
export type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>
export class HttpError extends Error {
  constructor(
    message: string,
    public status: number,
    public code: string,
    public errors: FieldError[] = [],
    public requestId = '',
  ) {
    super(message)
    this.name = 'HttpError'
  }
}
export function createClient(fetcher: Fetcher, base = '/api/v1', onAuthRequired?: () => void) {
  let csrf = ''
  let csrfRequest: Promise<void> | null = null
  async function parse<T>(response: Response): Promise<T> {
    if (!response.headers.get('content-type')?.includes('application/json'))
      throw new HttpError(
        `服务响应异常（HTTP ${response.status}），请稍后重试`,
        response.status,
        'INVALID_RESPONSE',
      )
    let body: Envelope<T>
    try {
      body = await response.json()
    } catch {
      throw new HttpError('服务返回了无法读取的数据', response.status, 'INVALID_RESPONSE')
    }
    if (!body || typeof body.code !== 'string' || !Array.isArray(body.errors) || !('data' in body))
      throw new HttpError('服务响应格式不符合接口约定', response.status, 'INVALID_RESPONSE')
    if (!response.ok || body.code !== 'OK') {
      if (body.code === 'AUTH_REQUIRED') onAuthRequired?.()
      throw new HttpError(
        body.message || '请求未完成',
        response.status,
        body.code,
        body.errors,
        body.request_id,
      )
    }
    return body.data
  }
  async function refreshCsrf() {
    if (!csrfRequest)
      csrfRequest = (async () => {
        try {
          const data = await parse<{ csrf_token: string }>(
            await fetcher(`${base}/auth/csrf`, { credentials: 'include' }),
          )
          csrf = data.csrf_token
        } catch (error) {
          if (error instanceof HttpError) throw error
          throw new HttpError('无法连接服务获取安全令牌，请检查网络后重试', 0, 'NETWORK_ERROR')
        }
      })().finally(() => {
        csrfRequest = null
      })
    return csrfRequest
  }
  async function request<T>(
    path: string,
    options: { method?: string; body?: unknown; signal?: AbortSignal } = {},
  ): Promise<T> {
    const method = options.method || 'GET'
    const writes = ['POST', 'PUT', 'DELETE'].includes(method)
    if (writes && !csrf) await refreshCsrf()
    const headers = new Headers()
    const isForm = options.body instanceof FormData
    if (writes) headers.set('X-CSRFToken', csrf)
    if (options.body !== undefined && !isForm) headers.set('Content-Type', 'application/json')
    let data: T
    try {
      data = await parse<T>(
        await fetcher(`${base}${path}`, {
          method,
          credentials: 'include',
          headers,
          signal: options.signal,
          body:
            options.body === undefined
              ? undefined
              : isForm
                ? (options.body as FormData)
                : JSON.stringify(options.body),
        }),
      )
    } catch (error) {
      if (error instanceof HttpError && error.code === 'CSRF_FAILED') {
        csrf = ''
        await refreshCsrf()
        throw new HttpError(
          '安全令牌已刷新，请重新提交本次操作',
          error.status,
          error.code,
          error.errors,
          error.requestId,
        )
      }
      if (error instanceof HttpError) throw error
      throw new HttpError(
        '连接失败，请检查网络。提交类操作请先确认结果再重试。',
        0,
        'NETWORK_ERROR',
      )
    }
    if (
      data &&
      typeof data === 'object' &&
      'csrf_token' in data &&
      typeof data.csrf_token === 'string'
    )
      csrf = data.csrf_token
    if (path === '/me' && method === 'DELETE') csrf = ''
    return data
  }
  return { request, refreshCsrf }
}
