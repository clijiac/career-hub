import { useCallback, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Building2, ExternalLink, Globe2, Loader2, MapPin } from 'lucide-react';
import { toast } from 'sonner';
import { trackApi } from '@/lib/api';
import { useAsyncData } from '@/lib/useAsync';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';
import { Badge } from '@/components/ui/badge';
import { buttonVariants } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { cn } from '@/lib/utils';
import { formatError } from '../utils';
import { priorityMeta, selectClass, statusBadgeClass } from './common';
import TrackOverviewTab from './TrackOverviewTab';
import TrackEmailsTab from './TrackEmailsTab';
import TrackSchedulesTab from './TrackSchedulesTab';
import TrackStudyTab from './TrackStudyTab';
import TrackMockTab from './TrackMockTab';
import TrackResearchTab from './TrackResearchTab';

const SECTIONS = ['overview', 'emails', 'schedules', 'study', 'mock', 'research'] as const;
type Section = (typeof SECTIONS)[number];

function isSection(value: string): value is Section {
  return (SECTIONS as readonly string[]).includes(value);
}

export default function JobTrackPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const k = searchParams.get('k') || '';
  const rawSection = searchParams.get('section') || 'overview';
  const section: Section = isSection(rawSection) ? rawSection : 'overview';
  const [busy, setBusy] = useState('');

  const { data: detail, loading, error, reload } = useAsyncData(
    () => (k ? trackApi.detail(k) : Promise.resolve(null)),
    [k],
  );
  const { data: enginesPayload } = useAsyncData(() => trackApi.aiEngines(), []);
  const engines = enginesPayload?.engines || [];
  const devin = engines.find((engine) => engine.id === 'devin');

  const setSection = useCallback(
    (next: string) => {
      const params = new URLSearchParams(searchParams);
      params.set('k', k);
      if (next === 'overview') params.delete('section');
      else params.set('section', next);
      setSearchParams(params, { replace: true });
    },
    [k, searchParams, setSearchParams],
  );

  const updateStatus = useCallback(
    async (status: string) => {
      setBusy('status');
      try {
        await trackApi.upsert({ k, status });
        toast.success('投递状态已更新');
        reload();
      } catch (err) {
        toast.error(`状态更新失败: ${formatError(err)}`);
      } finally {
        setBusy('');
      }
    },
    [k, reload],
  );

  const updatePriority = useCallback(
    async (priority: number) => {
      setBusy('priority');
      try {
        await trackApi.upsert({ k, priority });
        toast.success('优先级已更新');
        reload();
      } catch (err) {
        toast.error(`优先级更新失败: ${formatError(err)}`);
      } finally {
        setBusy('');
      }
    },
    [k, reload],
  );

  if (!k) {
    return (
      <div className="page-wrap">
        <div className="rounded-xl border border-dashed border-line-strong bg-surface px-4 py-14 text-center">
          <div className="text-sm font-medium">缺少岗位参数</div>
          <div className="mt-1 text-xs text-muted">从岗位工作台或追踪看板点进具体岗位。</div>
          <Link to="/jobs/?tab=track" className={cn(buttonVariants({ variant: 'outline', size: 'sm' }), 'mt-4')}>返回追踪看板</Link>
        </div>
      </div>
    );
  }

  if (loading && !detail) return <LoadingBlock label="正在加载追踪详情…" className="min-h-[60vh]" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!detail) return null;

  const job = detail.job;
  const tracking = detail.tracking;
  const prio = priorityMeta(tracking.priority);
  const statusValue = String(job.status || '');
  const statusLabel = detail.statuses.find((s) => s.value === statusValue)?.label || statusValue || '未处理';

  return (
    <div className="page-wrap">
      <div className="mb-4">
        <Link to="/jobs/?tab=track" className="inline-flex items-center gap-1 text-xs text-muted transition-colors hover:text-accent">
          <ArrowLeft className="h-3.5 w-3.5" />返回追踪看板
        </Link>
      </div>

      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="mb-2 flex flex-wrap items-center gap-1.5">
            <Badge variant="success" className="font-mono">JD TRACK</Badge>
            <Badge variant="outline" className={cn('px-1.5 py-0 text-[10px]', statusBadgeClass(statusValue))}>{statusLabel}</Badge>
            <Badge variant="outline" className={cn('px-1.5 py-0 font-mono text-[10px]', prio.cls)}>{prio.label}</Badge>
            {tracking.round_label && <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">{tracking.round_label}</Badge>}
            <span
              className={cn('inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px]', devin?.online ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-500' : 'border-line-strong bg-elevated text-muted')}
              title={devin?.online ? `Devin localagent 在线 · 默认模型 ${devin.default_model || '—'}` : devin?.error || 'Devin localagent 不在线'}
            >
              <span className={cn('h-1.5 w-1.5 rounded-full', devin?.online ? 'bg-emerald-500' : 'bg-muted')} />
              Devin {devin?.online ? '在线' : '离线'}
            </span>
          </div>
          <h1 className="m-0 truncate font-mono text-2xl font-bold tracking-tight">{job.title || '未命名岗位'}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            <span className="inline-flex items-center gap-1"><Building2 className="h-3.5 w-3.5" />{job.company || '未知公司'}</span>
            {job.location && <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{job.location}</span>}
            {job.salary && <span>{job.salary}</span>}
            {job.source && <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">{job.source}</Badge>}
            {job.url && (
              <a href={String(job.url)} target="_blank" rel="noopener" className="inline-flex items-center gap-1 text-accent hover:underline">
                <ExternalLink className="h-3 w-3" />原始链接
              </a>
            )}
            <span className="inline-flex items-center gap-1 font-mono text-[10px]"><Globe2 className="h-3 w-3" />{job.k}</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs text-muted">
            状态
            <select value={statusValue} className={selectClass} disabled={busy === 'status'} onChange={(event) => void updateStatus(event.target.value)}>
              {detail.statuses.map((s) => <option key={s.value || 'none'} value={s.value}>{s.label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-1.5 text-xs text-muted">
            优先级
            <select
              value={String(tracking.priority ?? 2)}
              className={selectClass}
              disabled={busy === 'priority'}
              onChange={(event) => void updatePriority(Number(event.target.value))}
            >
              <option value="0">P0 冲刺</option>
              <option value="1">P1 高</option>
              <option value="2">P2 常规</option>
              <option value="3">P3 低</option>
            </select>
          </label>
          {busy && <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />}
        </div>
      </div>

      <Tabs value={section} onValueChange={setSection}>
        <TabsList className="mb-4">
          <TabsTrigger value="overview">概览</TabsTrigger>
          <TabsTrigger value="emails">邮件{detail.emails.length ? ` ${detail.emails.length}` : ''}</TabsTrigger>
          <TabsTrigger value="schedules">日程{detail.schedules.length ? ` ${detail.schedules.length}` : ''}</TabsTrigger>
          <TabsTrigger value="study">学习包</TabsTrigger>
          <TabsTrigger value="mock">模拟题{detail.mock_questions.length ? ` ${detail.mock_questions.length}` : ''}</TabsTrigger>
          <TabsTrigger value="research">面经调研{detail.artifacts.filter((a) => a.kind === 'research').length ? ` ${detail.artifacts.filter((a) => a.kind === 'research').length}` : ''}</TabsTrigger>
        </TabsList>

        <TabsContent value="overview"><TrackOverviewTab detail={detail} engines={engines} reload={reload} /></TabsContent>
        <TabsContent value="emails"><TrackEmailsTab detail={detail} engines={engines} reload={reload} /></TabsContent>
        <TabsContent value="schedules"><TrackSchedulesTab detail={detail} engines={engines} reload={reload} /></TabsContent>
        <TabsContent value="study"><TrackStudyTab detail={detail} engines={engines} reload={reload} /></TabsContent>
        <TabsContent value="mock"><TrackMockTab detail={detail} engines={engines} reload={reload} /></TabsContent>
        <TabsContent value="research"><TrackResearchTab detail={detail} engines={engines} reload={reload} /></TabsContent>
      </Tabs>
    </div>
  );
}
