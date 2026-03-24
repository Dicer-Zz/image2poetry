"use client";

import { useEffect, useMemo } from "react";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { useAppStore } from "@/store/use-app-store";
import { getDimensionStats, type CountryFilterConfig } from "@/lib/api";

function ToggleBadge({
  label,
  selected,
  onClick,
}: {
  label: string;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <Badge
      variant={selected ? "default" : "outline"}
      className="cursor-pointer select-none transition-colors hover:bg-primary/80 hover:text-primary-foreground"
      onClick={onClick}
    >
      {label}
    </Badge>
  );
}

function SemanticFilters() {
  const { filters, setFilters, topK, setTopK, filterOptions, resetFilters } =
    useAppStore();

  // 根据已选国家获取联动配置
  const activeConfigs: CountryFilterConfig[] = useMemo(() => {
    if (!filterOptions) return [];
    if (filters.countries.length === 0) return filterOptions.country_configs;
    return filterOptions.country_configs.filter((c) =>
      filters.countries.includes(c.country)
    );
  }, [filters.countries, filterOptions]);

  // 联动: 可用的时代和形式选项
  const availableEras = useMemo(() => {
    const eras = new Map<string, string>();
    activeConfigs.forEach((c) => c.eras.forEach((e) => eras.set(e.value, e.label)));
    return Array.from(eras.entries()).map(([value, label]) => ({ value, label }));
  }, [activeConfigs]);

  const availableForms = useMemo(() => {
    const forms = new Map<string, string>();
    activeConfigs.forEach((c) =>
      c.forms.forEach((f) => {
        forms.set(f.value, f.label);
        f.subcategories?.forEach((sub) => forms.set(sub, sub));
      })
    );
    return Array.from(forms.entries()).map(([value, label]) => ({ value, label }));
  }, [activeConfigs]);

  const toggleFilter = (
    key: "countries" | "eras" | "forms" | "themes",
    value: string
  ) => {
    const current = filters[key] as string[];
    const next = current.includes(value)
      ? current.filter((v) => v !== value)
      : [...current, value];
    setFilters({ [key]: next });
  };

  if (!filterOptions) return null;

  return (
    <>
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-foreground">筛选条件</h3>
        <Button variant="ghost" size="sm" onClick={resetFilters}>
          重置
        </Button>
      </div>

      <Separator />

      {/* 地区/国家 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">地区 / 国家</Label>
        <div className="flex flex-wrap gap-1.5">
          {filterOptions.countries.map((c) => (
            <ToggleBadge
              key={c.value}
              label={c.label}
              selected={filters.countries.includes(c.value)}
              onClick={() => toggleFilter("countries", c.value)}
            />
          ))}
        </div>
      </div>

      {/* 时代 (联动) */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">时代</Label>
        <div className="flex flex-wrap gap-1.5">
          {availableEras.map((e) => (
            <ToggleBadge
              key={e.value}
              label={e.label}
              selected={filters.eras.includes(e.value)}
              onClick={() => toggleFilter("eras", e.value)}
            />
          ))}
        </div>
      </div>

      {/* 诗歌形式 (联动) */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">诗歌形式</Label>
        <div className="flex flex-wrap gap-1.5">
          {availableForms.map((f) => (
            <ToggleBadge
              key={f.value}
              label={f.label}
              selected={filters.forms.includes(f.value)}
              onClick={() => toggleFilter("forms", f.value)}
            />
          ))}
        </div>
      </div>

      {/* 语言 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">语言</Label>
        <Select
          value={filters.language || "__all__"}
          onValueChange={(v) => setFilters({ language: v === "__all__" || v === null ? "" : v })}
        >
          <SelectTrigger className="w-[160px]">
            <SelectValue placeholder="不限" />
          </SelectTrigger>
          <SelectContent>
            {filterOptions.languages.map((l) => (
              <SelectItem key={l.value || "__all__"} value={l.value || "__all__"}>
                {l.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* 主题 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">主题</Label>
        <div className="flex flex-wrap gap-1.5">
          {filterOptions.themes.map((t) => (
            <ToggleBadge
              key={t}
              label={t}
              selected={filters.themes.includes(t)}
              onClick={() => toggleFilter("themes", t)}
            />
          ))}
        </div>
      </div>

      {/* 返回数量 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">返回数量</Label>
        <Select value={String(topK)} onValueChange={(v) => setTopK(Number(v ?? topK))}>
          <SelectTrigger className="w-[100px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {filterOptions.result_counts.map((n) => (
              <SelectItem key={n} value={String(n)}>
                {n} 首
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
    </>
  );
}

function BrowseFilters() {
  const { browseFilters, setBrowseFilters, dimensionStats, setDimensionStats, resetBrowseFilters } =
    useAppStore();

  // 加载维度统计
  useEffect(() => {
    if (!dimensionStats) {
      getDimensionStats()
        .then(setDimensionStats)
        .catch(() => {});
    }
  }, [dimensionStats, setDimensionStats]);

  if (!dimensionStats) {
    return <p className="text-sm text-muted-foreground">加载统计数据中…</p>;
  }

  return (
    <>
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-foreground">浏览筛选</h3>
        <Button variant="ghost" size="sm" onClick={resetBrowseFilters}>
          重置
        </Button>
      </div>

      <Separator />

      {/* 数据统计概览 */}
      <div className="grid grid-cols-2 gap-2 text-center">
        <div className="rounded-lg bg-muted/50 p-2">
          <p className="text-lg font-bold text-primary">{dimensionStats.total_poems.toLocaleString()}</p>
          <p className="text-xs text-muted-foreground">首诗词</p>
        </div>
        <div className="rounded-lg bg-muted/50 p-2">
          <p className="text-lg font-bold text-primary">{dimensionStats.total_authors.toLocaleString()}</p>
          <p className="text-xs text-muted-foreground">位作者</p>
        </div>
      </div>

      <Separator />

      {/* 国家 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">国家</Label>
        <div className="flex flex-wrap gap-1.5">
          <ToggleBadge
            label="全部"
            selected={!browseFilters.country}
            onClick={() => setBrowseFilters({ country: "", dynasty: "" })}
          />
          {dimensionStats.countries.map((c) => (
            <ToggleBadge
              key={c.value}
              label={`${c.value} (${c.count})`}
              selected={browseFilters.country === c.value}
              onClick={() =>
                setBrowseFilters({
                  country: browseFilters.country === c.value ? "" : c.value,
                  dynasty: "",
                })
              }
            />
          ))}
        </div>
      </div>

      {/* 朝代/时代 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">朝代 / 时代</Label>
        <div className="flex flex-wrap gap-1.5">
          <ToggleBadge
            label="全部"
            selected={!browseFilters.dynasty}
            onClick={() => setBrowseFilters({ dynasty: "" })}
          />
          {dimensionStats.dynasties.map((d) => (
            <ToggleBadge
              key={d.value}
              label={`${d.value} (${d.count})`}
              selected={browseFilters.dynasty === d.value}
              onClick={() =>
                setBrowseFilters({
                  dynasty: browseFilters.dynasty === d.value ? "" : d.value,
                })
              }
            />
          ))}
        </div>
      </div>

      {/* 作者 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">作者</Label>
        <Input
          type="text"
          placeholder="输入作者名…"
          value={browseFilters.author}
          onChange={(e) => setBrowseFilters({ author: e.target.value })}
          className="h-8 text-sm"
        />
      </div>

      {/* 语言 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">语言</Label>
        <div className="flex flex-wrap gap-1.5">
          <ToggleBadge
            label="全部"
            selected={!browseFilters.language}
            onClick={() => setBrowseFilters({ language: "" })}
          />
          {dimensionStats.languages.map((l) => (
            <ToggleBadge
              key={l.value}
              label={`${l.value} (${l.count})`}
              selected={browseFilters.language === l.value}
              onClick={() =>
                setBrowseFilters({
                  language: browseFilters.language === l.value ? "" : l.value,
                })
              }
            />
          ))}
        </div>
      </div>

      {/* 诗歌形式 */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">形式</Label>
        <div className="flex flex-wrap gap-1.5">
          <ToggleBadge
            label="全部"
            selected={!browseFilters.form}
            onClick={() => setBrowseFilters({ form: "" })}
          />
          {dimensionStats.forms.map((f) => (
            <ToggleBadge
              key={f.value}
              label={`${f.value} (${f.count})`}
              selected={browseFilters.form === f.value}
              onClick={() =>
                setBrowseFilters({
                  form: browseFilters.form === f.value ? "" : f.value,
                })
              }
            />
          ))}
        </div>
      </div>
    </>
  );
}

export function FilterPanel() {
  const { searchMode } = useAppStore();

  return (
    <div className="space-y-5 rounded-xl border bg-card p-5 shadow-sm">
      {searchMode === "browse" ? <BrowseFilters /> : <SemanticFilters />}
    </div>
  );
}
