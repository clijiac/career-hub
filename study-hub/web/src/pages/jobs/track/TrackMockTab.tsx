import { useCallback, useMemo, useState } from 'react';
import { ChevronDown, ChevronRight, Eye, EyeOff, Loader2, Plus, Save, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { trackApi, type TrackMockQuestion } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { cn, percent } from '@/lib/utils';
import { formatError } from '../utils';
import { masteryMeta, SectionCard, selectClass, type TrackTabProps } from './common';
import { TrackAiPanel } from './TrackAiPanel';

const CATEGORY_OPTIONS: Array<[string, string]> = [
  ['technical', '技术'],
  ['system_design', '系统设计'],
  ['behavioral', '行为'],
  ['project', '项目复盘'],
  ['hr', 'HR 常规'],
];

const CATEGORY_LABELS: Record<string, string> = Object.fromEntries(CATEGORY_OPTIONS);
const MASTERY_ORDER: Array<[string, string]> = [['unseen', '未练'], ['shaky', '不扎实'], ['solid', '已掌握']];
const DIFF_LABELS: Record<string, string> = { E: 'E', M: 'M', H: 'H' };

function parseFollowUps(raw?: string): string[] {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.map((item) => String(item)) : [];
  } catch {
    return [];
  }
}

function MockCard({ q, blind, onChanged }: { q: TrackMockQuestion; blind: boolean; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [myAnswer, setMyAnswer] = useState(q.my_answer || '');
  const [busy, setBusy] = useState('');
  const mastery = masteryMeta(q.mastery);
  const followUps = parseFollowUps(q.follow_ups);

  const patch = useCallback(async (fields: Record<string, unknown>, okMsg: string) => {
    setBusy('save');
    try {
      await trackApi.upsertMock({ id: q.id, ...fields });
      toast.success(okMsg);
      onChanged();
    } catch (err) {
      toast.error(`保存失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [q.id, onChanged]);

  const remove = useCallback(async () => {
    if (!window.confirm('删除这道模拟题？')) return;
    try {
      await trackApi.deleteMock(q.id);
      onChanged();
    } catch (err) {
      toast.error(`删除失败: ${formatError(err)}`);
    }
  }, [q.id, onChanged]);

  return (
    <div className="rounded-lg border border-line bg-elevated/30">
      <div
        className="flex cursor-pointer flex-wrap items-center gap-2 px-3 py-2.5"
        role="button"
        tabIndex={0}
        onClick={() => setOpen((v) => !v)}
        onKeyDown={(e) => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); setOpen((v) => !v); } }}
      >
        {open ? <ChevronDown className="h-3.5 w-3.5 flex-none text-muted" /> : <ChevronRight className="h-3.5 w-3.5 flex-none text-muted" />}
        <Badge variant="secondary" className="flex-none px-1.5 py-0 text-[10px]">{CATEGORY_LABELS[q.category] || q.category}</Badge>
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 font-mono text-[10px]', q.difficulty === 'H' ? 'border-red-500/40 text-red-500' : q.difficulty === 'E' ? 'border-emerald-500/40 text-emerald-500' : 'border-line-strong text-muted')}>{DIFF_LABELS[q.difficulty] || q.difficulty}</Badge>
        <span className="min-w-0 flex-1 text-xs font-medium text-foreground">{q.question}</span>
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 text-[10px]', mastery.cls)}>{mastery.label}</Badge>
      </div>
      {open && (
        <div className="space-y-3 border-t border-line px-3 py-3">
          {q.intent && <div className="text-[11px] text-muted"><span className="font-semibold text-secondary">考察点：</span>{q.intent}</div>}
          <div>
            <div className="mb-1 text-[10px] font-semibold text-muted">参考答案</div>
            {blind ? (
              <div className="rounded-md border border-dashed border-line-strong px-2.5 py-2 text-[11px] text-muted">盲练模式已隐藏 — 先在下面写完自己的回答再关掉盲练对答案</div>
            ) : (
              <div className="whitespace-pre-wrap rounded-md border border-line bg-code p-2.5 text-xs leading-6 text-secondary">{q.reference_answer || '（无参考答案）'}</div>
            )}
          </div>
          {followUps.length > 0 && (
            <div>
              <div className="mb-1 text-[10px] font-semibold text-muted">可能追问</div>
              <ul className="list-disc space-y-0.5 pl-5 text-[11px] text-secondary">
                {followUps.map((fu, i) => <li key={i}>{fu}</li>)}
              </ul>
            </div>
          )}
          <div>
            <div className="mb-1 flex items-center justify-between">
              <span className="text-[10px] font-semibold text-muted">我的回答 my_answer</span>
              <Button size="sm" variant="secondary" className="h-6 px-2 text-[11px]" onClick={() => void patch({ my_answer: myAnswer }, '回答已保存')} disabled={busy === 'save'}>
                {busy === 'save' ? <Loader2 className="animate-spin" /> : <Save />}保存
              </Button>
            </div>
            <Textarea value={myAnswer} onChange={(e) => setMyAnswer(e.target.value)} placeholder="用自己的话写/说一遍…" className="min-h-24 text-xs" />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[10px] font-semibold text-muted">掌握度</span>
            <div className="flex items-center gap-1 rounded-lg bg-elevated p-0.5">
              {MASTERY_ORDER.map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={cn('rounded-md px-2 py-0.5 text-[11px] transition-colors', (q.mastery || 'unseen') === value ? masteryMeta(value).cls + ' border bg-surface' : 'text-muted hover:text-foreground')}
                  onClick={() => void patch({ mastery: value }, '掌握度已更新')}
                >{label}</button>
              ))}
            </div>
            <span className="ml-auto text-[10px] text-muted">来源：{q.source || 'ai'}</span>
            <button type="button" className="rounded p-1 text-muted transition-colors hover:bg-elevated hover:text-red-500" onClick={() => void remove()} title="删除题目"><Trash2 className="h-3.5 w-3.5" /></button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function TrackMockTab({ detail, engines, reload }: TrackTabProps) {
  const k = detail.job.k;
  const [addOpen, setAddOpen] = useState(false);
  const [blind, setBlind] = useState(false);
  const [catFilter, setCatFilter] = useState('');
  const [masteryFilter, setMasteryFilter] = useState('');
  const [busy, setBusy] = useState('');
  const [form, setForm] = useState({ category: 'technical', difficulty: 'M', question: '', intent: '', reference_answer: '', follow_ups: '' });

  const questions = detail.mock_questions;
  const solid = questions.filter((q) => q.mastery === 'solid').length;
  const pct = percent(solid, questions.length);

  const filtered = useMemo(() => questions.filter((q) => {
    if (catFilter && q.category !== catFilter) return false;
    if (masteryFilter && (q.mastery || 'unseen') !== masteryFilter) return false;
    return true;
  }), [questions, catFilter, masteryFilter]);

  const add = useCallback(async () => {
    if (!form.question.trim()) {
      toast.warning('题目必填');
      return;
    }
    setBusy('add');
    try {
      await trackApi.upsertMock({
        k,
        category: form.category,
        difficulty: form.difficulty,
        question: form.question.trim(),
        intent: form.intent,
        reference_answer: form.reference_answer,
        follow_ups: form.follow_ups.split('\n').map((line) => line.trim()).filter(Boolean),
        source: 'manual',
      });
      toast.success('模拟题已添加');
      setAddOpen(false);
      setForm({ category: 'technical', difficulty: 'M', question: '', intent: '', reference_answer: '', follow_ups: '' });
      reload();
    } catch (err) {
      toast.error(`添加失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, form, reload]);

  return (
    <div className="space-y-4">
      <TrackAiPanel
        k={k}
        taskKind="mock_questions"
        title="AI 模拟题生成"
        description="一次产出 10-15 道贴 JD 的高仿真题（技术深挖/系统设计取舍/项目复盘/HR）"
        engines={engines}
        runs={detail.ai_runs}
        onImported={reload}
      />

      <SectionCard
        title="模拟面试题库"
        description={`${questions.length} 题 · 已掌握 ${solid} 题`}
        actions={
          <>
            <button
              type="button"
              className={cn('inline-flex h-7 items-center gap-1 rounded-md border px-2 text-[11px] transition-colors', blind ? 'border-amber-500/50 bg-amber-500/12 text-amber-500' : 'border-line-strong text-muted hover:text-foreground')}
              onClick={() => setBlind((v) => !v)}
              title="盲练模式：隐藏参考答案，先自己答"
            >
              {blind ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}盲练模式
            </button>
            <Button size="sm" variant="outline" onClick={() => setAddOpen(true)}><Plus />手动加题</Button>
          </>
        }
      >
        <div className="mb-3">
          <div className="mb-1 flex items-center justify-between text-[11px] text-muted">
            <span>掌握进度</span><span className="font-mono text-accent">{solid}/{questions.length} · {pct}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-elevated">
            <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${pct}%` }} />
          </div>
        </div>

        <div className="mb-3 flex flex-wrap items-center gap-2">
          <select value={catFilter} className={selectClass} onChange={(e) => setCatFilter(e.target.value)}>
            <option value="">全部类型</option>
            {CATEGORY_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <select value={masteryFilter} className={selectClass} onChange={(e) => setMasteryFilter(e.target.value)}>
            <option value="">全部掌握度</option>
            {MASTERY_ORDER.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <span className="text-[11px] text-muted">显示 {filtered.length}/{questions.length}</span>
        </div>

        {filtered.length === 0 ? (
          <div className="text-xs text-muted">{questions.length === 0 ? '还没有模拟题 — 用 AI 生成或手动加题' : '当前筛选无题目'}</div>
        ) : (
          <div className="space-y-2">
            {filtered.map((q) => <MockCard key={q.id} q={q} blind={blind} onChanged={reload} />)}
          </div>
        )}
      </SectionCard>

      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>手动加模拟题</DialogTitle>
            <DialogDescription>来源标记为 manual；follow_ups 每行一条追问</DialogDescription>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-3">
            <label className="flex flex-col gap-1 text-[11px] text-muted">类型
              <select value={form.category} className={selectClass} onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}>
                {CATEGORY_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-muted">难度
              <select value={form.difficulty} className={selectClass} onChange={(e) => setForm((p) => ({ ...p, difficulty: e.target.value }))}>
                <option value="E">E 容易</option><option value="M">M 中等</option><option value="H">H 困难</option>
              </select>
            </label>
          </div>
          <label className="flex flex-col gap-1 text-[11px] text-muted">题目（面试官原话）
            <Textarea value={form.question} onChange={(e) => setForm((p) => ({ ...p, question: e.target.value }))} className="min-h-16 text-xs" />
          </label>
          <label className="flex flex-col gap-1 text-[11px] text-muted">考察点 intent
            <Input value={form.intent} onChange={(e) => setForm((p) => ({ ...p, intent: e.target.value }))} className="h-8 text-xs" />
          </label>
          <label className="flex flex-col gap-1 text-[11px] text-muted">参考答案 reference_answer
            <Textarea value={form.reference_answer} onChange={(e) => setForm((p) => ({ ...p, reference_answer: e.target.value }))} className="min-h-24 text-xs" />
          </label>
          <label className="flex flex-col gap-1 text-[11px] text-muted">追问（每行一条）
            <Textarea value={form.follow_ups} onChange={(e) => setForm((p) => ({ ...p, follow_ups: e.target.value }))} className="min-h-16 text-xs" />
          </label>
          <DialogFooter>
            <Button size="sm" onClick={() => void add()} disabled={busy === 'add'}>{busy === 'add' ? <Loader2 className="animate-spin" /> : <Plus />}添加</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
