import { useCallback, useRef, useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, FileUp, Inbox, Loader2, MailPlus, Paperclip, Trash2, Wand2 } from 'lucide-react';
import { toast } from 'sonner';
import { trackApi, type TrackEmail, type TrackEmailParsed } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { formatError } from '../utils';
import { fmtDateTime, SectionCard, type TrackTabProps } from './common';

function parseAttachments(raw?: string): string[] {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.map((item) => String(item)) : [];
  } catch {
    return raw ? [raw] : [];
  }
}

function EmailCard({ email, expanded, onToggle, onDelete }: { email: TrackEmail; expanded: boolean; onToggle: () => void; onDelete: () => void }) {
  const outbound = email.direction !== 'inbound';
  const attachments = parseAttachments(email.attachments);
  return (
    <div className="rounded-lg border border-line bg-elevated/30 px-3 py-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="outline" className={cn('flex-none px-1.5 py-0 text-[10px]', outbound ? 'border-sky-500/40 bg-sky-500/10 text-sky-500' : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-500')}>
          {outbound ? <ArrowUpRight className="mr-0.5 h-2.5 w-2.5" /> : <ArrowDownLeft className="mr-0.5 h-2.5 w-2.5" />}
          {outbound ? '发出' : '收到'}
        </Badge>
        <span className="min-w-0 flex-1 truncate text-xs font-medium text-foreground">{email.subject || '（无主题）'}</span>
        <span className="font-mono text-[10px] text-muted">{fmtDateTime(email.sent_at)}</span>
        <button type="button" className="rounded p-1 text-muted transition-colors hover:bg-elevated hover:text-red-500" onClick={onDelete} title="删除邮件"><Trash2 className="h-3.5 w-3.5" /></button>
      </div>
      <div className="mt-1 truncate text-[11px] text-muted">
        {email.sender || '—'} → {email.recipient || '—'}
        {email.source_file && <span className="ml-2 font-mono text-[10px]">来自 {email.source_file}</span>}
      </div>
      {email.summary && <div className="mt-1 text-[11px] text-secondary">{email.summary}</div>}
      {email.body && (
        <button type="button" className="mt-1 text-[11px] text-accent hover:underline" onClick={onToggle}>
          {expanded ? '收起正文' : '展开正文'}
        </button>
      )}
      {expanded && <div className="mt-1.5 max-h-72 overflow-y-auto whitespace-pre-wrap rounded-md border border-line bg-code p-2.5 text-xs leading-6 text-secondary">{email.body}</div>}
      {attachments.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {attachments.map((att) => <span key={att} className="chip inline-flex items-center gap-1 px-1.5 py-0 text-[10px]"><Paperclip className="h-2.5 w-2.5" />{att}</span>)}
        </div>
      )}
    </div>
  );
}

