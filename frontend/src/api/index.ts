import { httpApi, type Api } from './client'
import { mockApi } from './mock'

const url = import.meta.env.VITE_API_URL as string | undefined

/** True while the app runs on sample data instead of the backend. */
export const isMock = !url
export const api: Api = url ? httpApi(url) : mockApi
export { ApiError } from './client'
