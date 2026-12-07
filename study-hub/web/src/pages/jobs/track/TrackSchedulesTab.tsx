import { useCallback, useEffect, useMemo, useState } from 'react';
import { CalendarPlus, ChevronDown, ChevronRight, Clock3, Download, ExternalLink, History, Loader2, MapPin, Save, Trash2, User } from 'lucide-react';
import { toast } from 'sonner';
import { icsUrl, trackApi, type TrackSchedule } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { formatError } from '../utils';
import { countdownLabel, fmtDateTime, SectionCard, selectClass, type TrackTabProps } from './common';

const KIND_OPTIONS: Array<[string, string]> = [
  ['interview', '面试'],
  ['hr_call', 'HR 电话'],
  ['written_test', '笔试'],
  ['online_assessment', '在线测评'],
  ['other', '其他'],
];

const KIND_LABELS: Record<string, string> = Object.fromEntries(KIND_OPTIONS);
const STATUS_OPTIONS: Array<[string, string]> = [['upcoming', '即将开始'], ['done', '已完成'], ['cancelled', '已取消']];

function toInputDT(value?: string): string {
  return (value || '').replace(' ', 'T').slice(0, 16);
}

function fromInputDT(value: string): string {
  return value.replace('T', ' ').slice(0, 16);
}

function isLink(value?: string): boolean {
  return /^https?:\/\//i.test(value || '');
}

