import { Link } from 'react-router-dom';
import { ExternalLink, Filter, Globe2 } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { buttonVariants } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { inferPlatformSource, storedSourceForCollector } from './utils';
import type { PlatformGroup } from './types';

const PLATFORM_STATUS: Record<string, { label: string; hint: string; className: string }> = {
  auto: { label: '已采集', hint: '面板自动监控', className: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-500' },
  semi: { label: '半自动', hint: '浏览器源·需登录态，走本机 localagent', className: 'border-sky-500/35 bg-sky-500/10 text-sky-500' },
  scrape: { label: '可爬未接入', hint: '已验证页面可解析，还没写成采集源', className: 'border-amber-500/35 bg-amber-500/10 text-amber-500' },
  manual: { label: '仅手动', hint: '爬不了或不值得爬，只能手动刷', className: 'border-line-strong bg-elevated text-muted' },
  blocked: { label: '大陆排除', hint: '平台合同级排除中国大陆，别浪费时间', className: 'border-red-500/35 bg-red-500/10 text-red-500' },
};

interface PlatformDirectoryProps {
  groups: PlatformGroup[];
  configuredSources: string[];
  observedSources: string[];
  onDeepLink: (source: string) => void;
}

export function PlatformDirectory({ groups, configuredSources, observedSources, onDeepLink }: PlatformDirectoryProps) {
  if (!groups.length) {
    return <div className="rounded-xl border border-line bg-surface py-14 text-center text-sm text-muted">config.json 里还没有 platforms 数据</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2 text-xs text-muted">
        <span className="font-medium text-secondary">标记：</span>
        {Object.entries(PLATFORM_STATUS).map(([key, status]) => <Badge key={key} variant="outline" className={cn('px-1.5 py-0 text-[10px]', status.className)} title={status.hint}>{status.label}</Badge>)}
      </div>

      {groups.map((group) => (
        <section key={group.group} className="space-y-3">
          <div>
            <h2 className="section-title">{group.group}</h2>
            {group.hint && <p className="-mt-2 text-xs leading-relaxed text-muted">{group.hint}</p>}
          </div>
          <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3 3xl:grid-cols-4">
            {group.items.map((platform) => {
              const status = platform.st && PLATFORM_STATUS[platform.st] ? PLATFORM_STATUS[platform.st] : null;
              const sourceKey = inferPlatformSource(platform, configuredSources);
              const source = sourceKey ? storedSourceForCollector(sourceKey, observedSources) : null;
              return (
                <article key={`${group.group}-${platform.name}`} className="flex min-h-40 flex-col rounded-xl border border-line bg-surface p-4 shadow-sm transition-colors hover:border-line-strong">
                  <div className="flex items-start justify-between gap-3">
                    <a href={platform.url} target="_blank" rel="noopener" className="inline-flex min-w-0 items-center gap-1.5 text-sm font-semibold text-foreground hover:text-accent hover:no-underline">
                      <Globe2 className="h-4 w-4 flex-none text-accent" /><span className="truncate">{platform.name}</span><ExternalLink className="h-3 w-3 flex-none text-muted" />
                    </a>
                    {status && <Badge variant="outline" className={cn('flex-none px-1.5 py-0 text-[10px]', status.className)} title={status.hint}>{status.label}</Badge>}
                  </div>
                  {platform.desc && <p className="mt-2 text-xs leading-relaxed text-secondary">{platform.desc}</p>}
                  {platform.note && <p className="mt-2 rounded-lg bg-elevated/70 px-2.5 py-2 text-[11px] leading-relaxed text-muted">{platform.note}</p>}
                  {platform.links && platform.links.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {platform.links.map(([label, url]) => (
                        <a key={`${platform.name}-${label}`} href={url} target="_blank" rel="noopener" className="chip hover:border-accent/40 hover:text-accent hover:no-underline">{label}</a>
                      ))}
                    </div>
                  )}
                  <div className="mt-auto flex items-center justify-between gap-2 pt-4">
                    {source ? (
                      <Link
                        to={`/jobs?source=${encodeURIComponent(source)}`}
                        onClick={() => onDeepLink(source)}
                        className={buttonVariants({ variant: 'outline', size: 'sm', className: 'h-7 px-2 text-xs' })}
                      >
                        <Filter />筛选 {sourceKey} 岗位 →
                      </Link>
                    ) : (
                      <span className="text-[11px] text-muted">未接入采集源</span>
                    )}
                    {source && <span className="font-mono text-[10px] text-muted" title={`按已入库来源标签筛选`}>source={source}</span>}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
