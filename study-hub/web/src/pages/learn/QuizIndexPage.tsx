import { Link } from 'react-router-dom';
import { ArrowRight, ListChecks } from 'lucide-react';
import { learnApi, type QuizSummary } from '@/lib/api';
import { useBootstrap } from '@/lib/bootstrap';
import { useQuizRecords } from '@/lib/storage';
import { useAsyncData } from '@/lib/useAsync';
import { Badge } from '@/components/ui/badge';
import { buttonVariants } from '@/components/ui/button';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

function QuizRow({ quiz, record }: { quiz: QuizSummary; record: ReturnType<typeof useQuizRecords>[string] }) {
  return (
    <div className="quiz-list-item 3xl:rounded-lg 3xl:border 3xl:border-line 3xl:bg-elevated/35">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-soft text-accent"><ListChecks className="h-4 w-4" /></div>
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-medium">{quiz.module ? `${quiz.module} · ` : ''}{quiz.note || quiz.id}</div>
        <div className="mt-0.5 text-xs text-muted">{quiz.count} 题 · {quiz.id}</div>
      </div>
      {record?.at ? <Badge variant={record.passed ? 'success' : 'warning'}>最佳 {Math.round(record.best)}%</Badge> : <Badge variant="secondary">未开始</Badge>}
      <Link to={`/quiz/${quiz.id}.html`} className={buttonVariants({ variant: 'outline', size: 'sm' })}>开始<ArrowRight /></Link>
    </div>
  );
}

function QuizRows({ quizzes }: { quizzes: QuizSummary[] }) {
  const records = useQuizRecords(quizzes.map((quiz) => quiz.id));
  return <div className="grid grid-cols-1 divide-y divide-line 3xl:grid-cols-2 3xl:gap-2.5 3xl:divide-y-0 3xl:p-3">{quizzes.map((quiz) => <QuizRow key={quiz.id} quiz={quiz} record={records[quiz.id]} />)}</div>;
}

export default function QuizIndexPage() {
  const { theme } = useBootstrap();
  const { data, loading, error, reload } = useAsyncData(() => learnApi.quizzes(theme), [theme]);
  if (loading) return <LoadingBlock label="正在加载自测索引…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data) return null;
  const total = data.quizzes.length;
  const groups = data.groups?.length ? data.groups : [{ id: 'all', title: '全部自测', desc: '', quizzes: data.quizzes }];
  return (
    <div className="page-stack">
      <section className="route-hero">
        <div>
          <Badge variant="success" className="mb-3">QUIZZES</Badge>
          <h1 className="hero-title">自测题库</h1>
          <p className="hero-subtitle">按小主题分组 · 80% 记为通过；最佳成绩保存在本地，可随进度 JSON 导出。</p>
        </div>
        <div className="rounded-xl border border-line bg-canvas p-4 text-center"><div className="stat-value">{total}</div><div className="text-xs text-muted">可用自测</div></div>
      </section>
      {groups.map((group) => (
        <section key={group.id} className="overflow-hidden rounded-xl border border-line bg-surface">
          <div className="border-b border-line bg-elevated px-4 py-3">
            <div className="flex flex-wrap items-center gap-2"><h2 className="text-sm font-semibold">{group.title}</h2><Badge variant="secondary">{group.quizzes.length} 套</Badge></div>
            {group.desc && <p className="mt-1 text-xs text-muted">{group.desc}</p>}
          </div>
          <QuizRows quizzes={group.quizzes} />
        </section>
      ))}
    </div>
  );
}
