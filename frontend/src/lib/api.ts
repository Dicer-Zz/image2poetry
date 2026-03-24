/**
 * API 客户端 - 与后端 FastAPI 通信
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface SearchFilters {
  countries: string[];
  eras: string[];
  forms: string[];
  language: string;
  themes: string[];
  show_traditional?: boolean;
}

export interface PoemResult {
  poem_id: string;
  title: string;
  author: string;
  content_snippet: string;
  score: number;
  country: string;
  dynasty_or_era: string;
  form: string;
  language: string;
  is_traditional?: boolean;
}

export interface SearchResponse {
  results: PoemResult[];
  total: number;
  query_time_ms: number;
}

export interface PoemDetail {
  id: string;
  title: string;
  author: string;
  content: string;
  dynasty_or_era: string;
  country: string;
  language: string;
  form: string;
  tags: string[];
  translation_zh: string | null;
  source: string;
  source_url: string | null;
}

export interface EraOption {
  value: string;
  label: string;
}

export interface FormOption {
  value: string;
  label: string;
  subcategories: string[];
}

export interface CountryFilterConfig {
  country: string;
  label: string;
  eras: EraOption[];
  forms: FormOption[];
}

export interface FilterOptions {
  countries: { value: string; label: string }[];
  country_configs: CountryFilterConfig[];
  languages: { value: string; label: string }[];
  themes: string[];
  result_counts: number[];
}

// ─── 关键字搜索类型 ────────────────────────────────────────────

export interface KeywordPoemResult {
  poem_id: string;
  title: string;
  author: string;
  content_snippet: string;
  country: string;
  dynasty_or_era: string;
  form: string;
  language: string;
  is_traditional: boolean;
  relevance_score: number;
}

export interface KeywordSearchResponse {
  results: KeywordPoemResult[];
  total: number;
  page: number;
  page_size: number;
  query_time_ms: number;
}

// ─── 维度浏览类型 ──────────────────────────────────────────────

export interface BrowsePoemItem {
  poem_id: string;
  title: string;
  author: string;
  content_snippet: string;
  country: string;
  dynasty_or_era: string;
  form: string;
  language: string;
  is_traditional: boolean;
}

export interface BrowseResponse {
  results: BrowsePoemItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface AuthorInfo {
  name: string;
  poem_count: number;
  country: string;
  dynasty_or_era: string;
}

export interface AuthorListResponse {
  authors: AuthorInfo[];
  total: number;
  page: number;
  page_size: number;
}

export interface DimensionValue {
  value: string;
  count: number;
}

export interface DimensionStatsResponse {
  countries: DimensionValue[];
  dynasties: DimensionValue[];
  languages: DimensionValue[];
  forms: DimensionValue[];
  total_poems: number;
  total_authors: number;
}

// ─── 语义搜索 API ─────────────────────────────────────────────

export async function searchByText(
  text: string,
  filters: SearchFilters,
  topK: number
): Promise<SearchResponse> {
  const res = await fetch(`${API_BASE_URL}/api/search/text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, filters, top_k: topK }),
  });
  if (!res.ok) throw new Error(`Search failed: ${res.statusText}`);
  return res.json();
}

export async function searchByImage(
  image: File,
  filters: SearchFilters,
  topK: number
): Promise<SearchResponse> {
  const formData = new FormData();
  formData.append("image", image);
  formData.append("filters", JSON.stringify(filters));
  formData.append("top_k", String(topK));

  const res = await fetch(`${API_BASE_URL}/api/search/image`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(`Search failed: ${res.statusText}`);
  return res.json();
}

export async function searchByMixed(
  image: File,
  text: string,
  filters: SearchFilters,
  topK: number
): Promise<SearchResponse> {
  const formData = new FormData();
  formData.append("image", image);
  formData.append("text", text);
  formData.append("filters", JSON.stringify(filters));
  formData.append("top_k", String(topK));

  const res = await fetch(`${API_BASE_URL}/api/search/mixed`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(`Search failed: ${res.statusText}`);
  return res.json();
}

// ─── 关键字搜索 API ───────────────────────────────────────────

export async function searchByKeyword(
  keyword: string,
  filters: SearchFilters,
  page: number = 1,
  pageSize: number = 20
): Promise<KeywordSearchResponse> {
  const res = await fetch(`${API_BASE_URL}/api/search/keyword`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      keyword,
      filters,
      page,
      page_size: pageSize,
    }),
  });
  if (!res.ok) throw new Error(`Keyword search failed: ${res.statusText}`);
  return res.json();
}

// ─── 维度浏览 API ─────────────────────────────────────────────

export interface BrowsePoemsParams {
  country?: string;
  dynasty?: string;
  author?: string;
  form?: string;
  language?: string;
  show_traditional?: boolean;
  page?: number;
  page_size?: number;
}

export async function browsePoems(
  params: BrowsePoemsParams = {}
): Promise<BrowseResponse> {
  const searchParams = new URLSearchParams();
  if (params.country) searchParams.set("country", params.country);
  if (params.dynasty) searchParams.set("dynasty", params.dynasty);
  if (params.author) searchParams.set("author", params.author);
  if (params.form) searchParams.set("form", params.form);
  if (params.language) searchParams.set("language", params.language);
  if (params.show_traditional) searchParams.set("show_traditional", "true");
  if (params.page) searchParams.set("page", String(params.page));
  if (params.page_size) searchParams.set("page_size", String(params.page_size));

  const res = await fetch(
    `${API_BASE_URL}/api/browse/poems?${searchParams.toString()}`
  );
  if (!res.ok) throw new Error(`Browse failed: ${res.statusText}`);
  return res.json();
}

export interface BrowseAuthorsParams {
  country?: string;
  dynasty?: string;
  keyword?: string;
  show_traditional?: boolean;
  page?: number;
  page_size?: number;
}

export async function browseAuthors(
  params: BrowseAuthorsParams = {}
): Promise<AuthorListResponse> {
  const searchParams = new URLSearchParams();
  if (params.country) searchParams.set("country", params.country);
  if (params.dynasty) searchParams.set("dynasty", params.dynasty);
  if (params.keyword) searchParams.set("keyword", params.keyword);
  if (params.show_traditional) searchParams.set("show_traditional", "true");
  if (params.page) searchParams.set("page", String(params.page));
  if (params.page_size) searchParams.set("page_size", String(params.page_size));

  const res = await fetch(
    `${API_BASE_URL}/api/browse/authors?${searchParams.toString()}`
  );
  if (!res.ok) throw new Error(`Browse authors failed: ${res.statusText}`);
  return res.json();
}

export async function getDimensionStats(): Promise<DimensionStatsResponse> {
  const res = await fetch(`${API_BASE_URL}/api/browse/stats`);
  if (!res.ok) throw new Error(`Get stats failed: ${res.statusText}`);
  return res.json();
}

// ─── 其他 API ─────────────────────────────────────────────────

export async function getPoemDetail(poemId: string): Promise<PoemDetail> {
  const res = await fetch(`${API_BASE_URL}/api/poems/${poemId}`);
  if (!res.ok) throw new Error(`Failed to get poem: ${res.statusText}`);
  return res.json();
}

export async function getFilterOptions(): Promise<FilterOptions> {
  const res = await fetch(`${API_BASE_URL}/api/filters/options`);
  if (!res.ok) throw new Error(`Failed to get filters: ${res.statusText}`);
  return res.json();
}

export async function healthCheck(): Promise<{ status: string }> {
  const res = await fetch(`${API_BASE_URL}/api/health`);
  return res.json();
}
