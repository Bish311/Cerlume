import type { components } from './schema'

type Schemas = components['schemas']

export type Product = Schemas['Product']
export type ProductPage = Schemas['ProductPage']
export type DepartmentList = Schemas['DepartmentList']
export type DepartmentShelf = Schemas['DepartmentShelf']
export type DepartmentSlug = DepartmentShelf['slug']
export type SearchFilters = Schemas['SearchFilters']
export type SearchHit = Schemas['SearchHit']
export type SearchResponse = Schemas['SearchResponse']
export type SearchConfig = Schemas['Body_run_search_api_search_post']['config']
export type FilterField = keyof SearchFilters
export type SoftField = SearchResponse['relaxed'][number]

export type AnalyticsSummary = Schemas['AnalyticsSummary']
export type ProductPatch = Schemas['ProductPatch']
export type ChatRequest = Schemas['ChatRequest']
export type ChatTurn = Schemas['ChatMessage']
export type WaitlistEntry = Schemas['WaitlistEntry']
