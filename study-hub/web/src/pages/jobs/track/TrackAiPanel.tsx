import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, ClipboardCopy, Eye, Loader2, RotateCcw, Square, Zap } from 'lucide-react';
import { toast } from 'sonner';
import { trackApi, type TrackAiEngine, type TrackAiRun } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { copyText, formatError } from '../utils';
import { fmtShort, runStatusMeta, selectClass } from './common';

interface TrackAiPanelProps {
  k: string;
  taskKind: string;
  title: string;
  description?: string;
  engines: TrackAiEngine[];
  runs: TrackAiRun[];
  onImported?: (result?: Record<string, unknown>) => void;
}

function parseSteps(raw?: string): string[] {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.map((item) => String(item)) : [];
  } catch {
    return [];
  }
}

export function TrackAiPanel({ k, taskKind, title, description, engines, runs, onImported }: TrackAiPanelProps) {
  const devin = engines.find((engine) => engine.id === 'devin');
  const compat = engines.find((engine) => engine.id === 'openai_compat');
  const models = devin?.models || [];
  const [model, setModel] = useState('');
  const [customFocus, setCustomFocus] = useState('');
  const [busy, setBusy] = useState('');
  const [activeRun, setActiveRun] = useState<TrackAiRun | null>(null);
  const [pasteOpen, setPasteOpen] = useState(false);
  const [pasteText, setPasteText] = useState('');
  const [rawOpen, setRawOpen] = useState<Record<string, boolean>>({});
  const importedRef = useRef<string>('');

  useEffect(() => {
    if (!model) setModel(devin?.default_model || 'swe-2-1-high');
  }, [devin?.default_model, model]);

  const kindRuns = useMemo(() => runs.filter((run) => run.task_kind === taskKind).slice(0, 8), [runs, taskKind]);

  const startRun = useCallback(async () => {
    setBusy('run');
    try {
      const payload = await trackApi.aiRun({ k, kind: taskKind, engine: 'devin', model, custom_focus: customFocus });
      if (!payload.run) throw new Error(payload.error || '启动失败');
      setActiveRun(payload.run);
      importedRef.current = '';
      if (payload.run.status === 'error') {
        toast.error(`运行启动失败: ${payload.run.error || payload.error || '未知错误'}`);
      } else {
        toast.success('Devin 任务已启动', { description: '后台轮询中，完成后自动回写导入' });
      }
    } catch (err) {
      toast.error(`启动失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, taskKind, model, customFocus]);

  const stopRun = useCallback(async () => {
    if (!activeRun) return;
    setBusy('stop');
    try {
      const payload = await trackApi.stopAiRun(activeRun.id);
      if (payload.run) setActiveRun(payload.run);
      toast.success('已请求停止');
    } catch (err) {
      toast.error(`停止失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [activeRun]);

  const copyPrompt = useCallback(async () => {
    setBusy('copy');
    try {
      const payload = await trackApi.aiPrompt(k, taskKind, customFocus);
      if (!payload.ok || !payload.prompt) throw new Error(payload.error || 'Prompt 生成失败');
      await copyText(payload.prompt);
      toast.success('Prompt 已复制', { description: `共 ${payload.prompt.length} 字 · 贴到任意 agent 会话` });
    } catch (err) {
      toast.error(`Prompt 生成失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, taskKind, customFocus]);

  const importPaste = useCallback(async () => {
    if (!pasteText.trim()) {
      toast.warning('先粘贴 AI 输出');
      return;
    }
    setBusy('import');
    try {
      const payload = await trackApi.importAiOutput({ k, kind: taskKind, raw_text: pasteText });
      if (payload.ok !== true) throw new Error(String(payload.error || '导入失败'));
      toast.success('输出已导入');
      setPasteText('');
      setPasteOpen(false);
      onImported?.(payload);
    } catch (err) {
      toast.error(`导入失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [k, taskKind, pasteText, onImported]);

  const retryImport = useCallback(async (run: TrackAiRun) => {
    setBusy(`retry-${run.id}`);
    try {
      const payload = await trackApi.importAiOutput({ id: run.id });
      if (payload.ok !== true) throw new Error(String(payload.error || '重导入失败'));
      toast.success('已重新导入');
      onImported?.(payload);
    } catch (err) {
      toast.error(`重导入失败: ${formatError(err)}`);
    } finally {
      setBusy('');
    }
  }, [onImported]);

  useEffect(() => {
    const status = activeRun?.status;
    if (!activeRun || (status !== 'running' && status !== 'importing')) return;
    const timer = window.setInterval(async () => {
      try {
        const payload = await trackApi.getAiRun(activeRun.id);
        if (!payload.run) return;
        setActiveRun(payload.run);
        const st = payload.run.status;
        if (st === 'imported' && importedRef.current !== payload.run.id) {
          importedRef.current = payload.run.id;
          toast.success('AI 输出已自动回写导入');
          onImported?.(payload.import);
        } else if (st === 'error') {
          toast.error(`运行出错: ${payload.run.error || '未知错误'}`);
        } else if (st === 'stopped') {
          toast.warning('运行已停止');
        }
      } catch {
        /* 单轮轮询失败忽略 */
      }
    }, 2500);
    return () => window.clearInterval(timer);
  }, [activeRun, onImported]);

  const runMeta = activeRun ? runStatusMeta(activeRun.status) : null;
  const steps = parseSteps(activeRun?.recent_steps);

  return (
    <section className="rounded-xl border border-line bg-surface">
      <div className="border-b border-line px-4 py-2.5">
        <div className="text-xs font-semibold text-foreground">{title}</div>
        {description ? <div className="mt-0.5 text-[11px] text-muted">{description}</div> : null}
      </div>
      <div className="space-y-3 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <select value={model} className={selectClass} onChange={(event) => setModel(event.target.value)} title="Devin 模型">
            {models.length === 0 && <option value={model}>{model || 'swe-2-1-high'}</option>}
            {models.map((m) => (
              <option key={m.id} value={m.id}>{m.name || m.id}{m.variantLabel ? ` · ${m.variantLabel}` : ''}{m.costTier ? ` (${m.costTier})` : ''}</option>
            ))}
          </select>
          <Input
            value={customFocus}
            onChange={(event) => setCustomFocus(event.target.value)}
            placeholder="自定义关注点（可选，写进 Prompt）"
            className="h-8 min-w-52 flex-1 text-xs"
          />
        </div>

        <div className="grid gap-2 lg:grid-cols-2">
          <div className="rounded-lg border border-line bg-elevated/40 p-3">
            <div className="mb-2 text-[11px] font-semibold text-foreground">Track A · Devin 直跑</div>
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" onClick={() => void startRun()} disabled={busy === 'run' || !devin?.online} title={devin?.online ? 'localagent 异步执行，完成后自动导入' : devin?.error || 'Devin localagent 不在线'}>
                {busy === 'run' ? <Loader2 className="animate-spin" /> : <Zap />}⚡ Devin 一键运行
              </Button>
              {activeRun && (activeRun.status === 'running' || activeRun.status === 'importing') && (
                <Button size="sm" variant="outline" onClick={() => void stopRun()} disabled={busy === 'stop'}><Square />停止</Button>
              )}
              {!devin?.online && <span className="text-[11px] text-muted">localagent 离线，请走 Track B 手动轨</span>}
            </div>
            {activeRun && runMeta && (
              <div className="mt-2.5 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <Badge variant="outline" className={cn('px-1.5 py-0 text-[10px]', runMeta.cls)}>
                    {(activeRun.status === 'running' || activeRun.status === 'importing') && <Loader2 className="mr-1 h-2.5 w-2.5 animate-spin" />}
                    {runMeta.label}
                  </Badge>
                  <span className="font-mono text-muted">{activeRun.id}</span>
                  {activeRun.model && <span className="text-muted">{activeRun.model}</span>}
                  {activeRun.error && <span className="text-red-500">{activeRun.error}</span>}
                </div>
                {steps.length > 0 && (
                  <div className="max-h-28 overflow-y-auto rounded-md border border-line bg-code px-2 py-1.5 font-mono text-[10px] leading-5 text-secondary">
                    {steps.slice(-8).map((step, index) => <div key={index} className="truncate">· {step}</div>)}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-line bg-elevated/40 p-3">
            <div className="mb-2 text-[11px] font-semibold text-foreground">Track B · 手动粘贴轨</div>
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="outline" onClick={() => void copyPrompt()} disabled={busy === 'copy'}>
                {busy === 'copy' ? <Loader2 className="animate-spin" /> : <ClipboardCopy />}📋 复制 Prompt
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setPasteOpen((v) => !v)}>
                {pasteOpen ? <ChevronDown /> : <ChevronRight />}粘贴输出导入
              </Button>
              {compat?.online && <span className="text-[11px] text-muted">OpenAI 兼容接口已配置</span>}
            </div>
            {pasteOpen && (
              <div className="mt-2.5 space-y-2">
                <Textarea
                  value={pasteText}
                  onChange={(event) => setPasteText(event.target.value)}
                  placeholder="粘贴 AI 返回的完整 JSON 输出（可带 ```json 围栏）…"
                  className="min-h-28 font-mono text-xs"
                />
                <Button size="sm" onClick={() => void importPaste()} disabled={busy === 'import'}>
                  {busy === 'import' ? <Loader2 className="animate-spin" /> : null}导入输出
                </Button>
              </div>
            )}
          </div>
        </div>

        {kindRuns.length > 0 && (
          <div className="rounded-lg border border-line bg-elevated/30">
            <div className="border-b border-line px-3 py-1.5 text-[11px] font-semibold text-muted">最近运行</div>
            <div className="divide-y divide-line">
              {kindRuns.map((run) => {
                const meta = runStatusMeta(run.status);
                const open = rawOpen[run.id] === true;
                return (
                  <div key={run.id} className="px-3 py-1.5">
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <Badge variant="outline" className={cn('px-1.5 py-0 text-[10px]', meta.cls)}>{meta.label}</Badge>
                      <span className="text-secondary">{run.model || run.engine}</span>
                      <span className="font-mono text-muted">{fmtShort(run.started_at)}</span>
                      {run.error && <span className="max-w-64 truncate text-red-500" title={run.error}>{run.error}</span>}
                      <span className="ml-auto flex items-center gap-1">
                        {run.raw_output && (
                          <button type="button" className="inline-flex items-center gap-0.5 text-accent hover:underline" onClick={() => setRawOpen((prev) => ({ ...prev, [run.id]: !open }))}>
                            <Eye className="h-3 w-3" />{open ? '收起' : '输出'}
                          </button>
                        )}
                        {(run.status === 'finished' || run.status === 'imported' || run.status === 'stopped' || run.status === 'error') && run.raw_output && (
                          <button
                            type="button"
                            className="inline-flex items-center gap-0.5 text-accent hover:underline disabled:opacity-50"
                            disabled={busy === `retry-${run.id}`}
                            onClick={() => void retryImport(run)}
                            title="用已保存的 raw_output 重跑导入"
                          >
                            {busy === `retry-${run.id}` ? <Loader2 className="h-3 w-3 animate-spin" /> : <RotateCcw className="h-3 w-3" />}重导入
                          </button>
                        )}
                      </span>
                    </div>
                    {open && (
                      <pre className="mt-1.5 max-h-56 overflow-auto rounded-md border border-line bg-code p-2 font-mono text-[10px] leading-5 text-secondary">{run.raw_output}</pre>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
