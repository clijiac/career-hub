import { Link, useParams } from 'react-router-dom';
import { ChevronRight, FileText, Folder } from 'lucide-react';
import { learnApi } from '@/lib/api';
import { routeForInternalHref } from '@/lib/links';
import { useAsyncData } from '@/lib/useAsync';
import { Badge } from '@/components/ui/badge';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

export default function DirIndexPage() {
  const params = useParams();
  const dir = decodeURIComponent(params['*'] || '').replace(/^\/+|\/+$/g, '');
  const { data, loading, error, reload } = useAsyncData(() => learnApi.dir(dir), [dir]);
  if (loading) return <LoadingBlock label="正在加载目录…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data) return null;
  return (
    <div className="mx-auto max-w-5xl 3xl:max-w-[1440px] page-stack">
      <section className="route-hero">
        <div>
          <Badge variant="success" className="mb-3">INDEX</Badge>
          <h1 className="hero-title">{dir || 'agent-learning'}/</h1>
          <p className="hero-subtitle">目录索引 · {data.items.length} 项</p>
        </div>
      </section>
      <div className="grid gap-2.5 md:grid-cols-2 3xl:grid-cols-3">
        {data.items.map((item) => {
          const route = routeForInternalHref(item.url);
          const body = (
            <>
              {item.is_dir ? <Folder className="h-4 w-4 text-accent" /> : <FileText className="h-4 w-4 text-muted" />}
              <span className="min-w-0 flex-1"><span className="block truncate font-medium">{item.name}{item.is_dir ? '/' : ''}</span>{item.title !== item.name && <span className="block truncate text-xs text-muted">{item.title}</span>}</span>
              <ChevronRight className="h-4 w-4 text-muted" />
            </>
          );
          return route ? <Link key={item.path} to={route} className="dir-item">{body}</Link> : <a key={item.path} href={item.url} target="_blank" rel="noreferrer" className="dir-item">{body}</a>;
        })}
      </div>
    </div>
  );
}
