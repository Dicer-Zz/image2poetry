"use client";

import { useCallback, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { useAppStore, type InputMode, type SearchMode } from "@/store/use-app-store";

const MODE_LABELS: Record<InputMode, string> = {
  text: "文字配诗",
  image: "图片配诗",
  mixed: "图文混合",
};

const SEARCH_MODE_LABELS: Record<SearchMode, { label: string; desc: string }> = {
  semantic: { label: "语义搜索", desc: "基于语义理解匹配诗词" },
  keyword: { label: "关键字搜索", desc: "按关键词精确匹配" },
  browse: { label: "维度浏览", desc: "按国家/朝代/作者筛选" },
};

export function SearchInput() {
  const {
    searchMode, setSearchMode,
    inputMode, setInputMode,
    textInput, setTextInput,
    imageFile, setImageFile, imagePreview,
  } = useAppStore();

  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      const file = e.dataTransfer.files?.[0];
      if (file && file.type.startsWith("image/")) {
        setImageFile(file);
      }
    },
    [setImageFile]
  );

  const handleFileSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) setImageFile(file);
    },
    [setImageFile]
  );

  return (
    <div className="space-y-4">
      {/* 搜索模式切换 */}
      <div className="flex gap-2 border-b pb-3">
        {(Object.keys(SEARCH_MODE_LABELS) as SearchMode[]).map((mode) => (
          <Button
            key={mode}
            variant={searchMode === mode ? "default" : "outline"}
            size="sm"
            onClick={() => setSearchMode(mode)}
            title={SEARCH_MODE_LABELS[mode].desc}
          >
            {SEARCH_MODE_LABELS[mode].label}
          </Button>
        ))}
      </div>

      {/* 语义搜索模式 */}
      {searchMode === "semantic" && (
        <>
          {/* 输入方式切换 */}
          <div className="flex gap-2">
            {(Object.keys(MODE_LABELS) as InputMode[]).map((mode) => (
              <Button
                key={mode}
                variant={inputMode === mode ? "default" : "outline"}
                size="sm"
                onClick={() => setInputMode(mode)}
              >
                {MODE_LABELS[mode]}
              </Button>
            ))}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {/* 图片上传区 */}
            {(inputMode === "image" || inputMode === "mixed") && (
              <div
                className="relative flex min-h-[200px] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-muted-foreground/25 bg-muted/40 transition-colors hover:border-primary/50 hover:bg-muted/60"
                onDrop={handleDrop}
                onDragOver={(e) => e.preventDefault()}
                onClick={() => fileInputRef.current?.click()}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={handleFileSelect}
                />

                {imagePreview ? (
                  <div className="relative h-full w-full p-2">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={imagePreview}
                      alt="Preview"
                      className="h-full max-h-[240px] w-full rounded-lg object-contain"
                    />
                    <Button
                      variant="destructive"
                      size="sm"
                      className="absolute right-3 top-3"
                      onClick={(e) => {
                        e.stopPropagation();
                        setImageFile(null);
                      }}
                    >
                      移除
                    </Button>
                  </div>
                ) : (
                  <div className="flex flex-col items-center gap-2 text-muted-foreground">
                    <svg className="h-10 w-10" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                    <p className="text-sm font-medium">拖拽图片到此处，或点击上传</p>
                    <p className="text-xs">支持 JPG、PNG、WebP</p>
                  </div>
                )}
              </div>
            )}

            {/* 文字输入框 */}
            {(inputMode === "text" || inputMode === "mixed") && (
              <div className={inputMode === "text" ? "md:col-span-2" : ""}>
                <Textarea
                  placeholder="输入一段描述、一句话、一种意境……系统将为你找到最匹配的诗句"
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  className="min-h-[200px] resize-none text-base leading-relaxed"
                />
              </div>
            )}
          </div>
        </>
      )}

      {/* 关键字搜索模式 */}
      {searchMode === "keyword" && (
        <div className="space-y-2">
          <Input
            type="text"
            placeholder="输入关键词搜索诗词，如：明月、春风、love、杜甫……"
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            className="h-12 text-base"
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                // 触发搜索 - 由 page.tsx 的 handleSearch 处理
                e.currentTarget.closest("section")
                  ?.querySelector<HTMLButtonElement>("button[data-search]")
                  ?.click();
              }
            }}
          />
          <p className="text-xs text-muted-foreground">
            基于倒排索引的精确匹配，支持中英文关键词，可搜索标题、内容、作者
          </p>
        </div>
      )}

      {/* 浏览模式 - 无输入框，使用筛选面板 */}
      {searchMode === "browse" && (
        <div className="rounded-xl border bg-muted/30 p-6 text-center">
          <div className="text-4xl mb-3">📚</div>
          <p className="text-sm text-muted-foreground">
            使用右侧筛选面板选择国家、朝代、作者等维度进行浏览
          </p>
          <p className="text-xs text-muted-foreground mt-1">
            点击「浏览」按钮加载符合条件的诗词列表
          </p>
        </div>
      )}
    </div>
  );
}
