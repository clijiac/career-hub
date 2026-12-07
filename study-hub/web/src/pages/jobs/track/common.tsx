import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';
import type { TrackAiEngine, TrackDetailPayload } from '@/lib/api';

export const selectClass =
  'h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35';

export interface TrackTabProps {
  detail: TrackDetailPayload;
  engines: TrackAiEngine[];
  reload: () => void;
}

export function parseTime(value?: string): number {
  if (!value) return 0;
  const ts = Date.parse(value.replace(' ', 'T'));
  return Number.isFinite(ts) ? ts : 0;
}

export function fmtDateTime(value?: string): string {
  return (value || '').slice(0, 16);
}

export function fmtShort(value?: string): string {
  return (value || '').slice(5, 16);
}

export function countdownLabel(startAt: string | undefined, now: number): string {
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

export function statusBadgeClass(status: string): string {
  if (status === 'offer') return 'border-emerald-500/40 bg-emerald-500/12 text-emerald-500';
  if (status === 'interview') return 'border-sky-500/35 bg-sky-500/10 text-sky-500';
  if (status === 'applied' || status === 'screening') return 'border-violet-500/35 bg-violet-500/10 text-violet-500';
  if (status === 'assessment') return 'border-amber-500/35 bg-amber-500/10 text-amber-500';
  if (status === 'rejected' || status === 'withdrawn') return 'border-red-500/30 bg-red-500/10 text-red-500';
  if (status === 'preparing') return 'border-lime-500/30 bg-lime-500/10 text-lime-500';
  return 'border-line-strong bg-elevated text-muted';
}

export function priorityMeta(priority: unknown): { label: string; cls: string } {
  const p = Number(priority ?? 2);
  if (p <= 0) return { label: 'P0', cls: 'border-red-500/40 bg-red-500/12 text-red-500' };
  if (p === 1) return { label: 'P1', cls: 'border-amber-500/40 bg-amber-500/12 text-amber-500' };
  if (p === 2) return { label: 'P2', cls: 'border-line-strong bg-elevated text-muted' };
  return { label: `P${p}`, cls: 'border-line bg-elevated text-muted' };
}

export function runStatusMeta(status: string): { label: string; cls: string } {
  if (status === 'running') return { label: '运行中', cls: 'border-amber-500/40 bg-amber-500/12 text-amber-500' };
  if (status === 'finished') return { label: '已取回', cls: 'border-sky-500/40 bg-sky-500/12 text-sky-500' };
  if (status === 'importing') return { label: '回写中', cls: 'border-sky-500/40 bg-sky-500/12 text-sky-500' };
  if (status === 'imported') return { label: '已导入', cls: 'border-emerald-500/40 bg-emerald-500/12 text-emerald-500' };
  if (status === 'stopped') return { label: '已停止', cls: 'border-line-strong bg-elevated text-muted' };
  if (status === 'error') return { label: '出错', cls: 'border-red-500/40 bg-red-500/12 text-red-500' };
  return { label: status || '未知', cls: 'border-line-strong bg-elevated text-muted' };
}

export function masteryMeta(mastery: string | undefined): { label: string; cls: string } {
  if (mastery === 'solid') return { label: '已掌握', cls: 'border-emerald-500/40 bg-emerald-500/12 text-emerald-500' };
  if (mastery === 'shaky') return { label: '不扎实', cls: 'border-amber-500/40 bg-amber-500/12 text-amber-500' };
  return { label: '未练', cls: 'border-line-strong bg-elevated text-muted' };
}

export function eventTypeLabel(eventType: string): string {
  const map: Record<string, string> = {
    note: '笔记',
    status_change: '状态变更',
    interview: '面试',
    email: '邮件',
    ai_gen: 'AI 产物',
    schedule: '日程',
    other: '其他',
  };
  return map[eventType] || eventType || '笔记';
}

export function SectionCard({
  title,
  description,
  actions,
  children,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn('rounded-xl border border-line bg-surface', className)}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
        <div className="min-w-0">
          <div className="text-xs font-semibold text-foreground">{title}</div>
          {description ? <div className="mt-0.5 text-[11px] text-muted">{description}</div> : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      <div className="px-4 py-3">{children}</div>
    </section>
  );
}
