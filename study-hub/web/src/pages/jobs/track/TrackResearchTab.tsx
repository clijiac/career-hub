import { useCallback, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookMarked, ChevronDown, ChevronRight, ExternalLink, ListPlus, Loader2, Save } from 'lucide-react';
import { toast } from 'sonner';
import { trackApi, type TrackArtifact } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { MarkdownPreview } from '@/pages/studio/MarkdownPreview';
import { cn } from '@/lib/utils';
import { asNumber, asString, asStringArray, formatError } from '../utils';
import { fmtDateTime, SectionCard, type TrackTabProps } from './common';
import { TrackAiPanel } from './TrackAiPanel';

interface ResearchRound {
  round?: string;
  duration?: string;
  format?: string;
  focus?: string;
}

interface ResearchExperience {
  source_name?: string;
  url?: string;
  date?: string;
  role?: string;
  summary?: string;
  questions?: string[];
}

interface ResearchMeta {
  company_profile?: string;
  confidence?: string;
  interview_process?: ResearchRound[];
  experiences?: ResearchExperience[];
  common_questions?: Array<string | { question?: string }>;
  pitfalls_and_tips?: string[];
}

function parseMeta(raw?: string): ResearchMeta {
  if (!raw) return {};
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? (parsed as ResearchMeta) : {};
  } catch {
    return {};
  }
}

function confidenceBadge(confidence?: string) {
  if (confidence === 'high') return { label: '置信度 high', cls: 'border-emerald-500/40 bg-emerald-500/12 text-emerald-500' };
  if (confidence === 'medium') return { label: '置信度 medium', cls: 'border-amber-500/40 bg-amber-500/12 text-amber-500' };
  return { label: `置信度 ${confidence || 'low'}`, cls: 'border-red-500/35 bg-red-500/10 text-red-500' };
}

function questionText(q: string | { question?: string }): string {
  return typeof q === 'string' ? q : q.question || '';
}

