import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlarmClock, Banknote, CalendarClock, Columns3, Download, LayoutList, Mail, Search, Target } from 'lucide-react';
import { icsUrl, trackApi, type TrackSchedule, type TrackStatusOption, type TrackedJobItem } from '@/lib/api';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { cn } from '@/lib/utils';
import { formatError } from './utils';

const selectClass = 'h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35';

function parseTime(value?: string): number {
  if (!value) return 0;
  const ts = Date.parse(value.replace(' ', 'T'));
  return Number.isFinite(ts) ? ts : 0;
}

function countdownLabel(startAt: string | undefined, now: number): string {
  const ts = parseTime(startAt);
  if (!ts) return '';
  const diff = ts - now;
  if (diff <= -30 * 60000) return '已过期';
  if (diff <= 0) return '进行中';
  const mins = Math.round(diff / 60000);
  if (mins < 60) return `${mins}分钟后`;
  const hours = Math.round(mins / 60);
  if (hours < 48) return `${hours}小时后`;
  return `${Math.round(hours / 24)}天后`;
}

function statusBadgeClass(status: string) {
  if (status === 'offer') return 'border-emerald-500/40 bg-emerald-500/12 text-emerald-500';
  if (status === 'interview') return 'border-sky-500/35 bg-sky-500/10 text-sky-500';
  if (status === 'applied' || status === 'screening') return 'border-violet-500/35 bg-violet-500/10 text-violet-500';
  if (status === 'assessment') return 'border-amber-500/35 bg-amber-500/10 text-amber-500';
  if (status === 'rejected' || status === 'withdrawn') return 'border-red-500/30 bg-red-500/10 text-red-500';
  if (status === 'preparing') return 'border-lime-500/30 bg-lime-500/10 text-lime-500';
  return 'border-line-strong bg-elevated text-muted';
}

function priorityMeta(priority: number | undefined) {
  const p = Number(priority ?? 2);
  if (p <= 0) return { label: 'P0', cls: 'border-red-500/40 bg-red-500/12 text-red-500' };
  if (p === 1) return { label: 'P1', cls: 'border-amber-500/40 bg-amber-500/12 text-amber-500' };
  if (p === 2) return { label: 'P2', cls: 'border-line-strong bg-elevated text-muted' };
  return { label: `P${p}`, cls: 'border-line bg-elevated text-muted' };
}

function fmtDateTime(value?: string): string {
  return (value || '').slice(5, 16);
}

function TrackCard({ job, statusLabel, onOpen }: { job: TrackedJobItem; statusLabel: string; onOpen: (job: TrackedJobItem) => void }) {
  const prio = priorityMeta(job.priority);
  const stats = [
    { label: '邮件', value: Number(job.email_count || 0) },
    { label: '模拟题', value: Number(job.mock_count || 0), extra: Number(job.mock_solid_count || 0) },
    { label: '面经', value: Number(job.research_count || 0) },
    { label: '资料', value: Number(job.study_count || 0) },
  ].filter((item) => item.value > 0);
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
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-semibold text-foreground">{job.title || '未命名岗位'}</div>
          <div className="truncate text-xs text-secondary">{job.company || '未知公司'}{job.location ? ` · ${job.location}` : ''}{job.salary ? ` · ${job.salary}` : ''}</div>
        </div>
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 font-mono text-[10px]', prio.cls)}>{prio.label}</Badge>
        {job.round_label && <Badge variant="secondary" className="flex-none px-1.5 py-0 text-[10px]">{job.round_label}</Badge>}
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 text-[10px]', statusBadgeClass(String(job.status || '')))}>{statusLabel}</Badge>
      </div>
      {(job.next_action || job.next_schedule_at) && (
        <div className="mt-1.5 flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
          {job.next_action && (
            <span className="inline-flex min-w-0 items-center gap-1 text-accent">
              <Target className="h-3 w-3 flex-none" />
              <span className="truncate">{job.next_action}{job.next_action_at ? `（${fmtDateTime(job.next_action_at)}）` : ''}</span>
            </span>
          )}
          {job.next_schedule_at && (
            <span className="inline-flex items-center gap-1 text-amber-500">
              <CalendarClock className="h-3 w-3 flex-none" />{fmtDateTime(job.next_schedule_at)}
            </span>
          )}
        </div>
      )}
      <div className="mt-1.5 flex min-w-0 flex-wrap items-center gap-1.5">
        {stats.map((item) => (
          <span key={item.label} className="chip px-1.5 py-0 text-[10px]">
            {item.label} {item.extra !== undefined ? `${item.extra}/${item.value}` : item.value}
          </span>
        ))}
        {Number(job.upcoming_count || 0) > 0 && <span className="chip warn px-1.5 py-0 text-[10px]">日程 {job.upcoming_count}</span>}
        {job.out_dir && <span className="chip accent px-1.5 py-0 font-mono text-[10px]">out/{job.out_dir}</span>}
        {job.track_slug && <span className="chip px-1.5 py-0 font-mono text-[10px]">11-interview/{job.track_slug}</span>}
      </div>
    </article>
  );
}

