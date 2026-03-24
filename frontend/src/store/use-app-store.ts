/**
 * Zustand 状态管理
 */

import { create } from "zustand";
import type {
  AuthorInfo,
  BrowsePoemItem,
  DimensionStatsResponse,
  FilterOptions,
  KeywordPoemResult,
  PoemDetail,
  PoemResult,
  SearchFilters,
} from "@/lib/api";

export type InputMode = "text" | "image" | "mixed";
export type SearchMode = "semantic" | "keyword" | "browse";

interface BrowseFilters {
  country: string;
  dynasty: string;
  author: string;
  form: string;
  language: string;
  show_traditional: boolean;
}

interface AppState {
  // 搜索模式
  searchMode: SearchMode;

  // 输入状态
  inputMode: InputMode;
  textInput: string;
  imageFile: File | null;
  imagePreview: string | null;

  // 筛选状态
  filters: SearchFilters;
  topK: number;
  filterOptions: FilterOptions | null;

  // 语义搜索结果
  results: PoemResult[];
  totalResults: number;
  queryTimeMs: number;
  isSearching: boolean;
  searchError: string | null;

  // 关键字搜索结果
  keywordResults: KeywordPoemResult[];
  keywordTotal: number;
  keywordPage: number;
  keywordPageSize: number;
  keywordTimeMs: number;

  // 维度浏览
  browseFilters: BrowseFilters;
  browseResults: BrowsePoemItem[];
  browseTotal: number;
  browsePage: number;
  browsePageSize: number;
  browseAuthors: AuthorInfo[];
  browseAuthorsTotal: number;
  browseAuthorsPage: number;
  dimensionStats: DimensionStatsResponse | null;

  // 详情弹窗
  selectedPoem: PoemDetail | null;
  isDetailOpen: boolean;

  // 主题
  isDarkMode: boolean;

  // Actions
  setSearchMode: (mode: SearchMode) => void;
  setInputMode: (mode: InputMode) => void;
  setTextInput: (text: string) => void;
  setImageFile: (file: File | null) => void;
  setFilters: (filters: Partial<SearchFilters>) => void;
  setTopK: (k: number) => void;
  setFilterOptions: (options: FilterOptions) => void;
  setResults: (results: PoemResult[], total: number, timeMs: number) => void;
  setSearching: (searching: boolean) => void;
  setSearchError: (error: string | null) => void;
  setKeywordResults: (
    results: KeywordPoemResult[],
    total: number,
    page: number,
    pageSize: number,
    timeMs: number
  ) => void;
  setBrowseFilters: (filters: Partial<BrowseFilters>) => void;
  setBrowseResults: (
    results: BrowsePoemItem[],
    total: number,
    page: number,
    pageSize: number
  ) => void;
  setBrowseAuthors: (
    authors: AuthorInfo[],
    total: number,
    page: number
  ) => void;
  setDimensionStats: (stats: DimensionStatsResponse) => void;
  setSelectedPoem: (poem: PoemDetail | null) => void;
  setDetailOpen: (open: boolean) => void;
  toggleDarkMode: () => void;
  resetFilters: () => void;
  resetBrowseFilters: () => void;
}

const defaultFilters: SearchFilters = {
  countries: [],
  eras: [],
  forms: [],
  language: "",
  themes: [],
};

const defaultBrowseFilters: BrowseFilters = {
  country: "",
  dynasty: "",
  author: "",
  form: "",
  language: "",
  show_traditional: true,
};

export const useAppStore = create<AppState>((set) => ({
  // 初始状态
  searchMode: "semantic",
  inputMode: "text",
  textInput: "",
  imageFile: null,
  imagePreview: null,

  filters: { ...defaultFilters },
  topK: 10,
  filterOptions: null,

  results: [],
  totalResults: 0,
  queryTimeMs: 0,
  isSearching: false,
  searchError: null,

  keywordResults: [],
  keywordTotal: 0,
  keywordPage: 1,
  keywordPageSize: 20,
  keywordTimeMs: 0,

  browseFilters: { ...defaultBrowseFilters },
  browseResults: [],
  browseTotal: 0,
  browsePage: 1,
  browsePageSize: 20,
  browseAuthors: [],
  browseAuthorsTotal: 0,
  browseAuthorsPage: 1,
  dimensionStats: null,

  selectedPoem: null,
  isDetailOpen: false,

  isDarkMode: false,

  // Actions
  setSearchMode: (mode) => set({ searchMode: mode }),
  setInputMode: (mode) => set({ inputMode: mode }),
  setTextInput: (text) => set({ textInput: text }),
  setImageFile: (file) =>
    set({
      imageFile: file,
      imagePreview: file ? URL.createObjectURL(file) : null,
    }),
  setFilters: (partial) =>
    set((state) => ({ filters: { ...state.filters, ...partial } })),
  setTopK: (k) => set({ topK: k }),
  setFilterOptions: (options) => set({ filterOptions: options }),
  setResults: (results, total, timeMs) =>
    set({ results, totalResults: total, queryTimeMs: timeMs }),
  setSearching: (searching) => set({ isSearching: searching }),
  setSearchError: (error) => set({ searchError: error }),
  setKeywordResults: (results, total, page, pageSize, timeMs) =>
    set({
      keywordResults: results,
      keywordTotal: total,
      keywordPage: page,
      keywordPageSize: pageSize,
      keywordTimeMs: timeMs,
    }),
  setBrowseFilters: (partial) =>
    set((state) => ({
      browseFilters: { ...state.browseFilters, ...partial },
      browsePage: 1, // 切换筛选时重置页码
    })),
  setBrowseResults: (results, total, page, pageSize) =>
    set({
      browseResults: results,
      browseTotal: total,
      browsePage: page,
      browsePageSize: pageSize,
    }),
  setBrowseAuthors: (authors, total, page) =>
    set({
      browseAuthors: authors,
      browseAuthorsTotal: total,
      browseAuthorsPage: page,
    }),
  setDimensionStats: (stats) => set({ dimensionStats: stats }),
  setSelectedPoem: (poem) => set({ selectedPoem: poem }),
  setDetailOpen: (open) => set({ isDetailOpen: open }),
  toggleDarkMode: () =>
    set((state) => {
      const next = !state.isDarkMode;
      if (typeof document !== "undefined") {
        document.documentElement.classList.toggle("dark", next);
      }
      return { isDarkMode: next };
    }),
  resetFilters: () => set({ filters: { ...defaultFilters } }),
  resetBrowseFilters: () =>
    set({
      browseFilters: { ...defaultBrowseFilters },
      browsePage: 1,
      browseResults: [],
      browseTotal: 0,
    }),
}));