export default function TrackEmailsTab({ detail, reload }: TrackTabProps) {
  const k = detail.job.k;
  const [open, setOpen] = useState(false);
  const [raw, setRaw] = useState('');
  const [parsed, setParsed] = useState<TrackEmailParsed | null>(null);
  const [busy, setBusy] = useState('');
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);

  const parse = useCallback(async (text?: string) => {
    const body = (text ?? raw).trim();
    if (!body) {
      toast.warning('先粘贴邮件原文或拖入 .eml 文件');
      return;
    }
    setBusy('parse');
    try {
      const payload = await trackApi.parseEmail(body);
      setParsed(payload.parsed || null);
      if (!payload.parsed?.subject && !payload.parsed?.body) toast.warning('解析结果为空，仍可直接保存原文');
    } catch (err) {
      toast.error(`解析失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [raw]);

  const readFile = useCallback((file: File) => {
    const reader = new FileReader();
    reader.onload = () => {
      const text = String(reader.result || '');
      setRaw(text);
      void parse(text);
    };
    reader.readAsText(file);
  }, [parse]);

  const save = useCallback(async () => {
    if (!raw.trim()) {
      toast.warning('内容为空');
      return;
    }
    setBusy('save');
    try {
      await trackApi.addEmail({ k, raw_text: raw });
      toast.success('邮件已入库');
      setOpen(false);
      setRaw('');
      setParsed(null);
      reload();
    } catch (err) {
      toast.error(`保存失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, raw, reload]);

  const importOut = useCallback(async () => {
    setBusy('import');
    try {
      const payload = await trackApi.importOutEmails(k);
      if (payload.ok !== true) throw new Error(payload.error || '导入失败');
      const n = payload.imported?.length || 0;
      toast.success(`已从 out/${payload.slug} 导入 ${n} 封邮件`, { description: payload.skipped?.length ? `跳过已存在 ${payload.skipped.length} 封` : undefined });
      reload();
    } catch (err) {
      toast.error(`导入失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, reload]);

  const remove = useCallback(async (id: number) => {
    if (!window.confirm('删除这封邮件记录？')) return;
    try {
      await trackApi.deleteEmail(id);
      reload();
    } catch (err) {
      toast.error(`删除失败: ${formatError(err)}`);
    }
  }, [reload]);

  const hasOutEmail = detail.out.exists && detail.out.files.some((f) => f.kind === 'email');

  return (
    <div className="space-y-4">
      <SectionCard
        title="往来邮件"
        description={`${detail.emails.length} 封 · direction=sent/received 自动从发件人猜测`}
        actions={
          <>
            <Button size="sm" variant="outline" onClick={() => void importOut()} disabled={busy === 'import' || !hasOutEmail} title={hasOutEmail ? `解析 out/${detail.out.slug}/email*.md 入库` : '绑定的 out 目录里没有 email*.md'}>
              {busy === 'import' ? <Loader2 className="animate-spin" /> : <Inbox />}从 out/{detail.out.slug || '…'} 导入 email.md
            </Button>
            <Button size="sm" onClick={() => setOpen(true)}><MailPlus />录入邮件</Button>
          </>
        }
      >
        {detail.emails.length === 0 ? (
          <div className="text-xs text-muted">还没有邮件记录 — 录入或从绑定的 out 目录一键导入投递草稿</div>
        ) : (
          <div className="space-y-2">
            {detail.emails.map((email) => (
              <EmailCard
                key={email.id}
                email={email}
                expanded={expandedId === email.id}
                onToggle={() => setExpandedId((prev) => (prev === email.id ? null : email.id))}
                onDelete={() => void remove(email.id)}
              />
            ))}
          </div>
        )}
      </SectionCard>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>录入邮件</DialogTitle>
            <DialogDescription>粘贴 .eml 原文 / 松散头部格式，或拖入 .eml 文件；服务端自动解析字段</DialogDescription>
          </DialogHeader>
          <div
            className={cn('rounded-lg border-2 border-dashed px-3 py-6 text-center text-xs transition-colors', dragOver ? 'border-accent bg-accent-soft text-accent' : 'border-line-strong text-muted')}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              const file = e.dataTransfer.files?.[0];
              if (file) readFile(file);
            }}
          >
            拖拽 .eml / .txt 文件到这里，或
            <button type="button" className="mx-1 text-accent hover:underline" onClick={() => fileRef.current?.click()}>选择文件</button>
            <input ref={fileRef} hidden type="file" accept=".eml,.txt,.md,text/*" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) readFile(f); }} />
          </div>
          <Textarea value={raw} onChange={(e) => setRaw(e.target.value)} placeholder={'From: hr@corp.com\nTo: me@gmail.com\nSubject: 面试邀请\nDate: 2026-01-01 10:00\n\n正文…'} className="min-h-44 font-mono text-xs" />
          {parsed && (
            <div className="rounded-lg border border-line bg-elevated/40 p-2.5 text-[11px]">
              <div className="mb-1 font-semibold text-foreground">解析预览</div>
              <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
                <div><span className="text-muted">方向：</span>{parsed.direction_guess === 'inbound' ? '收到' : parsed.direction_guess === 'outbound' ? '发出' : '未知'}</div>
                <div><span className="text-muted">时间：</span>{parsed.sent_at || '—'}</div>
                <div className="truncate"><span className="text-muted">发件：</span>{parsed.sender || '—'}</div>
                <div className="truncate"><span className="text-muted">收件：</span>{parsed.recipient || '—'}</div>
                <div className="sm:col-span-2"><span className="text-muted">主题：</span>{parsed.subject || '—'}</div>
                <div className="sm:col-span-2"><span className="text-muted">正文：</span>{(parsed.body || '').slice(0, 140) || '—'}{(parsed.body || '').length > 140 ? '…' : ''}</div>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" size="sm" onClick={() => void parse()} disabled={busy === 'parse'}>
              {busy === 'parse' ? <Loader2 className="animate-spin" /> : <Wand2 />}解析预览
            </Button>
            <Button size="sm" onClick={() => void save()} disabled={busy === 'save'}>
              {busy === 'save' ? <Loader2 className="animate-spin" /> : <FileUp />}保存入库
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