export default function TrackResearchTab({ detail, engines, reload }: TrackTabProps) {
  const k = detail.job.k;
  const researchList = useMemo(() => detail.artifacts.filter((a) => a.kind === 'research'), [detail.artifacts]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [mdOpen, setMdOpen] = useState(false);
  const [busy, setBusy] = useState('');

  const artifact: TrackArtifact | null = researchList.find((a) => a.id === selectedId) || researchList[0] || null;
  const meta = useMemo(() => parseMeta(artifact?.meta_json), [artifact]);
  const conf = confidenceBadge(meta.confidence);
  const questions = (meta.common_questions || []).map(questionText).filter(Boolean);

  const importToMock = useCallback(async () => {
    if (!artifact) return;
    setBusy('mock');
    try {
      const payload = await trackApi.mockFromResearch(k, artifact.id);
      if (payload.ok !== true) throw new Error(asString(payload.error, '导入失败'));
      toast.success(`已导入模拟题库：新增 ${asNumber(payload.added)} 题`, { description: asNumber(payload.skipped) ? `跳过重复 ${asNumber(payload.skipped)} 题` : undefined });
      reload();
    } catch (err) {
      toast.error(`导入失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, artifact, reload]);

  const saveToLearn = useCallback(async () => {
    if (!artifact) return;
    setBusy('learn');
    try {
      const payload = await trackApi.saveArtifactToLearn(artifact.id);
      if (payload.ok !== true) throw new Error(payload.error || '保存失败');
      toast.success('已保存到学习站', { description: payload.learn_url || payload.file_path });
      reload();
    } catch (err) {
      toast.error(`保存失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [artifact, reload]);

  const removeArtifact = useCallback(async () => {
    if (!artifact || !window.confirm('删除这份调研产物？')) return;
    try {
      await trackApi.deleteArtifact(artifact.id);
      setSelectedId(null);
      reload();
    } catch (err) {
      toast.error(`删除失败: ${formatError(err)}`);
    }
  }, [artifact, reload]);

  return (
    <div className="space-y-4">
      <TrackAiPanel
        k={k}
        taskKind="research"
        title="AI 面经调研"
        description="联网检索 Glassdoor/一亩三分地/公司博客等真实面经，产出调研 JSON → job_artifacts"
        engines={engines}
        runs={detail.ai_runs}
        onImported={reload}
      />

      {researchList.length > 1 && (
        <div className="flex flex-wrap items-center gap-1.5">
          {researchList.map((item, index) => (
            <button
              key={item.id}
              type="button"
              className={cn('chip cursor-pointer px-2 py-0.5 text-[11px] transition-colors', (artifact?.id === item.id) && 'accent')}
              onClick={() => setSelectedId(item.id)}
            >
              调研 #{researchList.length - index} · {fmtDateTime(item.created_at).slice(0, 10)}
            </button>
          ))}
        </div>
      )}

      {!artifact ? (
        <SectionCard title="面经调研报告">
          <div className="text-xs text-muted">还没有调研产物 — 用上方 AI 面板跑一轮「公司面经调研」</div>
        </SectionCard>
      ) : (
        <SectionCard
          title={<span className="inline-flex items-center gap-2">面经调研报告 <Badge variant="outline" className={cn('px-1.5 py-0 text-[10px]', conf.cls)}>{conf.label}</Badge></span>}
          description={artifact.title ? `${artifact.title} · ${fmtDateTime(artifact.created_at)}` : fmtDateTime(artifact.created_at)}
          actions={
            <>
              {questions.length > 0 && (
                <Button size="sm" variant="outline" onClick={() => void importToMock()} disabled={busy === 'mock'} title="把 common_questions 转成模拟面试题">
                  {busy === 'mock' ? <Loader2 className="animate-spin" /> : <ListPlus />}一键导入模拟面试题库
                </Button>
              )}
              {artifact.learn_url ? (
                <Link to={artifact.learn_url} className="inline-flex items-center gap-1 text-[11px] text-accent hover:underline"><BookMarked className="h-3 w-3" />已沉淀 · 打开</Link>
              ) : (
                <Button size="sm" variant="outline" onClick={() => void saveToLearn()} disabled={busy === 'learn'}>
                  {busy === 'learn' ? <Loader2 className="animate-spin" /> : <Save />}保存到学习站
                </Button>
              )}
              <Button size="sm" variant="ghost" className="text-red-500 hover:text-red-500" onClick={() => void removeArtifact()}>删除</Button>
            </>
          }
        >
          <div className="space-y-4">
            {meta.company_profile && (
              <div>
                <div className="mb-1 text-xs font-semibold text-foreground">公司画像</div>
                <p className="text-xs leading-6 text-secondary">{meta.company_profile}</p>
              </div>
            )}

            {(meta.interview_process || []).length > 0 && (
              <div>
                <div className="mb-1.5 text-xs font-semibold text-foreground">面试流程</div>
                <div className="space-y-1.5">
                  {(meta.interview_process || []).map((round, i) => (
                    <div key={i} className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-elevated/30 px-2.5 py-1.5 text-xs">
                      <Badge variant="secondary" className="flex-none px-1.5 py-0 text-[10px]">{round.round || `第${i + 1}轮`}</Badge>
                      <span className="text-muted">{round.duration || '—'}</span>
                      <span className="text-muted">{round.format || '—'}</span>
                      <span className="min-w-0 flex-1 text-secondary">{round.focus || ''}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(meta.experiences || []).length > 0 && (
              <div>
                <div className="mb-1.5 text-xs font-semibold text-foreground">面经来源</div>
                <div className="space-y-2">
                  {(meta.experiences || []).map((exp, i) => (
                    <div key={i} className="rounded-lg border border-line bg-elevated/30 px-3 py-2">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        {exp.url ? (
                          <a href={exp.url} target="_blank" rel="noopener" className="inline-flex items-center gap-1 font-medium text-accent hover:underline">
                            <ExternalLink className="h-3 w-3" />{exp.source_name || exp.url}
                          </a>
                        ) : (
                          <span className="font-medium text-foreground">{exp.source_name || '匿名来源'}</span>
                        )}
                        {exp.date && <span className="text-[10px] text-muted">{exp.date}</span>}
                        {exp.role && <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">{exp.role}</Badge>}
                      </div>
                      {exp.summary && <p className="mt-1 text-[11px] leading-5 text-secondary">{exp.summary}</p>}
                      {(exp.questions || []).length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {(exp.questions || []).map((q, qi) => <span key={qi} className="chip px-1.5 py-0 text-[10px]">{q}</span>)}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {questions.length > 0 && (
              <div>
                <div className="mb-1.5 text-xs font-semibold text-foreground">高频题（{questions.length}）</div>
                <ul className="list-decimal space-y-1 pl-5 text-xs leading-6 text-secondary">
                  {questions.map((q, i) => <li key={i}>{q}</li>)}
                </ul>
              </div>
            )}

            {(meta.pitfalls_and_tips || []).length > 0 && (
              <div>
                <div className="mb-1.5 text-xs font-semibold text-foreground">坑与提示</div>
                <ul className="list-disc space-y-1 pl-5 text-xs leading-6 text-secondary">
                  {(meta.pitfalls_and_tips || []).map((tip, i) => <li key={i}>{tip}</li>)}
                </ul>
              </div>
            )}

            {artifact.content_md && (
              <div className="rounded-lg border border-line bg-elevated/20">
                <button type="button" className="flex w-full items-center gap-1.5 px-3 py-2 text-left text-xs font-semibold text-secondary hover:text-foreground" onClick={() => setMdOpen((v) => !v)}>
                  {mdOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                  完整 Markdown 报告
                </button>
                {mdOpen && (
                  <div className="border-t border-line px-3 py-3">
                    <MarkdownPreview markdown={artifact.content_md} />
                  </div>
                )}
              </div>
            )}
          </div>
        </SectionCard>
      )}
    </div>
  );
}
