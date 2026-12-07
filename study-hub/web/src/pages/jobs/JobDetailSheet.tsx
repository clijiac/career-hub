import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Banknote, Building2, CalendarDays, Copy, ExternalLink, Globe2, Loader2, MapPin, Pencil, Rocket, Sparkles, Star, Target, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { jobsApi, studioApi, trackApi, type JobItem } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { LoadingBlock } from '@/components/feedback';
import { cn } from '@/lib/utils';
import { asString, asStringArray, buildJobMarkdown, copyText, formatError } from './utils';
import type { DisplayJob, StatusOption } from './types';

const selectClass = 'h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35';

interface JobDetailSheetProps {
  job: DisplayJob | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  statuses: StatusOption[];
  evalResult?: string;
  refreshNonce: number;
  onToggleFav: (job: JobItem, note?: string) => Promise<number>;
  onSaveNote: (job: JobItem, note: string) => Promise<boolean>;
  onStatusChange: (job: JobItem, status: string) => Promise<boolean>;
  onEdit: (job: JobItem) => void;
  onDelete: (k: string) => Promise<boolean>;
}

export function JobDetailSheet({
  job,
  open,
  onOpenChange,
  statuses,
  evalResult,
  refreshNonce,
  onToggleFav,
  onSaveNote,
  onStatusChange,
  onEdit,
  onDelete,
}: JobDetailSheetProps) {
  const navigate = useNavigate();
  const [detail, setDetail] = useState<JobItem | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState('');

  useEffect(() => {
    if (!open || !job) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    jobsApi.detail(job.k)
      .then((payload) => {
        if (cancelled) return;
        setDetail(payload);
        setNote(asString(payload.note, asString(job.note)));
      })
      .catch((err) => {
        if (!cancelled) setError(formatError(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, job?.k, refreshNonce]);

  useEffect(() => {
    if (!open) {
      setDetail(null);
      setError('');
      setBusy('');
    }
  }, [open]);

  const merged: JobItem | null = job ? (detail ? { ...job, ...detail } : job) : null;
  const hits = merged?.match_hits || [];
  const statusOptions = statuses.length ? statuses : [{ value: '', label: '未处理' }];

  const runMutation = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    try {
      await fn();
    } finally {
      setBusy('');
    }
  };

  const toggleFav = () => {
    if (!merged) return;
    void runMutation('fav', async () => {
      try {
        const nextFav = await onToggleFav(merged, note);
        if (nextFav >= 0) setDetail((prev) => (prev ? { ...prev, fav: nextFav, note } : prev));
      } catch {}
    });
  };

  const saveNote = () => {
    if (!merged) return;
    void runMutation('note', async () => {
      try {
        const ok = await onSaveNote(merged, note);
        if (ok) setDetail((prev) => (prev ? { ...prev, note } : prev));
      } catch {}
    });
  };

  const changeStatus = (status: string) => {
    if (!merged) return;
    void runMutation('status', async () => {
      try {
        const ok = await onStatusChange(merged, status);
        if (ok) setDetail((prev) => (prev ? { ...prev, status } : prev));
      } catch {}
    });
  };

  const copyJd = () => {
    if (!merged) return;
    void runMutation('copy', async () => {
      try {
        await copyText(buildJobMarkdown(merged));
        toast.success('JD Markdown 已复制');
      } catch (err) {
        toast.error(`复制失败: ${formatError(err)}`);
      }
    });
  };

  const copyEvalPrompt = () => {
    if (!merged) return;
    void runMutation('eval', async () => {
      try {
        const payload = await jobsApi.evalJob({ k: merged.k });
        if (payload.ok !== true || typeof payload.prompt !== 'string') throw new Error(asString(payload.msg || payload.error, '深评指令生成失败'));
        await copyText(payload.prompt);
        toast.success('AI 深评指令已复制', { description: `贴给任意 agent 会话；JD 已另存 ${asString(payload.jd)}` });
      } catch (err) {
        toast.error(`深评指令失败: ${formatError(err)}`);
      }
    });
  };

  const openTracking = () => {
    if (!merged) return;
    void runMutation('track', async () => {
      try {
        if (!merged.tracked) {
          await trackApi.upsert({ k: merged.k, tracked: 1 });
          setDetail((prev) => (prev ? { ...prev, tracked: 1 } : prev));
          toast.success('已加入 JD 追踪');
        }
        onOpenChange(false);
        navigate(`/jobs/track?k=${encodeURIComponent(merged.k)}`);
      } catch (err) {
        toast.error(`加入追踪失败: ${formatError(err)}`);
      }
    });
  };

  const generateInterviewPrompt = () => {
    if (!merged) return;
    void runMutation('interview', async () => {
      try {
        const payload = await studioApi.generatePrompt({ kind: 'interview_pack', job_k: merged.k });
        if (payload.ok !== true || typeof payload.prompt !== 'string') throw new Error(asString(payload.error, '面试冲刺 Prompt 生成失败'));
        await copyText(payload.prompt);
        const warnings = asStringArray(payload.warnings);
        toast.success('面试冲刺 Prompt 已复制', { description: warnings.length ? warnings.join('；') : '可粘贴到 AI Studio 或任意 agent 会话' });
      } catch (err) {
        toast.error(`生成失败: ${formatError(err)}`);
      }
    });
  };

  const deleteManual = () => {
    if (!merged) return;
    if (!window.confirm('确定删除这条录入 JD？（连带收藏备注一起清掉）')) return;
    void runMutation('delete', async () => {
      const ok = await onDelete(merged.k);
      if (ok) onOpenChange(false);
    });
  };

  const metaItems = merged ? [
    { icon: Building2, label: '公司', value: merged.company },
    { icon: MapPin, label: '地点', value: merged.location },
    { icon: Banknote, label: '薪资', value: merged.salary },
    { icon: CalendarDays, label: '发布', value: merged.publish_time },
  ].filter((item) => item.value) : [];

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="flex w-full flex-col overflow-y-auto sm:max-w-2xl xl:max-w-3xl 4xl:max-w-4xl">
        <SheetHeader className="pr-8">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="success" className="font-mono">◆{merged?.match || '?'}</Badge>
            {merged?.source && <Badge variant="secondary">{merged.source}</Badge>}
            {evalResult && <Badge variant="success" title={`career-ops 深评结果：${evalResult}`}>{evalResult}</Badge>}
          </div>
          <SheetTitle className="leading-snug">{merged?.title || '岗位详情'}</SheetTitle>
          <SheetDescription>{merged ? `${merged.company || '未知公司'} · ${merged.location || '地点未知'}` : '读取岗位详情'}</SheetDescription>
        </SheetHeader>

        {loading && <LoadingBlock label="正在读取完整 JD…" />}
        {error && <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">{error}</div>}

        {merged && (
          <div className="flex min-h-0 flex-1 flex-col gap-5 pb-4">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {metaItems.map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.label} className="rounded-lg border border-line bg-elevated/60 p-2.5">
                    <div className="flex items-center gap-1 text-[10px] uppercase tracking-wide text-muted"><Icon className="h-3 w-3" />{item.label}</div>
                    <div className="mt-1 truncate text-xs font-medium text-foreground" title={String(item.value)}>{String(item.value)}</div>
                  </div>
                );
              })}
            </div>

            {hits.length > 0 && (
              <div>
                <div className="mb-2 text-xs font-semibold text-muted">匹配命中</div>
                <div className="flex flex-wrap gap-1.5">
                  {hits.map((hit) => <span key={hit} className="chip accent">{hit}</span>)}
                </div>
              </div>
            )}

            <div className="rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center gap-2">
                <Button variant={merged.fav ? 'default' : 'outline'} size="sm" onClick={toggleFav} disabled={busy === 'fav'}>
                  <Star className={cn(merged.fav && 'fill-current')} />{merged.fav ? '已收藏' : '收藏'}
                </Button>
                <label className="flex items-center gap-2 text-xs text-muted">状态
                  <select value={String(merged.status || '')} className={selectClass} disabled={busy === 'status'} onChange={(event) => changeStatus(event.target.value)}>
                    {statusOptions.map((status) => <option key={status.value || 'empty'} value={status.value}>{status.label}</option>)}
                  </select>
                </label>
              </div>
              <div className="mt-3 flex gap-2">
                <Input value={note} onChange={(event) => setNote(event.target.value)} placeholder="备注（如：已投递 / 想去 / 技术栈匹配度）" className="h-8 text-xs" />
                <Button variant="secondary" size="sm" onClick={saveNote} disabled={busy === 'note'}>{busy === 'note' ? '保存中…' : '保存备注'}</Button>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={copyJd} disabled={busy === 'copy' || loading}><Copy />复制 JD</Button>
              <Button variant="outline" size="sm" onClick={copyEvalPrompt} disabled={busy === 'eval'}><Sparkles />AI 深评指令</Button>
              <Button size="sm" onClick={openTracking} disabled={busy === 'track'}>
                {busy === 'track' ? <Loader2 className="animate-spin" /> : <Target />}{merged.tracked ? '打开追踪面板' : '加入追踪'}
              </Button>
              <Button size="sm" onClick={generateInterviewPrompt} disabled={busy === 'interview'} className="bg-[#10b981] text-white hover:bg-[#0da271]">
                {busy === 'interview' ? <Loader2 className="animate-spin" /> : <Rocket />}生成面试冲刺 Prompt
              </Button>
              <Link to={`/studio?prompt=interview_pack&job=${encodeURIComponent(merged.k)}`} className={buttonVariants({ variant: 'outline', size: 'sm' })}>
                打开 AI Studio 粘贴导入 →
              </Link>
              {merged.url && (
                <a href={String(merged.url)} target="_blank" rel="noopener" className={buttonVariants({ variant: 'ghost', size: 'sm' })}>
                  <ExternalLink />原始链接
                </a>
              )}
              {merged.source === '录入' && (
                <>
                  <Button variant="secondary" size="sm" onClick={() => onEdit(merged)} disabled={loading}><Pencil />编辑</Button>
                  <Button variant="destructive" size="sm" onClick={deleteManual} disabled={busy === 'delete'}><Trash2 />删除</Button>
                </>
              )}
            </div>

            {merged.contact ? <div className="rounded-lg border border-accent/25 bg-accent-soft px-3 py-2 text-xs text-accent">联系方式：{String(merged.contact)}</div> : null}

            <div className="min-h-0 flex-1 rounded-xl border border-line bg-elevated/40">
              <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
                <div className="text-xs font-semibold text-muted">完整 JD</div>
                {merged.first_seen && <div className="text-[11px] text-muted">入库 {String(merged.first_seen).slice(0, 10)}</div>}
              </div>
              <div className="whitespace-pre-wrap px-4 py-3 text-sm leading-7 text-secondary">
                {loading && !detail ? '正在读取 JD 正文…' : asString(merged.description) || '（该源无 JD 正文，请打开原始链接查看）'}
              </div>
            </div>

            <div className="flex items-center gap-2 text-[11px] text-muted"><Globe2 className="h-3 w-3" />岗位 key：<span className="font-mono">{merged.k}</span></div>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
}
