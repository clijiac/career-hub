import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Command } from 'cmdk';
import { BookOpen, FileText, Home, LibraryBig, ListChecks, Moon, Route as RouteIcon, Sparkles, Sun, Terminal } from 'lucide-react';
import { toast } from 'sonner';
import { learnApi, type SearchEntry } from '@/lib/api';
import { routeForInternalHref } from '@/lib/links';
import { useThemeMode } from '@/lib/storage';
import { cn } from '@/lib/utils';

function entryRoute(entry: SearchEntry) {
  const p = entry.p.startsWith('/') ? entry.p : `/${entry.p}`;
  const base = routeForInternalHref(p) || p;
  return entry.a && !base.includes('#') ? `${base}#${entry.a}` : base;
}

function ActionItem({ icon, label, onSelect, shortcut }: { icon: React.ReactNode; label: string; onSelect: () => void; shortcut?: string }) {
  return (
    <Command.Item className="cmd-item" value={label} onSelect={onSelect}>
      {icon}<span className="flex-1 truncate">{label}</span>{shortcut && <span className="kbd">{shortcut}</span>}
    </Command.Item>
  );
}

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const navigate = useNavigate();
  const theme = useThemeMode();
  const [entries, setEntries] = useState<SearchEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState('');

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      const editing = target.matches('input, textarea, [contenteditable="true"]');
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        onOpenChange(!open);
      } else if (!editing && event.key === '/') {
        event.preventDefault();
        onOpenChange(true);
      } else if (event.key === 'Escape' && open) {
        onOpenChange(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onOpenChange]);

  useEffect(() => {
    if (!open || entries.length) return;
    setLoading(true);
    learnApi.searchIndex().then(setEntries).catch((err) => toast.error(`搜索索引加载失败: ${err.message}`)).finally(() => setLoading(false));
  }, [open, entries.length]);

  useEffect(() => {
    if (open) setQuery('');
  }, [open]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entries.slice(0, 10);
    return entries.filter((entry) => `${entry.t} ${entry.h} ${entry.x} ${entry.p}`.toLowerCase().includes(q)).slice(0, 24);
  }, [entries, query]);

  if (!open) return null;

  const go = (path: string) => {
    onOpenChange(false);
    navigate(path);
  };

  return (
    <div className="fixed inset-0 z-[180] bg-black/55 backdrop-blur-sm" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onOpenChange(false);
    }}>
      <div className="mx-auto mt-[11vh] w-[min(720px,calc(100vw-28px))] overflow-hidden rounded-2xl border border-line-strong bg-sidebar shadow-2xl">
        <Command shouldFilter={false} label="全局命令面板">
          <div className="cmd-input-wrap">
            <Terminal className="h-4 w-4 text-accent" />
            <Command.Input className="cmd-input" value={query} onValueChange={setQuery} placeholder={loading ? '正在加载搜索索引…' : '搜索文档 / 标题 / 自测，或输入命令…'} autoFocus />
          </div>
          <Command.List className="cmd-list">
            <Command.Empty className="cmd-empty">{loading ? '索引加载中…' : '没有匹配结果'}</Command.Empty>
            {filtered.length > 0 && (
              <Command.Group heading="学习内容" className="cmd-group">
                {filtered.map((entry, index) => (
                  <Command.Item
                    key={`${entry.p}-${entry.a}-${index}`}
                    className="cmd-item"
                    value={`${entry.t} ${entry.h}`}
                    onSelect={() => go(entryRoute(entry))}
                  >
                    {entry.p.includes('/quiz/') ? <ListChecks className="h-4 w-4 text-accent" /> : <BookOpen className="h-4 w-4 text-muted" />}
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm">{entry.h || entry.t}</span>
                      <span className="mt-0.5 block truncate text-xs text-muted">{entry.t}{entry.x ? ` · ${entry.x}` : ''}</span>
                    </span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
            <Command.Group heading="快速导航" className="cmd-group">
              <ActionItem icon={<Home />} label="回到首页" shortcut="Home" onSelect={() => go('/')} />
              <ActionItem icon={<RouteIcon />} label="打开学习路线" onSelect={() => go('/route')} />
              <ActionItem icon={<LibraryBig />} label="打开资料库" onSelect={() => go('/library')} />
              <ActionItem icon={<ListChecks />} label="打开自测索引" onSelect={() => go('/quiz')} />
              <ActionItem icon={<Sparkles />} label="打开 AI Studio" onSelect={() => go('/studio')} />
              <ActionItem icon={<FileText />} label="打开 Algo IDE" onSelect={() => go('/algo/')} />
              <ActionItem
                icon={theme.mode === 'dark' ? <Sun /> : <Moon />}
                label={theme.mode === 'dark' ? '切换为暖纸亮色主题' : '切换为石墨深色主题'}
                onSelect={() => {
                  theme.toggle();
                  onOpenChange(false);
                }}
              />
            </Command.Group>
          </Command.List>
          <div className={cn('border-t border-line px-4 py-2 text-[11px] text-muted')}>Enter 打开 · Esc 关闭 · / 或 Ctrl K 唤起</div>
        </Command>
      </div>
    </div>
  );
}
