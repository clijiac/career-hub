import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { BookOpen, ExternalLink, FileText, FolderOpen, Loader2, Plus, Save, Trash2, Unlink } from 'lucide-react';
import { toast } from 'sonner';
import { outFileUrl, trackApi, type TrackOutFile, type TrackProfile } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { MarkdownPreview } from '@/pages/studio/MarkdownPreview';
import { cn } from '@/lib/utils';
import { asString, formatError } from '../utils';
import { eventTypeLabel, fmtDateTime, SectionCard, selectClass, type TrackTabProps } from './common';

const EVENT_TYPES: Array<[string, string]> = [
  ['note', '笔记'],
  ['interview', '面试'],
  ['email', '邮件'],
  ['schedule', '日程'],
  ['status_change', '状态变更'],
  ['ai_gen', 'AI 产物'],
  ['other', '其他'],
];

const KIND_LABELS: Record<string, string> = {
  jd: 'JD',
  jd_zh: 'JD中文',
  email: '邮件',
  resume_pdf: '简历PDF',
  cover_letter: 'Cover',
  other: '文件',
};

interface ProfileForm {
  round_label: string;
  priority: string;
  applied_at: string;
  channel: string;
  hr_name: string;
  hr_contact: string;
  expected_salary: string;
  offered_salary: string;
  next_action: string;
  next_action_at: string;
  summary: string;
}

function formFromTracking(tracking: TrackProfile): ProfileForm {
  return {
    round_label: tracking.round_label || '',
    priority: String(tracking.priority ?? 2),
    applied_at: tracking.applied_at || '',
    channel: tracking.channel || '',
    hr_name: tracking.hr_name || '',
    hr_contact: tracking.hr_contact || '',
    expected_salary: tracking.expected_salary || '',
    offered_salary: tracking.offered_salary || '',
    next_action: tracking.next_action || '',
    next_action_at: tracking.next_action_at || '',
    summary: tracking.summary || '',
  };
}

function Field({ label, children, wide }: { label: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <label className={cn('flex min-w-0 flex-col gap-1 text-[11px] text-muted', wide && 'sm:col-span-2 lg:col-span-4')}>
      {label}
      {children}
    </label>
  );
}

