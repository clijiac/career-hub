import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  BadgeCheck,
  BriefcaseBusiness,
  CheckCircle2,
  ChevronDown,
  ClipboardCopy,
  FileDiff,
  FileText,
  FileUp,
  Loader2,
  Eye,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import { ApiError, studioApi } from '@/lib/api';
import { useAsyncData } from '@/lib/useAsync';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { Textarea } from '@/components/ui/textarea';
import {
  FALLBACK_PROMPT_META,
  isStudioPromptKind,
  previewFailure,
  STUDIO_PROMPT_KINDS,
  type StudioFileDiff,
  type StudioGeneratedPromptPayload,
  type StudioImportPayload,
  type StudioPreviewPayload,
  type StudioPromptKind,
  type StudioPromptsPayload,
  type StudioRegisterPreview,
} from './studioTypes';
import { copyText, errorMessage, studioLinkLabel } from './studioUtils';

const IMPORT_PLACEHOLDER = '粘贴 AI 生成的 ContentBundle JSON、裸 Quiz JSON，或带 target_path 的 Markdown（支持自动剥离代码块围栏）...';

interface ImportTabProps {
  initialPrompt: string | null;
  initialDoc: string | null;
  initialJob: string | null;
  fileCandidates: string[];
  onImported: () => void;
}

function useClipboardCopy() {
  return useCallback(async (text: string, success: string) => {
    try {
      await copyText(text);
      toast.success(success);
      return true;
    } catch (error) {
      toast.error(`复制失败: ${errorMessage(error)}`);
      return false;
    }
  }, []);
}