interface TrackBoardTabProps {
  active: boolean;
}

export function TrackBoardTab({ active }: TrackBoardTabProps) {
  const navigate = useNavigate();
  const [items, setItems] = useState<TrackedJobItem[]>([]);
  const [statusCounts, setStatusCounts] = useState<Record<string, number>>({});
  const [statuses, setStatuses] = useState<TrackStatusOption[]>([]);
  const [upcoming, setUpcoming] = useState<TrackSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [nonce, setNonce] = useState(0);

  const [statusFilter, setStatusFilter] = useState('');
  const [prioFilter, setPrioFilter] = useState('');
  const [q, setQ] = useState('');
  const [draftQ, setDraftQ] = useState('');
  const [view, setView] = useState<'kanban' | 'list'>('kanban');
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => window.clearInterval(timer);
  }, []);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  useEffect(() => {
    if (!active) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    trackApi.list({ status: statusFilter || undefined, priority: prioFilter || undefined, q: q || undefined })
      .then((payload) => {
        if (cancelled) return;
        setItems(payload.items || []);
        setStatusCounts(payload.status_counts || {});
        setStatuses(payload.statuses || []);
        setUpcoming(payload.upcoming_schedules || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err : new Error(formatError(err)));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [active, statusFilter, prioFilter, q, nonce]);

  const totalTracked = useMemo(() => Object.values(statusCounts).reduce((sum, n) => sum + n, 0), [statusCounts]);
  const statusLabel = useCallback(
    (value: string) => statuses.find((s) => s.value === value)?.label || value || '未处理',
    [statuses],
  );

  const columns = useMemo(() => {
    const groups = new Map<string, TrackedJobItem[]>();
    for (const item of items) {
      const key = String(item.status || '');
      const list = groups.get(key) || [];
      list.push(item);
      groups.set(key, list);
    }
    const order = statuses.map((s) => s.value);
    const extras = [...groups.keys()].filter((key) => !order.includes(key));
    return [...order, ...extras].filter((key) => groups.has(key)).map((key) => ({ key, items: groups.get(key) || [] }));
  }, [items, statuses]);

  const openJob = useCallback((job: TrackedJobItem) => {
    navigate(`/jobs/track?k=${encodeURIComponent(job.k)}`);
  }, [navigate]);

  if (!active && loading) return <LoadingBlock label="正在加载追踪看板…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;

  return (
    <div className="space-y-3">
      {upcoming.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/8 px-3 py-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-500">
              <AlarmClock className="h-4 w-4" />近期日程
            </span>
            <div className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
              {upcoming.slice(0, 8).map((sch) => (
                <Link
                  key={sch.id}
                  to={`/jobs/track?k=${encodeURIComponent(sch.job_k || '')}&section=schedules`}
                  className="inline-flex max-w-72 items-center gap-1.5 rounded-full border border-amber-500/30 bg-surface px-2 py-0.5 text-[11px] text-secondary transition-colors hover:border-amber-500/60 hover:text-foreground hover:no-underline"
                  title={`${sch.company || ''} · ${sch.title}\n${sch.start_at || ''}`}
                >
                  <span className="flex-none font-mono font-semibold text-amber-500">{countdownLabel(sch.start_at, now)}</span>
                  <span className="truncate">{sch.company || ''} · {sch.title}</span>
                </Link>
              ))}
              {upcoming.length > 8 && <span className="text-[11px] text-muted">+{upcoming.length - 8} 更多</span>}
            </div>
            <a href={icsUrl()} className="ml-auto inline-flex items-center gap-1 text-[11px] text-accent hover:underline" title="导出全部即将开始的日程为 .ics">
              <Download className="h-3 w-3" />全部日程 .ics
            </a>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-2.5">
        <div className="flex flex-wrap items-center gap-1">
          <button
            type="button"
            className={cn('chip cursor-pointer px-2 py-0.5 text-[11px] transition-colors', !statusFilter && 'accent')}
            onClick={() => setStatusFilter('')}
          >
            全部 {totalTracked}
          </button>
          {statuses.map((status) => (
            <button
              key={status.value || 'none'}
              type="button"
              className={cn('chip cursor-pointer px-2 py-0.5 text-[11px] transition-colors', statusFilter === status.value && 'accent')}
              onClick={() => setStatusFilter(statusFilter === status.value ? '' : status.value)}
            >
              {status.label} {statusCounts[status.value] || 0}
            </button>
          ))}
        </div>
        <select value={prioFilter} className={selectClass} onChange={(event) => setPrioFilter(event.target.value)} title="优先级筛选">
          <option value="">全部优先级</option>
          <option value="0">P0 冲刺</option>
          <option value="1">P1 高</option>
          <option value="2">P2 常规</option>
          <option value="3">P3 低</option>
        </select>
        <div className="flex items-center gap-1">
          <Input
            value={draftQ}
            onChange={(event) => setDraftQ(event.target.value)}
            onKeyDown={(event) => { if (event.key === 'Enter') setQ(draftQ); }}
            placeholder="搜公司/岗位/轮次/下一步…"
            className="h-8 w-44 3xl:w-64 text-xs"
          />
          <Button size="sm" variant="outline" onClick={() => setQ(draftQ)}><Search />查询</Button>
        </div>
        <div className="ml-auto flex items-center gap-1 rounded-lg bg-elevated p-0.5">
          <button
            type="button"
            className={cn('inline-flex h-7 items-center gap-1 rounded-md px-2 text-[11px] transition-colors', view === 'kanban' ? 'bg-surface text-accent shadow' : 'text-muted hover:text-foreground')}
            onClick={() => setView('kanban')}
          ><Columns3 className="h-3.5 w-3.5" />看板</button>
          <button
            type="button"
            className={cn('inline-flex h-7 items-center gap-1 rounded-md px-2 text-[11px] transition-colors', view === 'list' ? 'bg-surface text-accent shadow' : 'text-muted hover:text-foreground')}
            onClick={() => setView('list')}
          ><LayoutList className="h-3.5 w-3.5" />列表</button>
        </div>
      </div>

      {loading && <LoadingBlock label="正在加载追踪看板…" />}
      {!loading && items.length === 0 && (
        <div className="rounded-xl border border-dashed border-line-strong bg-surface px-4 py-14 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-accent-soft text-accent"><Target className="h-5 w-5" /></div>
          <div className="text-sm font-medium">{totalTracked === 0 ? '还没有追踪中的岗位' : '当前筛选无结果'}</div>
          <div className="mt-1 text-xs text-muted">在岗位详情里点「加入追踪」，或给岗位标一个投递状态自动进追踪</div>
        </div>
      )}

      {!loading && items.length > 0 && view === 'kanban' && (
        <div className="flex gap-3 overflow-x-auto pb-2">
          {columns.map((col) => (
            <div key={col.key || 'none'} className="flex w-72 flex-none flex-col gap-2 rounded-xl border border-line bg-elevated/40 p-2">
              <div className="flex items-center justify-between px-1.5 py-1">
                <span className={cn('inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium', statusBadgeClass(col.key))}>{statusLabel(col.key)}</span>
                <span className="font-mono text-[11px] text-muted">{col.items.length}</span>
              </div>
              {col.items.map((job) => <TrackCard key={job.k} job={job} statusLabel={statusLabel(String(job.status || ''))} onOpen={openJob} />)}
            </div>
          ))}
        </div>
      )}

      {!loading && items.length > 0 && view === 'list' && (
        <div className="grid grid-cols-1 gap-2.5 3xl:grid-cols-2">
          {items.map((job) => <TrackCard key={job.k} job={job} statusLabel={statusLabel(String(job.status || ''))} onOpen={openJob} />)}
        </div>
      )}

      <div className="flex items-center justify-between text-[11px] text-muted">
        <span className="inline-flex items-center gap-1"><Mail className="h-3 w-3" />共 {totalTracked} 个追踪岗位 · 当前显示 {items.length} 个</span>
        <span className="inline-flex items-center gap-1"><Banknote className="h-3 w-3" />数据来自 watch.db · job_tracking</span>
      </div>
    </div>
  );
}
