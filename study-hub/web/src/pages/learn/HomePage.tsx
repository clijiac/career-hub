import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BookOpen, BrainCircuit, Check, ChevronRight, Flame, Sparkles, Target, Zap } from 'lucide-react';
import { learnApi, type AgentHomePayload, type AlgoHomePayload, type LearnHomePayload, type TrackPayload, type TracksHomePayload } from '@/lib/api';
import { useBootstrap } from '@/lib/bootstrap';
import { docPathFromRel } from '@/lib/links';
import { getAlgoDone, useProgress, useQuizRecords } from '@/lib/storage';
import { useAsyncData } from '@/lib/useAsync';
import { cn, percent } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

function StatCard({ label, value, total, hint }: { label: string; value: number; total: number; hint?: string }) {
  const pct = percent(value, total);
  return (
    <div className="stat-card">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}<span>/{total}</span></div>
      <div className="progress-track"><div className="progress-fill" style={{ width: `${pct}%` }} /></div>
      {hint && <div className="mt-1.5 text-[11px] text-muted">{hint}</div>}
    </div>
  );
}

function AgentHome({ data }: { data: AgentHomePayload }) {
  const { progress } = useProgress();
  const quizIds = data.agent_quiz_ids.length ? data.agent_quiz_ids : Array.from({ length: 7 }, (_, i) => String(i + 1).padStart(2, '0'));
  const quizRecords = useQuizRecords([...quizIds]);
  const quizPassed = quizIds.filter((id) => quizRecords[id]?.passed).length;
  const coreDone = progress.mastered.filter((n) => data.core_mods.includes(n)).length;
  const algoDoneMap = getAlgoDone();
  const algoDone = Object.values(algoDoneMap).filter(Boolean).length || progress.algo;
  const firstNote = data.phases.flatMap((phase) => phase.modules).find((mod) => mod.url)?.url || '/route';
  const stats = [
    ['核心掌握', coreDone, data.totals.core, '点亮 Agent 主线模块'],
    ['笔记阅读', progress.read.length, data.totals.notes, '已读模块笔记'],
    ['练习完成', progress.practice.length, data.totals.practice, 'Practice  checklist'],
    ['自测通过', quizPassed, quizIds.length, '80% 记为通过'],
    ['算法题量', algoDone, data.totals.algo_total, 'algo.done 同步'],
  ] as const;
  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div>
          <Badge variant="success" className="mb-3">AGENT LEARNING</Badge>
          <h1 className="hero-title">面向 AI Agent 工程实践的学习中枢</h1>
          <p className="hero-subtitle">路线、讲义、练习、自测与追踪都在同一个清晰工作台里。深色石墨默认，暖纸亮色随时切换。</p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link to={firstNote} className={buttonVariants()}>继续学习<ArrowRight /></Link>
            <Link to="/route" className={buttonVariants({ variant: 'outline' })}>查看完整路线</Link>
          </div>
        </div>
      </section>
      <section className="stats-grid">
        {stats.map(([label, value, total, hint]) => <StatCard key={label} label={label} value={value} total={total} hint={hint} />)}
      </section>
      <section>
        <div className="section-heading"><div><h2>8 步工作流</h2><p>从原始材料到可面试表达，每一步都有明确产出。</p></div></div>
        <div className="flow-grid">
          {data.flow_steps.map((step) => (
            <article key={String(step.n)} className="flow-card">
              <div className="flow-step mono">{String(step.n).padStart(2, '0')}</div>
              <h3>{step.step}</h3>
              <p>{step.what}</p>
              <div className="flow-out">{step.out}</div>
              <div className="mt-3 flex flex-wrap gap-2">
                {step.files.filter((file) => file.url).map((file) => <Link key={file.label} to={file.url!} className="table-link text-xs">{file.label}</Link>)}
              </div>
            </article>
          ))}
        </div>
      </section>
      <section>
        <div className="section-heading"><div><h2>阶段总览</h2><p>模块颜色、核心标记与掌握状态一览。</p></div></div>
        <div className="phase-overview-grid">
          {data.phases.filter((phase) => phase.id !== 'S').map((phase) => (
            <Card key={phase.id} className="overflow-hidden">
              <CardContent className="p-4">
                <div className="mb-3 flex items-center gap-2">
                  <span className="phase-color-dot" style={{ background: phase.color }} />
                  <span className="mono text-xs text-muted">{phase.id}</span>
                  <h3 className="text-sm font-semibold">{phase.name}</h3>
                </div>
                <div className="space-y-1.5">
                  {phase.modules.slice(0, 6).map((mod) => (
                    <div key={mod.n} className="flex items-center gap-2 text-xs">
                      <span className={cn('flex h-4 w-4 items-center justify-center rounded-full border', progress.mastered.includes(mod.n) ? 'border-accent bg-accent text-accent-fg' : 'border-line-strong text-transparent')}><Check className="h-3 w-3" /></span>
                      {mod.url ? <Link className="table-link min-w-0 flex-1 truncate" to={mod.url}>M{mod.n} {mod.title}</Link> : <span className="min-w-0 flex-1 truncate text-muted">M{mod.n} {mod.title}</span>}
                      {mod.core && <Badge variant="success" className="px-1.5 py-0 text-[10px]">核心</Badge>}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>
      {data.freq_modules.length > 0 && (
        <section>
          <div className="section-heading"><div><h2>高频面试线索</h2><p>从问题反推模块复习路径。</p></div></div>
          <div className="grid gap-3 lg:grid-cols-2 3xl:grid-cols-3">
            {data.freq_modules.map((freq) => (
              <div key={freq.question} className="rounded-xl border border-line bg-surface p-4">
                <div className="mb-2 flex items-center gap-2"><Flame className="h-4 w-4 text-accent" /><Badge variant="outline">{freq.freq}</Badge></div>
                <div className="text-sm font-medium">{freq.question}</div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {freq.links.filter((link) => link.url).map((link) => <Link key={link.label} to={link.url!} className="table-link text-xs">{link.label}</Link>)}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function AlgoHome({ data }: { data: AlgoHomePayload }) {
  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div>
          <Badge variant="success" className="mb-3">ALGO TRACK</Badge>
          <h1 className="hero-title">算法专项训练</h1>
          <p className="hero-subtitle">{data.problem_count} 道题按章节组织。讲义负责建立模型，Algo IDE 负责写代码与即时验证。</p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link to="/algo/" className={buttonVariants()}><Zap />进入 Algo IDE</Link>
            <Link to={data.readme_url} className={buttonVariants({ variant: 'outline' })}>阅读总纲</Link>
          </div>
        </div>
      </section>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 3xl:grid-cols-4">
        {data.chapters.map((chapter, index) => (
          <Link key={chapter.rel} to={chapter.url} className="dir-item">
            <span className="mono flex h-8 w-8 items-center justify-center rounded-lg bg-accent-soft text-accent">{String(index + 1).padStart(2, '0')}</span>
            <span className="min-w-0 flex-1"><span className="block truncate font-medium">{chapter.title}</span><span className="block truncate text-xs text-muted">{chapter.rel}</span></span>
            <ChevronRight className="h-4 w-4 text-muted" />
          </Link>
        ))}
      </div>
    </div>
  );
}

function TrackCard({ track }: { track: TrackPayload }) {
  const records = useQuizRecords(track.quizzes.map((quiz) => quiz.id));
  const passed = track.quizzes.filter((quiz) => records[quiz.id]?.passed).length;
  const pct = percent(passed, track.quizzes.length);
  return (
    <Card className="track-card">
      <CardContent className="p-5">
        <div className="mb-2 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0"><h3 className="text-lg font-semibold">{track.title}</h3><p className="mt-1 text-sm text-muted">{track.summary}</p></div>
          <Badge variant={track.status === 'active' ? 'success' : 'secondary'}>{track.status === 'active' ? '进行中' : track.status}</Badge>
        </div>
        <div className="mb-4 flex flex-wrap gap-2">
          <span className="outdir-chip mono">{track.outDir}</span>
          {track.rhythm && <Badge variant="outline">{track.rhythm}</Badge>}
        </div>
        <div className="mb-4">
          <div className="progress-line"><span>自测通过</span><span className="mono">{passed}/{track.quizzes.length}</span></div>
          <div className="progress-track"><div className="progress-fill" style={{ width: `${pct}%` }} /></div>
        </div>
        <div className="mb-4 flex flex-wrap gap-2">
          {track.docs.map((doc) => doc.url && <Link key={doc.rel} to={doc.url} className="table-link text-xs"><Badge variant="secondary" className="mr-1">{doc.badge}</Badge>{doc.title}</Link>)}
        </div>
        <div className="space-y-2">
          {track.quizzes.slice(0, 4).map((quiz) => {
            const score = records[quiz.id] || { best: 0, passed: false, at: 0 };
            return (
              <div key={quiz.id} className="quiz-list-item">
                <div className="min-w-0 flex-1"><div className="truncate text-sm font-medium">{quiz.module} · {quiz.note}</div><div className="text-xs text-muted">{quiz.count} 题 · {quiz.id}</div></div>
                {score.at > 0 && <Badge variant={score.passed ? 'success' : 'warning'}>{Math.round(score.best)}%</Badge>}
                <Link to={`/quiz/${quiz.id}.html`} className={buttonVariants({ variant: 'outline', size: 'sm' })}>开始</Link>
              </div>
            );
          })}
        </div>
        <div className="mt-4 flex justify-end">
          <Link to={`/studio?prompt=quiz_only&doc=${encodeURIComponent(track.docs[0]?.rel || '')}`} className={buttonVariants({ variant: 'secondary', size: 'sm' })}><Sparkles />让 AI 扩题</Link>
        </div>
      </CardContent>
    </Card>
  );
}

function TracksBoard({ data }: { data: TracksHomePayload }) {
  const [filter, setFilter] = useState<'all' | 'active' | 'archived'>('all');
  const tracks = useMemo(() => data.tracks.filter((track) => filter === 'all' || (filter === 'active' ? track.status === 'active' : track.status !== 'active')), [data.tracks, filter]);
  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div>
          <Badge variant="success" className="mb-3">{data.theme === 'rn' ? 'RN TRACKS' : 'INTERVIEW TRACKS'}</Badge>
          <h1 className="hero-title">{data.theme === 'rn' ? 'RN 项目库' : '面试专题材料库'}</h1>
          <p className="hero-subtitle">每条 Track 都是一套文档 + 自测闭环。进入 AI Studio 可继续扩题、提炼或沉淀材料。</p>
        </div>
      </section>
      <div className="filter-tabs">
        {([['all', '全部'], ['active', '进行中'], ['archived', '已归档']] as const).map(([key, label]) => (
          <button key={key} type="button" className={cn('filter-tab', filter === key && 'active')} onClick={() => setFilter(key)}>{label}</button>
        ))}
      </div>
      <div className={cn('grid gap-4 xl:grid-cols-2', tracks.length >= 3 && '3xl:grid-cols-3')}>
        {tracks.map((track) => <TrackCard key={track.slug} track={track} />)}
      </div>
    </div>
  );
}

export default function HomePage() {
  const { bootstrap, theme, loading: bootLoading, error: bootError } = useBootstrap();
  const { data, loading, error, reload } = useAsyncData<LearnHomePayload>(() => learnApi.home(theme), [theme]);
  if (bootLoading || loading) return <LoadingBlock label="正在加载学习首页…" />;
  if (bootError) return <ErrorBlock error={bootError} />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data || !bootstrap) return null;
  if (data.theme === 'agent') return <AgentHome data={data} />;
  if (data.theme === 'algo') return <AlgoHome data={data} />;
  return <TracksBoard data={data} />;
}

export function ThemeRedirectPage() {
  return (
    <div className="flex min-h-[45vh] flex-col items-center justify-center gap-3 text-center">
      <BrainCircuit className="h-8 w-8 text-accent" />
      <div className="text-sm text-muted">请使用左侧主题胶囊切换学习主题。</div>
      <Link to="/" className={buttonVariants({ variant: 'outline', size: 'sm' })}><Target />回到首页</Link>
    </div>
  );
}