function PromptWorkbench({ initialPrompt, initialDoc, initialJob, fileCandidates }: Omit<ImportTabProps, 'onImported'>) {
  const copy = useClipboardCopy();
  const { data: promptMeta, loading, error } = useAsyncData(
    () => studioApi.prompts().then((payload) => payload as unknown as StudioPromptsPayload),
    [],
  );
  const [selectedKind, setSelectedKind] = useState<StudioPromptKind>(isStudioPromptKind(initialPrompt) ? initialPrompt : 'interview_pack');
  const [contextDoc, setContextDoc] = useState(initialDoc || '');
  const [jobK, setJobK] = useState(initialJob || '');
  const [generated, setGenerated] = useState<StudioGeneratedPromptPayload | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const autoKeyRef = useRef('');

  useEffect(() => {
    if (isStudioPromptKind(initialPrompt)) setSelectedKind(initialPrompt);
  }, [initialPrompt]);
  useEffect(() => setContextDoc(initialDoc || ''), [initialDoc]);
  useEffect(() => setJobK(initialJob || ''), [initialJob]);

  const metaById = useMemo(() => {
    const map = new Map<string, { title: string; description: string }>();
    for (const kind of STUDIO_PROMPT_KINDS) map.set(kind, FALLBACK_PROMPT_META[kind]);
    for (const item of promptMeta?.kinds || []) map.set(item.id, { title: item.title, description: item.description });
    return map;
  }, [promptMeta]);

  const generate = useCallback(async (options: { copyAfter: boolean; openPreview: boolean }) => {
    setGenerating(true);
    try {
      const payload = await studioApi.generatePrompt({
        kind: selectedKind,
        context_doc: contextDoc.trim() || undefined,
        job_k: jobK.trim() || undefined,
      }).then((value) => value as unknown as StudioGeneratedPromptPayload);
      setGenerated(payload);
      if (options.openPreview) setPreviewOpen(true);
      if (payload.warnings?.length) toast.warning(`Prompt 已生成，但有 ${payload.warnings.length} 条上下文警告`);
      if (options.copyAfter) await copy(payload.prompt, `已复制「${payload.title}」Prompt`);
      else if (!options.openPreview) toast.success(`已生成「${payload.title}」Prompt`);
    } catch (err) {
      toast.error(`Prompt 生成失败: ${errorMessage(err)}`);
    } finally {
      setGenerating(false);
    }
  }, [selectedKind, contextDoc, jobK, copy]);

  useEffect(() => {
    if (!isStudioPromptKind(initialPrompt)) return;
    const key = `${initialPrompt}|${initialDoc || ''}|${initialJob || ''}`;
    if (autoKeyRef.current === key) return;
    autoKeyRef.current = key;
    void generate({ copyAfter: false, openPreview: true });
  }, [initialPrompt, initialDoc, initialJob, generate]);

  const selectedMeta = metaById.get(selectedKind) || FALLBACK_PROMPT_META[selectedKind];
  const previewText = generated?.kind === selectedKind ? generated.prompt : promptMeta?.prompts?.[selectedKind] || '';

  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-line bg-elevated/40 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent"><Sparkles className="h-4 w-4" /></div>
          <div className="min-w-0 flex-1">
            <CardTitle className="text-base">Prompt 模板复制条</CardTitle>
            <CardDescription>模板内嵌当前语料事实；选择后生成、预览并复制给 AI。</CardDescription>
          </div>
          {loading && <Badge variant="secondary"><Loader2 className="mr-1 h-3 w-3 animate-spin" />加载模板</Badge>}
          {contextDoc.trim() && <Badge variant="success"><FileText className="mr-1 h-3 w-3" />doc: {contextDoc.trim()}</Badge>}
          {jobK.trim() && <Badge variant="success"><BriefcaseBusiness className="mr-1 h-3 w-3" />job: {jobK.trim()}</Badge>}
        </div>
      </CardHeader>
      <CardContent className="space-y-4 p-4">
        {error && <div className="rounded-lg border border-red-500/30 bg-red-500/8 px-3 py-2 text-xs text-red-500">模板元数据加载失败：{error.message}</div>}
        <div className="flex flex-wrap gap-2" role="list" aria-label="Prompt 模板">
          {STUDIO_PROMPT_KINDS.map((kind) => {
            const meta = metaById.get(kind) || FALLBACK_PROMPT_META[kind];
            const active = kind === selectedKind;
            return (
              <button
                key={kind}
                type="button"
                onClick={() => setSelectedKind(kind)}
                className={cn(
                  'min-h-10 rounded-full border px-3.5 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35',
                  active ? 'border-accent/55 bg-accent/10 text-accent shadow-sm' : 'border-line bg-elevated text-secondary hover:border-line-strong hover:text-foreground',
                )}
                title={meta.description}
              >
                {meta.title}
              </button>
            );
          })}
        </div>
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_220px_auto_auto] lg:items-end">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-muted">context_doc（可选）</span>
            <Input list="studio-context-doc-list" value={contextDoc} onChange={(event) => setContextDoc(event.target.value)} placeholder="02-notes/01-xxx.md" className="font-mono text-xs" />
            <datalist id="studio-context-doc-list">
              {fileCandidates.map((path) => <option key={path} value={path} />)}
            </datalist>
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-muted">job_k（可选）</span>
            <Input value={jobK} onChange={(event) => setJobK(event.target.value)} placeholder="岗位 k" className="font-mono text-xs" />
          </label>
          <Button variant="outline" onClick={() => void generate({ copyAfter: false, openPreview: true })} disabled={generating}>
            {generating ? <Loader2 className="animate-spin" /> : <Eye />}预览 Prompt
          </Button>
          <Button onClick={() => void generate({ copyAfter: true, openPreview: false })} disabled={generating} className="bg-[#10b981] text-white hover:bg-[#0da271]">
            {generating ? <Loader2 className="animate-spin" /> : <ClipboardCopy />}复制 Prompt
          </Button>
        </div>
        <div className="rounded-lg border border-line bg-elevated/45 px-3 py-2 text-xs leading-6 text-secondary">
          <span className="font-medium text-foreground">{selectedMeta.title}</span> · {selectedMeta.description}
          {promptMeta?.tracks?.length ? <span className="ml-2 text-muted">当前可引用 track：{promptMeta.tracks.slice(0, 5).join('、')}{promptMeta.tracks.length > 5 ? '…' : ''}</span> : null}
        </div>
      </CardContent>

      <Sheet open={previewOpen} onOpenChange={setPreviewOpen}>
        <SheetContent className="flex w-[calc(100vw-24px)] flex-col sm:max-w-3xl 4xl:max-w-4xl">
          <SheetHeader>
            <SheetTitle>{generated?.title || selectedMeta.title} Prompt 预览</SheetTitle>
            <SheetDescription>检查上下文、输出契约与任务说明；复制后可粘贴给任意大模型。</SheetDescription>
          </SheetHeader>
          {generated?.warnings?.length ? (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs leading-6 text-amber-500">
              {generated.warnings.map((warning) => <div key={warning}>⚠ {warning}</div>)}
            </div>
          ) : null}
          {generated?.job && (
            <div className="rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-secondary">
              岗位上下文：<span className="font-medium text-foreground">{generated.job.company || '未知公司'} · {generated.job.title || '未知职位'}</span>
            </div>
          )}
          <div className="min-h-0 flex-1 overflow-auto rounded-lg border border-line bg-code p-4">
            <pre className="whitespace-pre-wrap break-words font-mono text-xs leading-6 text-secondary">{previewText || '正在生成 Prompt…'}</pre>
          </div>
          <SheetFooter className="sm:flex-row sm:justify-end">
            <Button variant="outline" onClick={() => setPreviewOpen(false)}>关闭</Button>
            <Button onClick={() => void copy(previewText, 'Prompt 已复制')} disabled={!previewText} className="bg-[#10b981] text-white hover:bg-[#0da271]"><ClipboardCopy />复制 Prompt</Button>
          </SheetFooter>
        </SheetContent>
      </Sheet>
    </Card>
  );
}