export default function TrackOverviewTab({ detail, reload }: TrackTabProps) {
  const navigate = useNavigate();
  const k = detail.job.k;
  const tracking = detail.tracking;
  const [form, setForm] = useState<ProfileForm>(() => formFromTracking(tracking));
  const [busy, setBusy] = useState('');
  const [preview, setPreview] = useState<{ name: string; loading: boolean; content: string } | null>(null);
  const [jdOpen, setJdOpen] = useState(false);
  const [eventType, setEventType] = useState('note');
  const [eventTitle, setEventTitle] = useState('');
  const [eventBody, setEventBody] = useState('');

  useEffect(() => {
    setForm(formFromTracking(tracking));
  }, [tracking]);

  const set = useCallback(<K extends keyof ProfileForm>(key: K, value: ProfileForm[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  }, []);

  const saveProfile = useCallback(async () => {
    setBusy('profile');
    try {
      await trackApi.upsert({
        k,
        tracked: 1,
        round_label: form.round_label,
        priority: Number(form.priority) || 2,
        applied_at: form.applied_at,
        channel: form.channel,
        hr_name: form.hr_name,
        hr_contact: form.hr_contact,
        expected_salary: form.expected_salary,
        offered_salary: form.offered_salary,
        next_action: form.next_action,
        next_action_at: form.next_action_at,
        summary: form.summary,
      });
      toast.success('追踪档案已保存');
      reload();
    } catch (err) {
      toast.error(`保存失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, form, reload]);

  const untrack = useCallback(async () => {
    if (!window.confirm('确定把该岗位移出追踪？（历史事件/邮件/日程保留）')) return;
    setBusy('untrack');
    try {
      await trackApi.untrack(k);
      toast.success('已移出追踪');
      navigate('/jobs/?tab=track');
    } catch (err) {
      toast.error(`操作失败: ${formatError(err)}`);
      setBusy('');
    }
  }, [k, navigate]);

  const bindOutDir = useCallback(async (slug: string) => {
    setBusy('outdir');
    try {
      await trackApi.upsert({ k, out_dir: slug });
      toast.success(slug ? `已绑定 out/${slug}` : '已解绑 out 目录');
      reload();
    } catch (err) {
      toast.error(`绑定失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, reload]);

  const bindTrackSlug = useCallback(async (slug: string) => {
    setBusy('trackslug');
    try {
      await trackApi.upsert({ k, track_slug: slug });
      toast.success(slug ? `已关联面试 track：${slug}` : '已取消面试 track 关联');
      reload();
    } catch (err) {
      toast.error(`关联失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, reload]);

  const openFile = useCallback(async (file: TrackOutFile) => {
    const slug = detail.out.slug;
    if (file.kind === 'resume_pdf' || file.name.toLowerCase().endsWith('.pdf')) return;
    setPreview({ name: file.name, loading: true, content: '' });
    try {
      const payload = await trackApi.outFile(slug, file.name);
      setPreview({ name: file.name, loading: false, content: payload.content || '' });
    } catch (err) {
      setPreview(null);
      toast.error(`读取失败: ${formatError(err)}`);
    }
  }, [detail.out.slug]);

  const addEvent = useCallback(async () => {
    if (!eventTitle.trim()) {
      toast.warning('先填事件标题');
      return;
    }
    setBusy('event');
    try {
      await trackApi.addEvent({ k, event_type: eventType, title: eventTitle.trim(), body: eventBody });
      setEventTitle('');
      setEventBody('');
      toast.success('事件已记录');
      reload();
    } catch (err) {
      toast.error(`记录失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, eventType, eventTitle, eventBody, reload]);

  const deleteEvent = useCallback(async (id: number) => {
    try {
      await trackApi.deleteEvent(id);
      reload();
    } catch (err) {
      toast.error(`删除失败: ${formatError(err)}`);
    }
  }, [reload]);

  const outSlug = detail.out.slug;
  const candidates = useMemo(() => detail.out_dir_candidates || [], [detail.out_dir_candidates]);
  const job = detail.job;

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="space-y-4">
        <SectionCard
          title="追踪档案"
          description="轮次、渠道、HR 与薪资预期，全部写进 watch.db job_tracking"
          actions={
            <>
              <Button size="sm" onClick={() => void saveProfile()} disabled={busy === 'profile'}>
                {busy === 'profile' ? <Loader2 className="animate-spin" /> : <Save />}保存档案
              </Button>
              <Button size="sm" variant="ghost" className="text-red-500 hover:text-red-500" onClick={() => void untrack()} disabled={busy === 'untrack'}>
                <Unlink />移出追踪
              </Button>
            </>
          }
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="当前轮次"><Input value={form.round_label} onChange={(e) => set('round_label', e.target.value)} placeholder="如：二面 / HR 面" className="h-8 text-xs" /></Field>
            <Field label="优先级">
              <select value={form.priority} className={selectClass} onChange={(e) => set('priority', e.target.value)}>
                <option value="0">P0 冲刺</option><option value="1">P1 高</option><option value="2">P2 常规</option><option value="3">P3 低</option>
              </select>
            </Field>
            <Field label="投递时间"><Input value={form.applied_at} onChange={(e) => set('applied_at', e.target.value)} placeholder="YYYY-MM-DD HH:MM" className="h-8 text-xs" /></Field>
            <Field label="投递渠道"><Input value={form.channel} onChange={(e) => set('channel', e.target.value)} placeholder="官网 / Boss / 内推…" className="h-8 text-xs" /></Field>
            <Field label="HR 姓名"><Input value={form.hr_name} onChange={(e) => set('hr_name', e.target.value)} className="h-8 text-xs" /></Field>
            <Field label="HR 联系方式"><Input value={form.hr_contact} onChange={(e) => set('hr_contact', e.target.value)} placeholder="邮箱 / 微信 / 电话" className="h-8 text-xs" /></Field>
            <Field label="期望薪资"><Input value={form.expected_salary} onChange={(e) => set('expected_salary', e.target.value)} className="h-8 text-xs" /></Field>
            <Field label="开出薪资"><Input value={form.offered_salary} onChange={(e) => set('offered_salary', e.target.value)} className="h-8 text-xs" /></Field>
            <Field label="下一步动作" wide><Input value={form.next_action} onChange={(e) => set('next_action', e.target.value)} placeholder="如：等二面通知 / 周五前回邮件" className="h-8 text-xs" /></Field>
            <Field label="下一步时间点" wide><Input value={form.next_action_at} onChange={(e) => set('next_action_at', e.target.value)} placeholder="YYYY-MM-DD HH:MM" className="h-8 text-xs" /></Field>
            <Field label="一句话总结" wide><Textarea value={form.summary} onChange={(e) => set('summary', e.target.value)} placeholder="这个岗位当前局面的速记…" className="min-h-16 text-xs" /></Field>
          </div>
        </SectionCard>

        <SectionCard
          title={<span className="inline-flex items-center gap-1.5"><FolderOpen className="h-3.5 w-3.5 text-accent" />out 目录绑定</span>}
          description={detail.suggested_out_dir ? `建议匹配：out/${detail.suggested_out_dir}` : '未找到建议匹配；从已有 out/ 目录中手动选择'}
          actions={
            <select value={outSlug} className={selectClass} disabled={busy === 'outdir'} onChange={(e) => void bindOutDir(e.target.value)}>
              <option value="">（不绑定）</option>
              {!candidates.some((c) => c.slug === outSlug) && outSlug && <option value={outSlug}>{outSlug}（当前）</option>}
              {candidates.map((c) => (
                <option key={c.slug} value={c.slug}>
                  {c.slug}{c.slug === detail.suggested_out_dir ? ' ★建议' : ''} · {c.file_count}文件{c.has_jd_zh ? ' · JD中' : ''}{c.has_email ? ' · 邮件' : ''}{c.has_resume_pdf ? ' · PDF' : ''}
                </option>
              ))}
            </select>
          }
        >
          {detail.out.exists ? (
            <div className="space-y-1.5">
              {detail.out.files.map((file) => {
                const isPdf = file.name.toLowerCase().endsWith('.pdf');
                return (
                  <div key={file.name} className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-elevated/40 px-2.5 py-1.5 text-xs">
                    <FileText className="h-3.5 w-3.5 flex-none text-muted" />
                    <span className="min-w-0 flex-1 truncate font-mono text-foreground">{file.name}</span>
                    <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">{KIND_LABELS[file.kind] || file.kind}</Badge>
                    <span className="font-mono text-[10px] text-muted">{(file.size / 1024).toFixed(1)}KB · {fmtDateTime(file.mtime).slice(5)}</span>
                    {isPdf ? (
                      <a href={outFileUrl(outSlug, file.name)} target="_blank" rel="noopener" className="inline-flex items-center gap-0.5 text-accent hover:underline">
                        <ExternalLink className="h-3 w-3" />打开 PDF
                      </a>
                    ) : (
                      <button type="button" className="inline-flex items-center gap-0.5 text-accent hover:underline" onClick={() => void openFile(file)}>
                        <BookOpen className="h-3 w-3" />预览
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="text-xs text-muted">{outSlug ? `out/${outSlug} 目录不存在` : '未绑定 out 目录 — 绑定后可直接回读 jd/jd-zh/email/简历 PDF'}</div>
          )}
        </SectionCard>

        <SectionCard title="完整 JD" description={`${asString(job.description).length} 字`} actions={<Button size="sm" variant="ghost" onClick={() => setJdOpen((v) => !v)}>{jdOpen ? '收起' : '展开'}</Button>}>
          {jdOpen ? (
            <div className="whitespace-pre-wrap text-sm leading-7 text-secondary">{asString(job.description) || '（该源无 JD 正文）'}</div>
          ) : (
            <div className="line-clamp-3 whitespace-pre-wrap text-sm leading-7 text-muted">{asString(job.description) || '（该源无 JD 正文）'}</div>
          )}
        </SectionCard>
      </div>

      <div className="space-y-4">
        <SectionCard
          title="11-interview 学习轨"
          description="关联后 AI 备战包会写进对应 track"
          actions={
            <select value={tracking.track_slug || ''} className={selectClass} disabled={busy === 'trackslug'} onChange={(e) => void bindTrackSlug(e.target.value)}>
              <option value="">（不关联）</option>
              {detail.available_tracks.map((t) => <option key={t.slug} value={t.slug}>{t.title || t.slug}</option>)}
            </select>
          }
        >
          {detail.interview_track ? (
            <div className="space-y-2 text-xs">
              <div className="font-medium text-foreground">{detail.interview_track.title || detail.interview_track.slug}</div>
              {detail.interview_track.summary && <div className="text-muted">{detail.interview_track.summary}</div>}
              <div className="flex flex-wrap gap-1.5">
                {(detail.interview_track.docs || []).map((doc) => (
                  doc.url ? <Link key={doc.path || doc.url} to={doc.url} className="chip accent px-1.5 py-0 text-[10px] hover:no-underline">{doc.title || doc.path}</Link> : null
                ))}
                {(detail.interview_track.quiz_links || []).map((quiz) => (
                  <Link key={quiz.id} to={quiz.url} className="chip px-1.5 py-0 text-[10px] hover:no-underline">自测 {quiz.id}</Link>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-xs text-muted">未关联 track — 选一个 11-interview 里的学习轨，AI 产物落盘后会自动回填</div>
          )}
        </SectionCard>

        <SectionCard title="事件时间线" description={`${detail.events.length} 条记录`}>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <select value={eventType} className={selectClass} onChange={(e) => setEventType(e.target.value)}>
              {EVENT_TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <Input value={eventTitle} onChange={(e) => setEventTitle(e.target.value)} placeholder="事件标题…" className="h-8 min-w-40 flex-1 text-xs" onKeyDown={(e) => { if (e.key === 'Enter') void addEvent(); }} />
            <Button size="sm" variant="outline" onClick={() => void addEvent()} disabled={busy === 'event'}><Plus />记录</Button>
            <Input value={eventBody} onChange={(e) => setEventBody(e.target.value)} placeholder="补充说明（可选）" className="h-8 w-full text-xs" />
          </div>
          {detail.events.length === 0 && <div className="text-xs text-muted">还没有事件 — 状态变更、AI 导入会自动落事件</div>}
          <div className="space-y-2">
            {detail.events.map((event) => (
              <div key={event.id} className="group flex items-start gap-2 rounded-lg border border-line bg-elevated/30 px-2.5 py-2">
                <Badge variant="secondary" className="mt-0.5 flex-none px-1.5 py-0 text-[10px]">{eventTypeLabel(event.event_type)}</Badge>
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-medium text-foreground">{event.title}</div>
                  {event.body && <div className="mt-0.5 whitespace-pre-wrap text-[11px] text-muted">{event.body}</div>}
                  <div className="mt-0.5 font-mono text-[10px] text-muted">{fmtDateTime(event.event_at)}</div>
                </div>
                <button
                  type="button"
                  className="flex-none rounded p-1 text-muted opacity-0 transition-opacity hover:bg-elevated hover:text-red-500 group-hover:opacity-100"
                  onClick={() => void deleteEvent(event.id)}
                  title="删除事件"
                ><Trash2 className="h-3.5 w-3.5" /></button>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <Dialog open={preview !== null} onOpenChange={(open) => { if (!open) setPreview(null); }}>
        <DialogContent className="max-h-[85vh] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="font-mono text-sm">out/{outSlug}/{preview?.name}</DialogTitle>
            <DialogDescription>out 目录文件预览</DialogDescription>
          </DialogHeader>
          {preview?.loading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-muted"><Loader2 className="h-4 w-4 animate-spin" />读取中…</div>
          ) : (
            <MarkdownPreview markdown={preview?.content || ''} />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
