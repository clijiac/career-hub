import { Link } from 'react-router-dom';
import { Check, CircleDot, ExternalLink, ListChecks, Lock, Play } from 'lucide-react';
import { learnApi, type LearnRoutePayload, type RouteModule } from '@/lib/api';
import { useProgress, useQuizRecords } from '@/lib/storage';
import { useAsyncData } from '@/lib/useAsync';
import { cn, percent } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

function ModuleCard({ mod }: { mod: RouteModule }) {
  const { progress, toggleMastered, togglePractice } = useProgress();
  const records = useQuizRecords(mod.quiz ? [mod.quiz.id] : []);
  const mastered = progress.mastered.includes(mod.n);
  const read = progress.read.includes(mod.n);
  const quizRecord = mod.quiz ? records[mod.quiz.id] : null;
  const donePractices = mod.practices.filter((slug) => progress.practice.includes(slug)).length;
  return (
    <Card className={cn('route-module-card', mastered && 'mastered', !mod.core && 'optional')}>
      <CardContent className="p-4">
        <div className="mb-2 flex items-start gap-3">
          <button type="button" onClick={() => toggleMastered(mod.n)} className={cn('mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border transition-colors', mastered ? 'border-accent bg-accent text-accent-fg' : 'border-line-strong text-transparent hover:border-accent/60')} aria-label="切换掌握状态"><Check className="h-3.5 w-3.5" /></button>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="mono text-xs text-muted">M{String(mod.n).padStart(2, '0')}</span>
              {mod.core ? <Badge variant="success">核心</Badge> : <Badge variant="secondary">扩展</Badge>}
              {mod.freq && <Badge variant="warning">{mod.freq}</Badge>}
              {mod.optional && <Badge variant="outline">可选</Badge>}
            </div>
            {mod.url ? <Link to={mod.url} className="mt-1 block truncate text-base font-semibold hover:text-accent">{mod.title}</Link> : <div className="mt-1 truncate text-base font-semibold">{mod.title}</div>}
          </div>
        </div>
        <div className="space-y-2 text-sm text-secondary">
          <p><span className="module-label">重点</span>{mod.focus}</p>
          <p><span className="module-label">标准</span>{mod.standard}</p>
        </div>
        <div className="mt-4 grid gap-2 text-xs sm:grid-cols-3">
          <div className="rounded-lg bg-elevated px-3 py-2"><span className="text-muted">阅读</span><div className="mt-0.5 font-medium">{read ? '已读' : '未读'}</div></div>
          <div className="rounded-lg bg-elevated px-3 py-2"><span className="text-muted">练习</span><div className="mt-0.5 font-medium">{donePractices}/{mod.practices.length}</div></div>
          <div className="rounded-lg bg-elevated px-3 py-2"><span className="text-muted">自测</span><div className="mt-0.5 font-medium">{quizRecord?.at ? `${Math.round(quizRecord.best)}%` : '未开始'}</div></div>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          {mod.url && <Link to={mod.url} className={buttonVariants({ variant: 'outline', size: 'sm' })}><Play />讲义</Link>}
          {mod.quiz && <Link to={`/quiz/${mod.quiz.id}.html`} className={buttonVariants({ variant: 'secondary', size: 'sm' })}><ListChecks />自测</Link>}
          {mod.practices.map((slug) => (
            <button key={slug} type="button" className={cn('practice-chip', progress.practice.includes(slug) && 'done')} onClick={() => togglePractice(slug)}>{slug}</button>
          ))}
          {mod.materials.filter((m) => m.url).slice(0, 2).map((m) => <a key={m.label} href={m.url!} target="_blank" rel="noreferrer" className="table-link text-xs"><ExternalLink className="inline h-3 w-3" />{m.label}</a>)}
        </div>
      </CardContent>
    </Card>
  );
}

function RouteBoard({ data }: { data: LearnRoutePayload }) {
  const { progress } = useProgress();
  const modules = Object.values(data.modules).sort((a, b) => a.n - b.n);
  const coreMods = modules.filter((m) => m.core);
  const coreDone = coreMods.filter((m) => progress.mastered.includes(m.n)).length;
  return (
    <div className="page-stack">
      <section className="route-hero">
        <div>
          <Badge variant="success" className="mb-3">ROADMAP</Badge>
          <h1 className="hero-title">Agent 学习路线</h1>
          <p className="hero-subtitle">按阶段推进核心模块，讲义、练习和自测同屏闭环。</p>
        </div>
        <div className="min-w-52 rounded-xl border border-line bg-canvas p-4">
          <div className="progress-line"><span>核心进度</span><span className="mono text-accent">{coreDone}/{coreMods.length}</span></div>
          <div className="progress-track"><div className="progress-fill" style={{ width: `${percent(coreDone, coreMods.length)}%` }} /></div>
        </div>
      </section>
      {data.phases.filter((phase) => phase.id !== 'S').map((phase) => {
        const phaseModules = phase.modules.map((n) => data.modules[String(n)]).filter(Boolean);
        const done = phaseModules.filter((mod) => progress.mastered.includes(mod.n)).length;
        return (
          <section key={phase.id} className="route-phase" style={{ ['--phase-color' as string]: phase.color }}>
            <div className="route-phase-head">
              <div className="flex min-w-0 items-center gap-3"><span className="route-phase-id mono">{phase.id}</span><div><h2>{phase.name}</h2><p>{phase.tag}</p></div></div>
              <Badge variant="outline"><CircleDot />{done}/{phaseModules.length}</Badge>
            </div>
            <div className="grid gap-4 xl:grid-cols-2 3xl:grid-cols-3">
              {phaseModules.map((mod) => <ModuleCard key={mod.n} mod={mod} />)}
            </div>
          </section>
        );
      })}
      <section className="rounded-xl border border-line bg-surface p-5">
        <h2 className="mb-3 text-base font-semibold flex items-center gap-2"><Lock className="h-4 w-4 text-accent" />补充 / 专题模块</h2>
        <div className="grid gap-3 md:grid-cols-2 3xl:grid-cols-4">
          {modules.filter((mod) => mod.phase === 'S').map((mod) => (
            <div key={mod.n} className="flex items-center gap-3 rounded-lg border border-line bg-elevated px-3 py-2">
              <span className="mono text-xs text-muted">M{mod.n}</span>
              {mod.url ? <Link to={mod.url} className="table-link flex-1 truncate">{mod.title}</Link> : <span className="flex-1 truncate">{mod.title}</span>}
              {progress.mastered.includes(mod.n) && <Check className="h-4 w-4 text-accent" />}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

export default function RoutePage() {
  const { data, loading, error, reload } = useAsyncData(() => learnApi.route(), []);
  if (loading) return <LoadingBlock label="正在加载学习路线…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data) return null;
  return <RouteBoard data={data} />;
}
