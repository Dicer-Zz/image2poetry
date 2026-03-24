"use client";

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
import { useAppStore } from "@/store/use-app-store";

export function PoemDetailDialog() {
  const { selectedPoem, isDetailOpen, setDetailOpen } = useAppStore();

  if (!selectedPoem) return null;

  return (
    <Dialog open={isDetailOpen} onOpenChange={setDetailOpen}>
      <DialogContent className="max-w-2xl max-h-[85vh]">
        <DialogHeader>
          <DialogTitle className="font-serif text-2xl">
            {selectedPoem.title}
          </DialogTitle>
          <p className="text-sm text-muted-foreground">
            {selectedPoem.author}
            {selectedPoem.dynasty_or_era && ` · ${selectedPoem.dynasty_or_era}`}
            {selectedPoem.country && ` · ${selectedPoem.country}`}
          </p>
        </DialogHeader>

        <ScrollArea className="max-h-[60vh] pr-4">
          <div className="space-y-6">
            {/* 原文 */}
            <div>
              <h4 className="mb-2 text-sm font-medium text-muted-foreground">
                原文
              </h4>
              <p className="whitespace-pre-line font-serif text-lg leading-loose">
                {selectedPoem.content}
              </p>
            </div>

            {/* 译文 */}
            {selectedPoem.translation_zh && (
              <>
                <Separator />
                <div>
                  <h4 className="mb-2 text-sm font-medium text-muted-foreground">
                    中文译文
                  </h4>
                  <p className="whitespace-pre-line text-base leading-relaxed text-foreground/80">
                    {selectedPoem.translation_zh}
                  </p>
                </div>
              </>
            )}

            <Separator />

            {/* 元信息 */}
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-muted-foreground">形式：</span>
                <span>{selectedPoem.form}</span>
              </div>
              <div>
                <span className="text-muted-foreground">语言：</span>
                <span>{selectedPoem.language}</span>
              </div>
            </div>

            {/* 标签 */}
            {selectedPoem.tags && selectedPoem.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {selectedPoem.tags.map((tag) => (
                  <Badge key={tag} variant="secondary">
                    {tag}
                  </Badge>
                ))}
              </div>
            )}

            {/* 来源 */}
            {selectedPoem.source && (
              <div className="text-xs text-muted-foreground">
                <span>数据来源：{selectedPoem.source}</span>
                {selectedPoem.source_url && (
                  <a
                    href={selectedPoem.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ml-2 underline hover:text-foreground"
                  >
                    查看原文
                  </a>
                )}
              </div>
            )}
          </div>
        </ScrollArea>
      </DialogContent>
    </Dialog>
  );
}