function ScheduleCard({ sch, now, onChanged }: { sch: TrackSchedule; now: number; onChanged: () => void }) {
  const [prepNote, setPrepNote] = useState(sch.prep_note || '');
  const [feedback, setFeedback] = useState(sch.feedback || '');
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState('');

  useEffect(() => {
    setPrepNote(sch.prep_note || '');
    setFeedback(sch.feedback || '');
  }, [sch.prep_note, sch.feedback]);

  const patch = useCallback(async (fields: Record<string, unknown>, okMsg: string) => {
    setBusy('save');
    try {
      await trackApi.upsertSchedule({ id: sch.id, ...fields });
      toast.success(okMsg);
      onChanged();
    } catch (err) {
      toast.error(`保存失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [sch.id, onChanged]);

  const remove = useCallback(async () => {
    if (!window.confirm(`删除日程「${sch.title}」？`)) return;
    try {
      await trackApi.deleteSchedule(sch.id);
      onChanged();
    } catch (err) {
      toast.error(`删除失败: ${formatError(err)}`);
    }
  }, [sch.id, sch.title, onChanged]);

  const upcoming = sch.status === 'upcoming';
  const cd = upcoming ? countdownLabel(sch.start_at, now) : '';

  return (
    <div className="rounded-lg border border-line bg-elevated/30 px-3 py-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary" className="flex-none px-1.5 py-0 text-[10px]">{KIND_LABELS[sch.kind] || sch.kind}</Badge>
        <span className="min-w-0 flex-1 truncate text-xs font-medium text-foreground">{sch.title}</span>
        {cd && <Badge variant="warning" className="flex-none px-1.5 py-0 font-mono text-[10px]">{cd}</Badge>}
        <button type="button" className="rounded p-1 text-muted transition-colors hover:bg-elevated hover:text-red-500" onClick={() => void remove()} title="删除日程"><Trash2 className="h-3.5 w-3.5" /></button>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
        <span className="inline-flex items-center gap-1"><Clock3 className="h-3 w-3" />{fmtDateTime(sch.start_at)}{sch.end_at ? ` → ${(sch.end_at || '').slice(11, 16)}` : ''}</span>
        {sch.timezone && <span className="font-mono text-[10px]">{sch.timezone}</span>}
        {sch.interviewer && <span className="inline-flex items-center gap-1"><User className="h-3 w-3" />{sch.interviewer}</span>}
        {sch.location_or_link && (
          isLink(sch.location_or_link) ? (
            <a href={sch.location_or_link} target="_blank" rel="noopener" className="inline-flex items-center gap-1 text-accent hover:underline">
              <ExternalLink className="h-3 w-3" />会议链接
            </a>
          ) : (
            <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" />{sch.location_or_link}</span>
          )
        )}
        <label className="ml-auto inline-flex items-center gap-1 text-[11px] text-muted">
          状态
          <select value={sch.status || 'upcoming'} className="h-6 rounded border border-line-strong bg-surface px-1.5 text-[11px] text-foreground" onChange={(e) => void patch({ status: e.target.value }, '日程状态已更新')}>
            {STATUS_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <button type="button" className="inline-flex items-center gap-0.5 text-accent hover:underline" onClick={() => setOpen((v) => !v)}>
          {open ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}备战笔记/复盘
        </button>
      </div>
      {open && (
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          <div>
            <div className="mb-1 text-[10px] font-semibold text-muted">备战笔记 prep_note</div>
            <Textarea value={prepNote} onChange={(e) => setPrepNote(e.target.value)} placeholder="要刷的题、要问的问题、注意事项…" className="min-h-20 text-xs" />
          </div>
          <div>
            <div className="mb-1 text-[10px] font-semibold text-muted">复盘反馈 feedback</div>
            <Textarea value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="面完后记录考察点与表现…" className="min-h-20 text-xs" />
          </div>
          <div className="sm:col-span-2">
            <Button size="sm" variant="secondary" onClick={() => void patch({ prep_note: prepNote, feedback }, '已保存')} disabled={busy === 'save'}>
              {busy === 'save' ? <Loader2 className="animate-spin" /> : <Save />}保存笔记
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function TrackSchedulesTab({ detail, reload }: TrackTabProps) {
  const k = detail.job.k;
  const [now, setNow] = useState(Date.now());
  const [addOpen, setAddOpen] = useState(false);
  const [busy, setBusy] = useState('');
  const [form, setForm] = useState({ kind: 'interview', title: '', start_at: '', end_at: '', timezone: 'Asia/Shanghai', location_or_link: '', interviewer: '' });

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => window.clearInterval(timer);
  }, []);

  const upcoming = useMemo(() => detail.schedules.filter((s) => s.status === 'upcoming').sort((a, b) => (a.start_at || '').localeCompare(b.start_at || '')), [detail.schedules]);
  const past = useMemo(() => detail.schedules.filter((s) => s.status !== 'upcoming'), [detail.schedules]);

  const add = useCallback(async () => {
    if (!form.title.trim() || !form.start_at) {
      toast.warning('标题与开始时间必填');
      return;
    }
    setBusy('add');
    try {
      await trackApi.upsertSchedule({
        k,
        kind: form.kind,
        title: form.title.trim(),
        start_at: fromInputDT(form.start_at),
        end_at: fromInputDT(form.end_at),
        timezone: form.timezone || 'Asia/Shanghai',
        location_or_link: form.location_or_link,
        interviewer: form.interviewer,
      });
      toast.success('日程已添加');
      setAddOpen(false);
      setForm((prev) => ({ ...prev, title: '', start_at: '', end_at: '', location_or_link: '', interviewer: '' }));
      reload();
    } catch (err) {
      toast.error(`添加失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, form, reload]);

  return (
    <div className="space-y-4">
      <SectionCard
        title="即将到来"
        description={`${upcoming.length} 场安排 · 状态 upcoming 自动进看板提醒条`}
        actions={
          <>
            <a href={icsUrl(k)} className="inline-flex items-center gap-1 text-[11px] text-accent hover:underline" title="导出该岗位全部日程为 .ics"><Download className="h-3 w-3" />导出 .ics</a>
            <Button size="sm" onClick={() => setAddOpen((v) => !v)}><CalendarPlus />{addOpen ? '收起' : '添加日程'}</Button>
          </>
        }
      >
        {addOpen && (
          <div className="mb-3 grid grid-cols-1 gap-2 rounded-lg border border-line bg-elevated/40 p-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="flex flex-col gap-1 text-[11px] text-muted">类型
              <select value={form.kind} className={selectClass} onChange={(e) => setForm((p) => ({ ...p, kind: e.target.value }))}>
                {KIND_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted sm:col-span-1 lg:col-span-3">标题
              <Input value={form.title} onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))} placeholder="如：一面 · 技术面" className="h-8 text-xs" />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted">开始
              <Input type="datetime-local" value={form.start_at} onChange={(e) => setForm((p) => ({ ...p, start_at: e.target.value }))} className="h-8 text-xs" />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted">结束
              <Input type="datetime-local" value={form.end_at} onChange={(e) => setForm((p) => ({ ...p, end_at: e.target.value }))} className="h-8 text-xs" />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted">时区
              <Input value={form.timezone} onChange={(e) => setForm((p) => ({ ...p, timezone: e.target.value }))} className="h-8 text-xs" />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted">面试官
              <Input value={form.interviewer} onChange={(e) => setForm((p) => ({ ...p, interviewer: e.target.value }))} className="h-8 text-xs" />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted sm:col-span-2 lg:col-span-4">地点 / 会议链接
              <Input value={form.location_or_link} onChange={(e) => setForm((p) => ({ ...p, location_or_link: e.target.value }))} placeholder="Zoom/Meet 链接或线下地址" className="h-8 text-xs" />
            </label>
            <div className="sm:col-span-2 lg:col-span-4">
              <Button size="sm" onClick={() => void add()} disabled={busy === 'add'}>{busy === 'add' ? <Loader2 className="animate-spin" /> : <CalendarPlus />}保存日程</Button>
            </div>
          </div>
        )}
        {upcoming.length === 0 ? (
          <div className="text-xs text-muted">暂无即将到来的安排</div>
        ) : (
          <div className="space-y-2">
            {upcoming.map((sch) => <ScheduleCard key={sch.id} sch={sch} now={now} onChanged={reload} />)}
          </div>
        )}
      </SectionCard>

      <SectionCard title={<span className="inline-flex items-center gap-1.5"><History className="h-3.5 w-3.5 text-muted" />历史日程</span>} description={`${past.length} 条 done/cancelled`}>
        {past.length === 0 ? (
          <div className="text-xs text-muted">还没有历史日程</div>
        ) : (
          <div className="space-y-2 opacity-80">
            {past.map((sch) => <ScheduleCard key={sch.id} sch={sch} now={now} onChanged={reload} />)}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