function DiffLines({ diff }: { diff: string }) {
  return (
    <div className="max-h-80 3xl:max-h-[520px] overflow-auto rounded-lg border border-line bg-code py-2 font-mono text-[11px] leading-5">
      {diff.split('\n').map((line, index) => (
        <div
          key={`${index}-${line.slice(0, 12)}`}
          className={cn(
            'whitespace-pre px-3 text-secondary',
            line.startsWith('+') && !line.startsWith('+++') && 'bg-emerald-500/8 text-emerald-500',
            line.startsWith('-') && !line.startsWith('---') && 'bg-red-500/8 text-red-500',
            line.startsWith('@@') && 'bg-accent/8 text-accent',
          )}
        >
          {line || ' '}
        </div>
      ))}
    </div>
  );
}

function DiffCard({ file }: { file: StudioFileDiff }) {
  const [open, setOpen] = useState(file.action !== 'unchanged' && Boolean(file.diff));
  const actionMeta = {
    create: { label: 'create', className: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-500' },
    update: { label: 'update', className: 'border-amber-500/35 bg-amber-500/10 text-amber-500' },
    unchanged: { label: 'unchanged', className: 'border-line bg-elevated text-muted' },
  }[file.action] || { label: file.action, className: 'border-line bg-elevated text-muted' };
  return (
    <div className="rounded-lg border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="outline" className={actionMeta.className}>{actionMeta.label}</Badge>
        <span className="min-w-0 flex-1 truncate font-mono text-xs font-medium text-foreground" title={file.path}>{file.path}</span>
        <span className="font-mono text-[11px] text-muted">{file.lines_before} → {file.lines_after} 行</span>
        <Badge variant="secondary" className="font-mono text-[10px]">{file.preview_type}</Badge>
        {file.diff && (
          <Button variant="ghost" size="sm" className="h-7 px-2 text-xs" onClick={() => setOpen((value) => !value)}>
            <ChevronDown className={cn('transition-transform', open && 'rotate-180')} />{open ? '收起 diff' : '查看 diff'}
          </Button>
        )}
      </div>
      {open && file.diff && <div className="mt-3"><DiffLines diff={file.diff} /></div>}
    </div>
  );
}

function registerRows(register: StudioRegisterPreview) {
  const rows: Array<{ path: string; detail: string }> = [];
  if (register.track) {
    rows.push({
      path: '11-interview/tracks.json',
      detail: `新增/更新 track：${register.track.slugs?.join('、') || '—'}`,
    });
    if (register.track.readme_missing_docs?.length) {
      rows.push({
        path: '11-interview/README.md',
        detail: `补充材料索引：${register.track.readme_missing_docs.join('、')}`,
      });
    }
  }
  if (register.quiz_track) {
    rows.push({
      path: '11-interview/tracks.json',
      detail: `挂载 quiz 到 ${register.quiz_track.track || '—'}：${register.quiz_track.quizzes?.join('、') || '—'}`,
    });
  }
  if (register.module_meta) {
    rows.push({
      path: 'modules.meta.json',
      detail: `合并键：${register.module_meta.keys?.join('、') || '—'}`,
    });
  }
  if (register.manifest) rows.push({ path: '03-materials/MANIFEST.md', detail: '追加资料清单条目' });
  return rows;
}

function PreviewPanel({ preview, previewing, stale }: { preview: StudioPreviewPayload | null; previewing: boolean; stale: boolean }) {
  if (!preview) {
    return (
      <div className="flex min-h-[420px] 3xl:min-h-[480px] flex-col items-center justify-center rounded-xl border border-dashed border-line-strong bg-elevated/35 p-8 text-center">
        <FileDiff className="mb-3 h-8 w-8 text-muted" />
        <div className="text-sm font-medium text-foreground">实时预检面板</div>
        <p className="mt-2 max-w-sm text-xs leading-6 text-muted">粘贴或拖入内容后，Studio 会在约 500ms 后自动解析 ContentBundle，并在这里展示校验、文件 diff 与注册表影响。</p>
      </div>
    );
  }

  const rows = registerRows(preview.register_preview || {});
  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={preview.ok ? 'success' : 'destructive'}>{preview.ok ? '校验通过' : '存在错误'}</Badge>
          {previewing && <Badge variant="secondary"><Loader2 className="mr-1 h-3 w-3 animate-spin" />预检中</Badge>}
          {stale && <Badge variant="warning">内容已变更，等待新一轮预检</Badge>}
          <span className="rounded-md bg-elevated px-2 py-1 font-mono text-xs text-accent">{preview.detected_kind}</span>
        </div>
        <p className="mt-3 text-sm leading-6 text-secondary">{preview.summary}</p>
        {preview.stats && (
          <div className="mt-3 grid grid-cols-3 gap-2 text-center sm:grid-cols-6">
            {([
              ['文件', preview.stats.files],
              ['新增', preview.stats.create],
              ['更新', preview.stats.update],
              ['未变', preview.stats.unchanged],
              ['错误', preview.stats.errors],
              ['警告', preview.stats.warnings],
            ] as const).map(([label, value]) => (
              <div key={label} className="rounded-lg bg-elevated/60 px-2 py-2">
                <div className="font-mono text-sm font-semibold text-foreground">{value}</div>
                <div className="mt-0.5 text-[10px] text-muted">{label}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      {preview.errors.length > 0 && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/8 p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-red-500"><XCircle className="h-4 w-4" />错误</div>
          <ul className="space-y-1.5 text-xs leading-5 text-red-500/95">
            {preview.errors.map((item) => <li key={item} className="break-words">• {item}</li>)}
          </ul>
        </div>
      )}
      {preview.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-amber-500"><AlertTriangle className="h-4 w-4" />警告</div>
          <ul className="space-y-1.5 text-xs leading-5 text-amber-500/95">
            {preview.warnings.map((item) => <li key={item} className="break-words">• {item}</li>)}
          </ul>
        </div>
      )}

      {rows.length > 0 && (
        <div className="rounded-xl border border-line bg-surface p-4">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground"><BadgeCheck className="h-4 w-4 text-accent" />注册表写入预览</div>
          <div className="space-y-2">
            {rows.map((row, index) => (
              <div key={`${row.path}-${index}`} className="rounded-lg bg-elevated/55 px-3 py-2">
                <div className="font-mono text-xs font-medium text-accent">{row.path}</div>
                <div className="mt-1 text-xs leading-5 text-secondary">{row.detail}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-foreground">文件变更</h3>
          <span className="font-mono text-xs text-muted">{preview.files_diff.length} file(s)</span>
        </div>
        {preview.files_diff.length ? preview.files_diff.map((file) => <DiffCard key={file.path} file={file} />) : <div className="rounded-lg border border-dashed border-line-strong p-4 text-xs text-muted">尚未解析出可写入文件。</div>}
      </div>
    </div>
  );
}

function ImportSuccessCard({ result }: { result: StudioImportPayload }) {
  return (
    <div className="rounded-xl border border-accent/35 bg-accent/8 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <CheckCircle2 className="h-5 w-5 text-accent" />
        <div className="font-semibold text-foreground">导入完成</div>
        <Badge variant="success">{result.written_files.length} 个文件</Badge>
        {result.updated_registries.length > 0 && <Badge variant="outline">{result.updated_registries.length} 个注册表</Badge>}
      </div>
      <p className="mt-2 text-xs leading-5 text-secondary">{result.check_summary?.text}</p>
      <div className="mt-3 grid gap-3 lg:grid-cols-2">
        <div>
          <div className="mb-1.5 text-xs font-medium text-muted">写入文件</div>
          <div className="max-h-28 overflow-auto rounded-lg bg-elevated/55 p-2 font-mono text-[11px] leading-5 text-secondary">
            {result.written_files.map((path) => <div key={path}>{path}</div>)}
          </div>
        </div>
        <div>
          <div className="mb-1.5 text-xs font-medium text-muted">注册表</div>
          <div className="max-h-28 overflow-auto rounded-lg bg-elevated/55 p-2 font-mono text-[11px] leading-5 text-secondary">
            {result.updated_registries.length ? result.updated_registries.map((path) => <div key={path}>{path}</div>) : <div>无注册表更新</div>}
          </div>
        </div>
      </div>
      {result.links.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {result.links.map((link, index) => (
            <Link key={`${link}-${index}`} to={link} className="inline-flex h-9 items-center justify-center gap-2 rounded-md border border-accent/40 bg-surface px-3 text-sm font-medium text-accent shadow-sm transition-colors hover:bg-accent/10" title={link}>
              {studioLinkLabel(link)}<ArrowRight className="h-4 w-4" />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export function ImportTab({ initialPrompt, initialDoc, initialJob, fileCandidates, onImported }: ImportTabProps) {
  const [raw, setRaw] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [preview, setPreview] = useState<StudioPreviewPayload | null>(null);
  const [previewedRaw, setPreviewedRaw] = useState('');
  const [previewing, setPreviewing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<StudioImportPayload | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const previewSeq = useRef(0);
  const dragDepthRef = useRef(0);

  const runPreview = useCallback(async (text: string) => {
    const value = text.trim();
    if (!value) {
      previewSeq.current += 1;
      setPreview(null);
      setPreviewedRaw('');
      setPreviewing(false);
      return;
    }
    const requestId = ++previewSeq.current;
    setPreviewing(true);
    try {
      const payload = await studioApi.preview({ raw_text: text }).then((result) => result as unknown as StudioPreviewPayload);
      if (previewSeq.current === requestId) {
        setPreview(payload);
        setPreviewedRaw(text);
      }
    } catch (error) {
      if (previewSeq.current === requestId) {
        setPreview(previewFailure(error));
        setPreviewedRaw(text);
      }
    } finally {
      if (previewSeq.current === requestId) setPreviewing(false);
    }
  }, []);

  useEffect(() => {
    if (!raw.trim()) {
      previewSeq.current += 1;
      setPreview(null);
      setPreviewedRaw('');
      setPreviewing(false);
      return undefined;
    }
    const timer = window.setTimeout(() => void runPreview(raw), 500);
    return () => window.clearTimeout(timer);
  }, [raw, runPreview]);

  useEffect(() => setImportResult(null), [raw]);

  const acceptFile = useCallback(async (file: File) => {
    if (!/\.(json|md|markdown)$/i.test(file.name)) {
      toast.error('仅支持 .json / .md / .markdown 文件');
      return;
    }
    try {
      const text = await file.text();
      setRaw(text);
      toast.success(`已载入 ${file.name}`);
    } catch (error) {
      toast.error(`文件读取失败: ${errorMessage(error)}`);
    }
  }, []);

  const importNow = async () => {
    if (!raw.trim() || !preview?.ok) return;
    setImporting(true);
    try {
      const payload = await studioApi.import({ raw_text: raw }).then((result) => result as unknown as StudioImportPayload);
      if (!payload.ok) throw new Error(payload.errors?.[0] || '导入失败');
      setImportResult(payload);
      toast.success(`已落盘 ${payload.written_files.length} 个文件`);
      onImported();
    } catch (error) {
      if (error instanceof ApiError && error.payload && typeof error.payload === 'object') {
        const payload = error.payload as StudioImportPayload;
        if (payload.errors?.length) {
          toast.error(`导入失败: ${payload.errors[0]}`);
          setImporting(false);
          return;
        }
      }
      toast.error(`导入失败: ${errorMessage(error)}`);
    } finally {
      setImporting(false);
    }
  };

  const stale = Boolean(raw.trim() && preview && previewedRaw !== raw);
  const canImport = Boolean(raw.trim() && preview?.ok && !stale && !previewing && !importing);

  return (
    <div className="space-y-5">
      <PromptWorkbench initialPrompt={initialPrompt} initialDoc={initialDoc} initialJob={initialJob} fileCandidates={fileCandidates} />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
        <Card className="overflow-hidden">
          <CardHeader className="border-b border-line bg-elevated/40 pb-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="min-w-0 flex-1">
                <CardTitle className="text-base">AI 产物输入</CardTitle>
                <CardDescription>粘贴、拖拽或选择文件；输入停止约 500ms 后自动预检。</CardDescription>
              </div>
              <Badge variant="outline" className="font-mono">{raw.length.toLocaleString()} chars</Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 p-4">
            <div
              className={cn('relative rounded-xl transition-shadow', dragActive && 'ring-2 ring-accent/60')}
              onDragEnter={(event) => {
                event.preventDefault();
                dragDepthRef.current += 1;
                setDragActive(true);
              }}
              onDragOver={(event) => event.preventDefault()}
              onDragLeave={(event) => {
                event.preventDefault();
                dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
                if (!dragDepthRef.current) setDragActive(false);
              }}
              onDrop={(event) => {
                event.preventDefault();
                dragDepthRef.current = 0;
                setDragActive(false);
                const file = event.dataTransfer.files?.[0];
                if (file) void acceptFile(file);
              }}
            >
              <Textarea
                value={raw}
                onChange={(event) => setRaw(event.target.value)}
                placeholder={IMPORT_PLACEHOLDER}
                className="min-h-[380px] 3xl:min-h-[440px] resize-y border-line bg-code/60 p-4 font-mono text-xs leading-6"
                spellCheck={false}
              />
              {dragActive && (
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center rounded-md border-2 border-dashed border-accent bg-accent/10 text-sm font-semibold text-accent">
                  松开以载入 .json / .md 文件
                </div>
              )}
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".json,.md,.markdown,application/json,text/markdown"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) void acceptFile(file);
                event.target.value = '';
              }}
            />
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" onClick={() => fileInputRef.current?.click()}><FileUp />选择文件</Button>
              <Button variant="secondary" onClick={() => void runPreview(raw)} disabled={!raw.trim() || previewing}>
                {previewing ? <Loader2 className="animate-spin" /> : <FileDiff />}立即预检
              </Button>
              <div className="min-w-0 flex-1" />
              <Button onClick={() => void importNow()} disabled={!canImport} className="bg-[#10b981] font-semibold text-white hover:bg-[#0da271]">
                {importing ? <Loader2 className="animate-spin" /> : <CheckCircle2 />}确认落盘
              </Button>
            </div>
            <div className="rounded-lg bg-elevated/50 px-3 py-2 text-xs leading-5 text-muted">
              确认落盘按钮只有在最新内容「校验通过」后可用；解析器会自动剥离最外层代码块围栏，并兼容裸 Quiz JSON 与 target_path Markdown。
            </div>
          </CardContent>
        </Card>

        <div className="min-w-0 space-y-4">
          <PreviewPanel preview={preview} previewing={previewing} stale={stale} />
          {importResult?.ok && <ImportSuccessCard result={importResult} />}
        </div>
      </div>
    </div>
  );
}
