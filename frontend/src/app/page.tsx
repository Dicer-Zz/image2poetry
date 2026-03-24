"use client";

import { useCallback, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/search-input";
import { FilterPanel } from "@/components/filter-panel";
import { ResultsPanel } from "@/components/results-panel";
import { PoemDetailDialog } from "@/components/poem-detail-dialog";
import { useAppStore } from "@/store/use-app-store";
import {
  getFilterOptions,
  searchByText,
  searchByImage,
  searchByMixed,
  searchByKeyword,
  browsePoems,
} from "@/lib/api";

// 默认筛选选项 (后端不可用时的 fallback)
const FALLBACK_OPTIONS = {
  countries: [
    { value: "中国", label: "中国" },
    { value: "美国", label: "美国" },
    { value: "英国", label: "英国" },
    { value: "法国", label: "法国" },
    { value: "日本", label: "日本" },
    { value: "德国", label: "德国" },
  ],
  country_configs: [
    {
      country: "中国",
      label: "中国",
      eras: [
        { value: "先秦", label: "先秦" },
        { value: "汉", label: "汉" },
        { value: "魏晋南北朝", label: "魏晋南北朝" },
        { value: "唐", label: "唐" },
        { value: "宋", label: "宋" },
        { value: "元", label: "元" },
        { value: "明", label: "明" },
        { value: "清", label: "清" },
        { value: "现当代", label: "现当代" },
      ],
      forms: [
        { value: "诗", label: "诗", subcategories: ["五言绝句", "七言绝句", "五言律诗", "七言律诗", "古体诗"] },
        { value: "词", label: "词", subcategories: [] },
        { value: "曲", label: "曲", subcategories: [] },
        { value: "赋", label: "赋", subcategories: [] },
        { value: "现代诗", label: "现代诗", subcategories: [] },
      ],
    },
    {
      country: "美国",
      label: "美国",
      eras: [
        { value: "浪漫主义", label: "浪漫主义" },
        { value: "现代", label: "现代" },
        { value: "当代", label: "当代" },
      ],
      forms: [
        { value: "Sonnet", label: "十四行诗", subcategories: [] },
        { value: "Free Verse", label: "自由诗", subcategories: [] },
      ],
    },
    {
      country: "英国",
      label: "英国",
      eras: [
        { value: "文艺复兴", label: "文艺复兴" },
        { value: "浪漫主义", label: "浪漫主义" },
        { value: "现代", label: "现代" },
      ],
      forms: [
        { value: "Sonnet", label: "十四行诗", subcategories: [] },
        { value: "Free Verse", label: "自由诗", subcategories: [] },
        { value: "Ode", label: "颂歌", subcategories: [] },
      ],
    },
    {
      country: "法国",
      label: "法国",
      eras: [
        { value: "浪漫主义", label: "浪漫主义" },
        { value: "象征主义", label: "象征主义" },
        { value: "现代", label: "现代" },
      ],
      forms: [
        { value: "Sonnet", label: "十四行诗", subcategories: [] },
        { value: "Free Verse", label: "自由诗", subcategories: [] },
      ],
    },
    {
      country: "日本",
      label: "日本",
      eras: [
        { value: "古典", label: "古典" },
        { value: "现代", label: "现代" },
      ],
      forms: [
        { value: "Haiku", label: "俳句", subcategories: [] },
        { value: "Tanka", label: "短歌", subcategories: [] },
      ],
    },
    {
      country: "德国",
      label: "德国",
      eras: [
        { value: "浪漫主义", label: "浪漫主义" },
        { value: "现代", label: "现代" },
      ],
      forms: [
        { value: "Sonnet", label: "十四行诗", subcategories: [] },
        { value: "Free Verse", label: "自由诗", subcategories: [] },
      ],
    },
  ],
  languages: [
    { value: "", label: "不限" },
    { value: "zh", label: "中文" },
    { value: "en", label: "英文" },
    { value: "fr", label: "法文" },
    { value: "ja", label: "日文" },
    { value: "de", label: "德文" },
  ],
  themes: ["山水", "爱情", "离别", "战争", "哲理", "田园", "边塞", "自然", "季节", "思乡", "友情"],
  result_counts: [5, 10, 20],
};

export default function HomePage() {
  const {
    searchMode,
    inputMode,
    textInput,
    imageFile,
    filters,
    topK,
    isSearching,
    isDarkMode,
    browseFilters,
    browsePage,
    browsePageSize,
    keywordPage,
    keywordPageSize,
    setFilterOptions,
    setResults,
    setSearching,
    setSearchError,
    setKeywordResults,
    setBrowseResults,
    toggleDarkMode,
  } = useAppStore();

  // 加载筛选选项
  useEffect(() => {
    getFilterOptions()
      .then(setFilterOptions)
      .catch(() => setFilterOptions(FALLBACK_OPTIONS));
  }, [setFilterOptions]);

  // 执行语义搜索
  const handleSemanticSearch = useCallback(async () => {
    const hasText = textInput.trim().length > 0;
    const hasImage = imageFile !== null;

    if (!hasText && !hasImage) {
      setSearchError("请输入文字或上传图片");
      return;
    }

    setSearching(true);
    setSearchError(null);

    try {
      let response;

      if (inputMode === "text" && hasText) {
        response = await searchByText(textInput, filters, topK);
      } else if (inputMode === "image" && hasImage) {
        response = await searchByImage(imageFile, filters, topK);
      } else if (inputMode === "mixed" && hasImage && hasText) {
        response = await searchByMixed(imageFile, textInput, filters, topK);
      } else if (inputMode === "mixed" && hasText) {
        response = await searchByText(textInput, filters, topK);
      } else if (inputMode === "mixed" && hasImage) {
        response = await searchByImage(imageFile, filters, topK);
      } else {
        setSearchError("请提供有效的输入");
        setSearching(false);
        return;
      }

      setResults(response.results, response.total, response.query_time_ms);
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "检索失败，请稍后重试");
    } finally {
      setSearching(false);
    }
  }, [inputMode, textInput, imageFile, filters, topK, setResults, setSearching, setSearchError]);

  // 执行关键字搜索
  const handleKeywordSearch = useCallback(async (page: number = 1) => {
    if (!textInput.trim()) {
      setSearchError("请输入关键词");
      return;
    }

    setSearching(true);
    setSearchError(null);

    try {
      const response = await searchByKeyword(textInput, filters, page, keywordPageSize);
      setKeywordResults(
        response.results,
        response.total,
        response.page,
        response.page_size,
        response.query_time_ms,
      );
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "搜索失败，请稍后重试");
    } finally {
      setSearching(false);
    }
  }, [textInput, filters, keywordPageSize, setKeywordResults, setSearching, setSearchError]);

  // 执行维度浏览
  const handleBrowse = useCallback(async (page: number = 1) => {
    setSearching(true);
    setSearchError(null);

    try {
      const response = await browsePoems({
        country: browseFilters.country,
        dynasty: browseFilters.dynasty,
        author: browseFilters.author,
        form: browseFilters.form,
        language: browseFilters.language,
        show_traditional: browseFilters.show_traditional,
        page,
        page_size: browsePageSize,
      });
      setBrowseResults(response.results, response.total, response.page, response.page_size);
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "浏览失败，请稍后重试");
    } finally {
      setSearching(false);
    }
  }, [browseFilters, browsePageSize, setBrowseResults, setSearching, setSearchError]);

  // 统一搜索入口
  const handleSearch = useCallback(() => {
    if (searchMode === "semantic") {
      handleSemanticSearch();
    } else if (searchMode === "keyword") {
      handleKeywordSearch(1);
    } else if (searchMode === "browse") {
      handleBrowse(1);
    }
  }, [searchMode, handleSemanticSearch, handleKeywordSearch, handleBrowse]);

  // 搜索按钮文案
  const searchButtonLabel = {
    semantic: isSearching ? "检索中…" : "🔍 寻诗",
    keyword: isSearching ? "搜索中…" : "🔍 搜索",
    browse: isSearching ? "加载中…" : "📚 浏览",
  }[searchMode];

  return (
    <div className="flex min-h-screen flex-col">
      {/* 顶部导航栏 */}
      <header className="sticky top-0 z-50 border-b bg-background/80 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <span className="text-2xl">📜</span>
            <h1 className="text-lg font-bold tracking-tight">以诗寻意</h1>
            <span className="hidden text-xs text-muted-foreground sm:inline">
              Image2Poetry
            </span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={toggleDarkMode}
            className="text-lg"
          >
            {isDarkMode ? "🌞" : "🌙"}
          </Button>
        </div>
      </header>

      {/* 主内容区 */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8">
        <div className="grid gap-8 lg:grid-cols-[1fr_320px]">
          {/* 左侧: 输入 + 结果 */}
          <div className="space-y-6">
            {/* 输入区 */}
            <section>
              <SearchInput />
              <div className="mt-4 flex justify-end">
                <Button
                  data-search
                  size="lg"
                  onClick={handleSearch}
                  disabled={isSearching}
                  className="min-w-[120px]"
                >
                  {searchButtonLabel}
                </Button>
              </div>
            </section>

            {/* 结果区 */}
            <section>
              <ResultsPanel />
            </section>
          </div>

          {/* 右侧: 筛选面板 */}
          <aside className="hidden lg:block">
            <div className="sticky top-20">
              <FilterPanel />
            </div>
          </aside>
        </div>
      </main>

      {/* 底部 */}
      <footer className="border-t py-4 text-center text-xs text-muted-foreground">
        <p>Image2Poetry · 基于 Qwen3-VL-Embedding 的图文配诗检索系统</p>
      </footer>

      {/* 详情弹窗 */}
      <PoemDetailDialog />
    </div>
  );
}
