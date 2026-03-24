"use client";

import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAppStore } from "@/store/use-app-store";
import { getPoemDetail, type PoemResult, type KeywordPoemResult, type BrowsePoemItem } from "@/lib/api";

function ScoreBar({ score }: { score: number }) {
  const percent = Math.round(score * 100);
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-muted">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${percent}%` }}
        />
      </div>
      <span className="text-xs text-muted-foreground">{percent}%</span>
    </div>
  );
}

// 通用诗词卡片组件
function PoemCard({
  poemId,
  title,
  author,
  contentSnippet,
  country,
  dynastyOrEra,
  form,
  score,
  isTraditional,
}: {
  poemId: string;
  title: string;
  author: string;
  contentSnippet: string;
  country: string;
  dynastyOrEra: string;
  form: string;
  score?: number;
  isTraditional?: boolean;
}) {
  const { setSelectedPoem, setDetailOpen } = useAppStore();

  const handleClick = async () => {
    try {
      const detail = await getPoemDetail(poemId);
      setSelectedPoem(detail);
      setDetailOpen(true);
    } catch {
      setSelectedPoem({
        id: poemId,
        title,
        author,
        content: contentSnippet,
        dynasty_or_era: dynastyOrEra,
        country,
        language: "",
        form,
        tags: [],
        translation_zh: null,
        source: "",
        source_url: null,
      });
      setDetailOpen(true);
    }
  };

  return (
    <Card
      className="cursor-pointer transition-all hover:shadow-md hover:border-primary/30"
      onClick={handleClick}
    >
      <CardHeader className="pb-2">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <h4 className="font-serif text-lg font-semibold leading-tight truncate">
              {title}
            </h4>
            <p className="mt-1 text-sm text-muted-foreground">
              {author}
              {dynastyOrEra && (
                <span className="ml-1 text-xs">({dynastyOrEra})</span>
              )}
            </p>
          </div>
          {score !== undefined && <ScoreBar score={score} />}
        </div>
      </CardHeader>
      <CardContent>
        <p className="whitespace-pre-line font-serif text-base leading-relaxed text-foreground/90">
          {contentSnippet}
        </p>
        <div className="mt-3 flex gap-1.5">
          <Badge variant="secondary" className="text-xs">
            {country}
          </Badge>
          <Badge variant="secondary" className="text-xs">
            {form}
          </Badge>
          {isTraditional && (
            <Badge variant="outline" className="text-xs">
              繁体
            </Badge>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

// 分页控件
function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}) {
  const totalPages = Math.ceil(total / pageSize);
  if (totalPages <= 1) return null;

  return (
    <div className="flex items-center justify-center gap-2 py-4">
      <Button
        variant="outline"
        size="sm"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
      >
        上一页
      </Button>
      <span className="text-sm text-muted-foreground">
        第 {page} / {totalPages} 页
      </span>
      <Button
        variant="outline"
        size="sm"
        disabled={page >= totalPages}
        onClick={() => onPageChange(page + 1)}
      >
        下一页
      </Button>
    </div>
  );
}

// 语义搜索结果
function SemanticResults() {
  const { results, totalResults, queryTimeMs, isSearching, searchError } =
    useAppStore();

  if (isSearching) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <p className="mt-4 text-sm text-muted-foreground">正在寻找最匹配的诗句…</p>
      </div>
    );
  }

  if (searchError) {
    return (
      <div className="rounded-xl border border-destructive/20 bg-destructive/5 p-6 text-center">
        <p className="text-sm text-destructive">{searchError}</p>
      </div>
    );
  }

  if (results.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center">
        <div className="text-6xl">📜</div>
        <h3 className="mt-4 text-lg font-medium text-foreground">
          以文寻诗，以图觅句
        </h3>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          输入一段文字或上传一张图片，系统将为你从万千诗词中匹配最合适的诗句
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>找到 {totalResults} 首匹配诗词</span>
        <span>耗时 {queryTimeMs.toFixed(0)} ms</span>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {results.map((poem) => (
          <PoemCard
            key={poem.poem_id}
            poemId={poem.poem_id}
            title={poem.title}
            author={poem.author}
            contentSnippet={poem.content_snippet}
            country={poem.country}
            dynastyOrEra={poem.dynasty_or_era}
            form={poem.form}
            score={poem.score}
            isTraditional={poem.is_traditional}
          />
        ))}
      </div>
    </div>
  );
}

// 关键字搜索结果
function KeywordResults() {
  const {
    keywordResults, keywordTotal, keywordPage, keywordPageSize, keywordTimeMs,
    isSearching, searchError,
  } = useAppStore();

  if (isSearching) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <p className="mt-4 text-sm text-muted-foreground">正在搜索关键词…</p>
      </div>
    );
  }

  if (searchError) {
    return (
      <div className="rounded-xl border border-destructive/20 bg-destructive/5 p-6 text-center">
        <p className="text-sm text-destructive">{searchError}</p>
      </div>
    );
  }

  if (keywordResults.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center">
        <div className="text-6xl">🔍</div>
        <h3 className="mt-4 text-lg font-medium text-foreground">
          关键字搜索
        </h3>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          输入关键词精确搜索诗词，支持搜索标题、内容和作者
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>找到 {keywordTotal} 首匹配诗词</span>
        <span>耗时 {keywordTimeMs.toFixed(0)} ms</span>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {keywordResults.map((poem) => (
          <PoemCard
            key={poem.poem_id}
            poemId={poem.poem_id}
            title={poem.title}
            author={poem.author}
            contentSnippet={poem.content_snippet}
            country={poem.country}
            dynastyOrEra={poem.dynasty_or_era}
            form={poem.form}
            isTraditional={poem.is_traditional}
          />
        ))}
      </div>
      <Pagination
        page={keywordPage}
        pageSize={keywordPageSize}
        total={keywordTotal}
        onPageChange={() => {
          // 翻页由 page.tsx 处理
        }}
      />
    </div>
  );
}

// 维度浏览结果
function BrowseResults() {
  const {
    browseResults, browseTotal, browsePage, browsePageSize,
    isSearching, searchError,
  } = useAppStore();

  if (isSearching) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <p className="mt-4 text-sm text-muted-foreground">正在加载…</p>
      </div>
    );
  }

  if (searchError) {
    return (
      <div className="rounded-xl border border-destructive/20 bg-destructive/5 p-6 text-center">
        <p className="text-sm text-destructive">{searchError}</p>
      </div>
    );
  }

  if (browseResults.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center">
        <div className="text-6xl">📚</div>
        <h3 className="mt-4 text-lg font-medium text-foreground">
          维度浏览
        </h3>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          选择筛选条件后点击「浏览」，按国家、朝代、作者等维度浏览诗词
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>共 {browseTotal} 首诗词</span>
        <span>第 {browsePage} 页 · 每页 {browsePageSize} 首</span>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {browseResults.map((poem) => (
          <PoemCard
            key={poem.poem_id}
            poemId={poem.poem_id}
            title={poem.title}
            author={poem.author}
            contentSnippet={poem.content_snippet}
            country={poem.country}
            dynastyOrEra={poem.dynasty_or_era}
            form={poem.form}
            isTraditional={poem.is_traditional}
          />
        ))}
      </div>
      <Pagination
        page={browsePage}
        pageSize={browsePageSize}
        total={browseTotal}
        onPageChange={() => {
          // 翻页由 page.tsx 处理
        }}
      />
    </div>
  );
}

export function ResultsPanel() {
  const { searchMode } = useAppStore();

  if (searchMode === "keyword") return <KeywordResults />;
  if (searchMode === "browse") return <BrowseResults />;
  return <SemanticResults />;
}
