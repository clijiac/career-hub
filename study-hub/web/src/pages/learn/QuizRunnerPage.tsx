import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, RotateCcw, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { learnApi } from '@/lib/api';
import { stripQuizHtml } from '@/lib/links';
import { saveQuizResult, useQuizRecord } from '@/lib/storage';
import { useAsyncData } from '@/lib/useAsync';
import { cn, percent } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

export default function QuizRunnerPage() {
  const params = useParams();
  const qid = stripQuizHtml(params.qid);
  const { data, loading, error, reload } = useAsyncData(() => learnApi.quiz(qid), [qid]);
  const record = useQuizRecord(qid);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [finished, setFinished] = useState(false);
  const savedRef = useRef(false);

  useEffect(() => {
    setAnswers({});
    setFinished(false);
    savedRef.current = false;
  }, [qid]);

  const total = data?.questions.length || 0;
  const answered = Object.keys(answers).length;
  const correct = useMemo(() => data ? data.questions.reduce((sum, _q, index) => sum + (answers[index] === data.questions[index].answer ? 1 : 0), 0) : 0, [data, answers]);
  const score = total ? (correct / total) * 100 : 0;
  const complete = total > 0 && answered === total;

  useEffect(() => {
    if (complete && !savedRef.current) {
      savedRef.current = true;
      setFinished(true);
      const next = saveQuizResult(qid, score);
      if (next.passed) toast.success(`通过！本次 ${Math.round(score)}%，最佳 ${Math.round(next.best)}%`);
      else toast(`本次 ${Math.round(score)}%，达到 80% 记为通过`);
    }
  }, [complete, qid, score]);

  if (loading) return <LoadingBlock label="正在加载题目…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data) return null;

  return (
    <div className="mx-auto max-w-4xl 3xl:max-w-5xl page-stack">
      <div className="quiz-topline">
        <Link to="/quiz" className={buttonVariants({ variant: 'ghost', size: 'sm' })}><ArrowLeft />返回自测索引</Link>
        {record?.at && <Badge variant={record.passed ? 'success' : 'warning'}>历史最佳 {Math.round(record.best)}%</Badge>}
      </div>
      <section className="quiz-hero">
        <Badge variant="success" className="mb-3">{data.module || 'QUIZ'}</Badge>
        <h1 className="hero-title">{data.note || data.id}</h1>
        <p className="hero-subtitle">选择后立即显示正误与解析。全部作答完成时自动保存最佳成绩。</p>
        <div className="mt-5">
          <div className="progress-line"><span>作答进度</span><span className="mono">{answered}/{total} · 当前 {Math.round(score)}%</span></div>
          <div className="progress-track"><div className="progress-fill" style={{ width: `${percent(answered, total)}%` }} /></div>
        </div>
      </section>
      {finished && (
        <section className={cn('quiz-result', score >= 80 ? 'passed' : 'failed')}>
          <div className="flex items-center gap-3">{score >= 80 ? <CheckCircle2 className="h-6 w-6" /> : <XCircle className="h-6 w-6" />}<div><div className="text-lg font-semibold">{score >= 80 ? '恭喜通过' : '还差一点'}</div><div className="text-sm opacity-80">本次 {Math.round(score)}% · 正确 {correct}/{total}</div></div></div>
          <Button variant="secondary" size="sm" onClick={() => { setAnswers({}); setFinished(false); savedRef.current = false; }}><RotateCcw />重新作答</Button>
        </section>
      )}
      <div className="space-y-5">
        {data.questions.map((question, index) => {
          const selected = answers[index];
          const answeredQuestion = selected !== undefined;
          const right = selected === question.answer;
          return (
            <section key={index} className="quiz-question">
              <div className="mb-3 flex items-start gap-3"><span className="mono flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs text-accent">{index + 1}</span><h2 className="text-base font-semibold leading-7">{question.q}</h2></div>
              <div className="grid gap-2">
                {question.options.map((option, optionIndex) => {
                  const isSelected = selected === optionIndex;
                  const isAnswer = question.answer === optionIndex;
                  return (
                    <button
                      key={optionIndex}
                      type="button"
                      disabled={answeredQuestion}
                      className={cn('quiz-option', answeredQuestion && isAnswer && 'correct', answeredQuestion && isSelected && !isAnswer && 'wrong', !answeredQuestion && 'hover:border-accent/50')}
                      onClick={() => setAnswers((prev) => ({ ...prev, [index]: optionIndex }))}
                    >
                      <span className="mono quiz-option-letter">{String.fromCharCode(65 + optionIndex)}</span>
                      <span className="flex-1 text-left">{option}</span>
                      {answeredQuestion && isAnswer && <CheckCircle2 className="h-4 w-4" />}
                      {answeredQuestion && isSelected && !isAnswer && <XCircle className="h-4 w-4" />}
                    </button>
                  );
                })}
              </div>
              {answeredQuestion && (
                <div className={cn('quiz-explain', right ? 'correct' : 'wrong')}>
                  <div className="mb-1 font-semibold">{right ? '回答正确' : '回答错误'}</div>
                  <p>{question.explain}</p>
                  {question.ref && <div className="mt-2 text-xs opacity-80">参考：{question.ref}</div>}
                </div>
              )}
            </section>
          );
        })}
      </div>
      {data.note_rel && (
        <div className="rounded-xl border border-line bg-surface p-4 text-sm text-secondary">题目来源：<Link className="table-link" to={`/docs/${data.note_rel.replace(/\.md$/, '.html')}`}>{data.note_title || data.note_rel}</Link></div>
      )}
    </div>
  );
}
