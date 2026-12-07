import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, FileText, ListChecks } from 'lucide-react';
import { toast } from 'sonner';
import { trackApi } from '@/lib/api';
import { useBootstrap } from '@/lib/bootstrap';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatError } from '../utils';
import { fmtDateTime, SectionCard, type TrackTabProps } from './common';
import { TrackAiPanel } from './TrackAiPanel';

export default function TrackStudyTab({ detail, engines, reload }: TrackTabProps) {
  const { reload: reloadBootstrap } = useBootstrap();
  const k = detail.job.k;

  const onImported = useCallback(() => {
    reload();
    reloadBootstrap();
  }, [reload, reloadBootstrap]);

  const studyArtifacts = detail.artifacts.filter((a) => a.kind === 'study_doc' || a.kind === 'study_quiz');
  const track = detail.interview_track;

  const saveToLearn = useCallback(async (id: number) => {
    try {
      const payload = await trackApi.saveArtifactToLearn(id);
      if (payload.ok !== true) throw new Error(payload.error || '保存失败');
      toast.success('已沉淀到学习站', { description: payload.learn_url || payload.file_path });
      onImported();
    } catch (err) {
      toast.error(`保存失败: ${formatError(err)}`);
    }
  }, [onImported]);

  return (
    <div className="space-y-4">
      <TrackAiPanel
        k={k}
        taskKind="study_pack"
        title="AI 面试备战包"
        description="生成 ContentBundle v1：11-interview/&lt;slug&gt;-prep.md + 06-quiz/&lt;slug&gt;.json，导入后自动回填 learn_url 并关联 track"
        engines={engines}
        runs={detail.ai_runs}
        onImported={onImported}
      />

      <SectionCard title="备战包产物" description={`${studyArtifacts.length} 个 study_doc / study_quiz 产物`}>
        {studyArtifacts.length === 0 ? (
          <div className="text-xs text-muted">还没有备战包产物 — 用上方 AI 面板生成（Devin 直跑或复制 Prompt 手动跑）</div>
        ) : (
          <div className="space-y-1.5">
            {studyArtifacts.map((artifact) => (
              <div key={artifact.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-elevated/30 px-2.5 py-1.5 text-xs">
                <Badge variant="secondary" className="flex-none px-1.5 py-0 text-[10px]">{artifact.kind === 'study_quiz' ? '自测' : '文档'}</Badge>
                <span className="min-w-0 flex-1 truncate font-medium text-foreground">{artifact.title || artifact.file_path || `#${artifact.id}`}</span>
                <span className="font-mono text-[10px] text-muted">{fmtDateTime(artifact.created_at)}</span>
                {artifact.learn_url ? (
                  <Link to={artifact.learn_url} className="inline-flex items-center gap-0.5 text-accent hover:underline">
                    {artifact.kind === 'study_quiz' ? <ListChecks className="h-3 w-3" /> : <BookOpen className="h-3 w-3" />}
                    {artifact.kind === 'study_quiz' ? '打开自测' : '打开文档'}
                  </Link>
                ) : (
                  <Button size="sm" variant="ghost" className="h-6 px-1.5 text-[11px]" onClick={() => void saveToLearn(artifact.id)}>保存到学习站</Button>
                )}
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="关联面试 track"
        description={track ? `11-interview/${track.slug} · ${track.title || ''}` : '未关联 — 在「概览」里选择 11-interview track'}
      >
        {track ? (
          <div className="space-y-2">
            {track.summary && <div className="text-xs text-muted">{track.summary}</div>}
            <div className="flex flex-wrap gap-1.5">
              {(track.docs || []).map((doc) => (
                doc.url ? (
                  <Link key={doc.path || doc.url} to={doc.url} className="chip accent inline-flex items-center gap-1 px-2 py-0.5 text-[11px] hover:no-underline">
                    <FileText className="h-3 w-3" />{doc.title || doc.path}
                  </Link>
                ) : null
              ))}
              {(track.quiz_links || []).map((quiz) => (
                <Link key={quiz.id} to={quiz.url} className="chip inline-flex items-center gap-1 px-2 py-0.5 text-[11px] hover:no-underline">
                  <ListChecks className="h-3 w-3" />自测 {quiz.id}
                </Link>
              ))}
              {(track.docs || []).length === 0 && (track.quiz_links || []).length === 0 && (
                <span className="text-xs text-muted">该 track 暂无文档/自测</span>
              )}
            </div>
          </div>
        ) : (
          <div className="text-xs text-muted">关联后，这里直接列出 track 下的备战文档与自测链接</div>
        )}
      </SectionCard>
    </div>
  );
}
