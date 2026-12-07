import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink, FileText, Folder, Search } from 'lucide-react';
import { learnApi, type LibraryEntry } from '@/lib/api';
import { routeForInternalHref } from '@/lib/links';
import { useAsyncData } from '@/lib/useAsync';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

function SmartHref({ url, children, className }: { url: string | null; children: React.ReactNode; className?: string }) {
  if (!url) return null;
  const route = routeForInternalHref(url);
  if (route) return <Link to={route} className={className}>{children}</Link>;
  return <a href={url} target="_blank" rel="noreferrer" className={className}>{children}</a>;
}

function EntryRow({ entry }: { entry: LibraryEntry }) {
  return (
    <tr>
      <td><div className="font-medium">{entry.name}</div><div className="mt-0.5 text-xs text-muted">{entry.usage}</div></td>
      <td><Badge variant="secondary">{entry.type}</Badge></td>
      <td>
        <div className="flex flex-wrap gap-2">
          {entry.online.filter((o) => o.url).map((online) => <a key={online.label} href={online.url!} target="_blank" rel="noreferrer" className="table-link"><ExternalLink className="h-3 w-3" />{online.label}</a>)}
          {!entry.online.length && <span className="text-muted">—</span>}
        </div>
      </td>
      <td>
        <div className="flex flex-wrap gap-2">
          {entry.local.filter((l) => l.url).map((local) => (
            <SmartHref key={local.path} url={local.url} className="table-link">{local.is_dir ? <Folder className="h-3 w-3" /> : <FileText className="h-3 w-3" />}{local.rel}</SmartHref>
          ))}
          {!entry.local.some((l) => l.url) && <span className="text-xs text-muted">{entry.local_text || '—'}</span>}
        </div>
      </td>
    </tr>
  );
}

export default function LibraryPage() {
  const { data, loading, error, reload } = useAsyncData(() => learnApi.library(), []);
  const [query, setQuery] = useState('');
  const filtered = useMemo(() => {
    if (!data) return [];
    const q = query.trim().toLowerCase();
    if (!q) return data.entries;
    return data.entries.filter((entry) => `${entry.name} ${entry.cat} ${entry.category} ${entry.section} ${entry.type} ${entry.usage} ${entry.local_text}`.toLowerCase().includes(q));
  }, [data, query]);

  if (loading) return <LoadingBlock label="正在加载资料库…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data) return null;

  const grouped = new Map<string, LibraryEntry[]>();
  for (const entry of filtered) {
    const key = entry.category || entry.cat || '其他';
    grouped.set(key, [...(grouped.get(key) || []), entry]);
  }

  return (
    <div className="page-stack">
      <section className="route-hero">
        <div>
          <Badge variant="success" className="mb-3">LIBRARY</Badge>
          <h1 className="hero-title">学习资料库</h1>
          <p className="hero-subtitle">官方文档、书籍、源码、工具与本地语料的索引层。共 {data.count} 条资源。</p>
        </div>
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} className="pl-9" placeholder="搜索名称、分类、用途…" />
        </div>
      </section>
      {[...grouped.entries()].map(([category, entries]) => (
        <section key={category} className="overflow-hidden rounded-xl border border-line bg-surface">
          <div className="border-b border-line bg-elevated px-4 py-3"><h2 className="text-sm font-semibold">{category}</h2><p className="mt-0.5 text-xs text-muted">{entries.length} 条</p></div>
          <div className="table-wrap">
            <table className="library-table">
              <thead><tr><th>资源</th><th>类型</th><th>在线</th><th>本地</th></tr></thead>
              <tbody>{entries.map((entry, index) => <EntryRow key={`${entry.name}-${index}`} entry={entry} />)}</tbody>
            </table>
          </div>
        </section>
      ))}
      {!filtered.length && <div className="rounded-xl border border-dashed border-line-strong p-10 text-center text-sm text-muted">没有匹配的资源</div>}
    </div>
  );
}
