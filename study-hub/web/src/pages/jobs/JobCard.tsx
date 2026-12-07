import { Banknote, Building2, CalendarDays, Clock3, MapPin, Star } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import type { DisplayJob } from './types';

function matchBadgeClass(score: number) {
  if (score >= 5) return 'border-emerald-400/50 bg-emerald-500/15 text-emerald-500';
  if (score >= 4) return 'border-emerald-500/35 bg-emerald-500/10 text-emerald-500';
  if (score >= 3) return 'border-lime-500/30 bg-lime-500/10 text-lime-500';
  if (score >= 2) return 'border-amber-500/30 bg-amber-500/10 text-amber-500';
  return 'border-line-strong bg-elevated text-muted';
}

function statusBadgeClass(status: string) {
  if (status === 'offer') return 'border-emerald-500/40 bg-emerald-500/12 text-emerald-500';
  if (status === 'interview') return 'border-sky-500/35 bg-sky-500/10 text-sky-500';
  if (status === 'applied') return 'border-violet-500/35 bg-violet-500/10 text-violet-500';
  if (status === 'rejected') return 'border-red-500/30 bg-red-500/10 text-red-500';
  return 'border-line-strong bg-elevated text-muted';
}

interface JobCardProps {
  job: DisplayJob;
  statusLabel: string;
  evalResult?: string;
  onOpen: (job: DisplayJob) => void;
  onToggleFav: (job: DisplayJob) => void;
}

export function JobCard({ job, statusLabel, evalResult, onOpen, onToggleFav }: JobCardProps) {
  const score = Number(job.match || 0);
  const tracks = String(job.track || '').split(',').map((track) => track.trim()).filter(Boolean);
  const meta = [
    { icon: MapPin, value: job.location },
    { icon: Banknote, value: job.salary },
    { icon: CalendarDays, value: job.publish_time },
    { icon: Clock3, value: job.first_seen ? `入库 ${String(job.first_seen).slice(0, 10)}` : '' },
  ].filter((item) => item.value);

  return (
    <article
      className="group cursor-pointer rounded-xl border border-line bg-surface px-3 py-2.5 shadow-sm transition-all hover:-translate-y-px hover:border-accent/35 hover:bg-elevated/70 hover:shadow-md"
      role="button"
      tabIndex={0}
      onClick={() => onOpen(job)}
      onKeyDown={(event) => {
        if (event.target === event.currentTarget && (event.key === 'Enter' || event.key === ' ')) {
          event.preventDefault();
          onOpen(job);
        }
      }}
    >
      <div className="flex min-w-0 items-center gap-2">
        <button
          type="button"
          aria-label={job.fav ? '取消收藏' : '收藏'}
          className={cn('flex h-7 w-7 flex-none items-center justify-center rounded-md transition-colors hover:bg-accent-soft', job.fav ? 'text-amber-400' : 'text-muted hover:text-amber-400')}
          onClick={(event) => {
            event.stopPropagation();
            onToggleFav(job);
          }}
        >
          <Star className="h-4 w-4" fill={job.fav ? 'currentColor' : 'none'} />
        </button>
        <div className="min-w-0 flex-1">
          <div className="flex min-w-0 items-center gap-2">
            {job.url ? (
              <a
                href={String(job.url)}
                target="_blank"
                rel="noopener"
                className="truncate text-sm font-semibold text-foreground hover:text-accent hover:no-underline"
                onClick={(event) => event.stopPropagation()}
              >
                {job.title || '未命名岗位'}
              </a>
            ) : (
              <span className="truncate text-sm font-semibold text-foreground">{job.title || '未命名岗位'}</span>
            )}
            <span className="hidden truncate text-xs text-secondary sm:inline"><Building2 className="mr-1 inline h-3 w-3" />{job.company || '未知公司'}</span>
          </div>
        </div>
        <Badge variant="secondary" className="hidden flex-none px-1.5 py-0 text-[10px] md:inline-flex">{job.source || '未知来源'}</Badge>
        {job.dups && job.dups.length > 0 && (
          <Badge variant="outline" className="flex-none px-1.5 py-0 text-[10px]" title={`同岗其他来源：\n${job.dups.join('\n')}`}>+{job.dups.length}同源</Badge>
        )}
        {evalResult && <Badge variant="success" className="hidden max-w-52 flex-none truncate px-1.5 py-0 text-[10px] lg:inline-flex" title={`career-ops 深评结果：${evalResult}`}>{evalResult}</Badge>}
        {job.tracked ? (
          <Badge variant="success" className="flex-none px-1.5 py-0 text-[10px]" title={job.next_action ? `下一步：${job.next_action}` : '已加入 JD 追踪'}>
            {job.round_label ? `追踪·${job.round_label}` : '追踪中'}
          </Badge>
        ) : null}
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 font-mono text-[11px]', matchBadgeClass(score))} title={`CV匹配 ${score || '?'}/5${job.match_hits?.length ? `\n命中：${job.match_hits.join('、')}` : ''}`}>◆{score || '?'}</Badge>
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 text-[10px]', statusBadgeClass(String(job.status || '')))}>{statusLabel}</Badge>
      </div>
      <div className="mt-1.5 flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 pl-9 text-[11px] text-muted">
        <span className="truncate text-xs text-secondary sm:hidden">{job.company || '未知公司'}</span>
        {meta.map((item, index) => {
          const Icon = item.icon;
          return <span key={index} className="inline-flex min-w-0 items-center gap-1"><Icon className="h-3 w-3 flex-none" /><span className="truncate">{String(item.value)}</span></span>;
        })}
        {tracks.map((track) => <span key={track} className="chip accent px-1.5 py-0 text-[10px]">{track}</span>)}
      </div>
    </article>
  );
}
