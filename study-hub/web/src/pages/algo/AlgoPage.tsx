import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import CodeMirror from '@uiw/react-codemirror';
import { python } from '@codemirror/lang-python';
import { javascript } from '@codemirror/lang-javascript';
import { oneDark } from '@codemirror/theme-one-dark';
import { EditorView, keymap } from '@codemirror/view';
import { Prec } from '@codemirror/state';
import {
  Check,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Flame,
  Loader2,
  RotateCcw,
  Search,
  X,
} from 'lucide-react';
import { algoApi, type AlgoProblemDetail, type AlgoRunResult } from '@/lib/api';
import {
  getAlgoCode,
  getAlgoDone,
  markAlgoDone,
  resetAlgoCode,
  setAlgoCode,
  STORAGE_EVENT,
  useThemeMode,
  type AlgoDoneMap,
} from '@/lib/storage';
import { useAsyncData } from '@/lib/useAsync';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';
import { renderStatementMarkdown } from '@/pages/algo/markdown';

const LANG_LABEL: Record<string, string> = { python: 'Python', javascript: 'JavaScript', typescript: 'TypeScript' };

const DIFF_META: Record<string, { label: string; className: string }> = {
  E: { label: '易', className: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-500' },
  M: { label: '中', className: 'border-amber-500/35 bg-amber-500/10 text-amber-500' },
  H: { label: '难', className: 'border-red-500/35 bg-red-500/10 text-red-500' },
};

function difficultyMeta(difficulty: string) {
  return DIFF_META[difficulty] || { label: difficulty || '?', className: 'border-line-strong bg-elevated text-muted' };
}

/** Reactive view of the legacy `algo.done` localStorage map (raw, unprefixed key). */
function useAlgoDoneMap(): AlgoDoneMap {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const bump = () => setRevision((v) => v + 1);
    const onStorage = (event: StorageEvent) => {
      if (!event.key || event.key === 'algo.done') bump();
    };
    window.addEventListener(STORAGE_EVENT, bump as EventListener);
    window.addEventListener('storage', onStorage);
    return () => {
      window.removeEventListener(STORAGE_EVENT, bump as EventListener);
      window.removeEventListener('storage', onStorage);
    };
  }, []);
  return useMemo(() => getAlgoDone(), [revision]);
}

export default function AlgoPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { data, loading, error, reload } = useAsyncData(() => algoApi.problems(), []);
  const problems = useMemo(() => data?.problems || [], [data]);
  const doneMap = useAlgoDoneMap();
  const { mode } = useThemeMode();

  const [query, setQuery] = useState('');
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [detail, setDetail] = useState<AlgoProblemDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<Error | null>(null);
  const [lang, setLang] = useState('python');
  const [code, setCode] = useState('');
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<AlgoRunResult | null>(null);
  const [runError, setRunError] = useState<string | null>(null);

  /* ---------- selection: the ?p= query param is the source of truth ---------- */

  const paramId = searchParams.get('p');
  const selectedId = useMemo(() => {
    if (paramId && problems.some((p) => p.id === paramId)) return paramId;
    return problems[0]?.id ?? null;
  }, [paramId, problems]);

  useEffect(() => {
    if (selectedId && paramId !== selectedId) setSearchParams({ p: selectedId }, { replace: true });
  }, [selectedId, paramId, setSearchParams]);

  const selectProblem = useCallback(
    (id: string) => {
      setSearchParams({ p: id }, { replace: true });
    },
    [setSearchParams],
  );

  /* ---------- problem detail ---------- */

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);
    setResult(null);
    setRunError(null);
    algoApi
      .problem(selectedId)
      .then((payload) => {
        if (!cancelled) setDetail(payload);
      })
      .catch((err) => {
        if (!cancelled) {
          setDetail(null);
          setDetailError(err instanceof Error ? err : new Error(String(err)));
        }
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const starters = useMemo(() => detail?.starters || {}, [detail]);
  const starterLangs = useMemo(() => Object.keys(starters), [starters]);

  // Adopt the detail's language set: keep the current language when available,
  // otherwise fall back to the first starter (mirrors legacy ui/algo.html).
  useEffect(() => {
    if (!detail || !selectedId) return;
    const next = starters[lang] ? lang : starterLangs[0] || 'python';
    if (next !== lang) setLang(next);
    setCode(getAlgoCode(selectedId, next) ?? starters[next] ?? '');
    // Runs once per problem detail load; manual language switching is handled separately.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [detail, selectedId]);

  const switchLang = useCallback(
    (next: string) => {
      if (!selectedId || next === lang) return;
      setLang(next);
      setCode(getAlgoCode(selectedId, next) ?? starters[next] ?? '');
    },
    [selectedId, lang, starters],
  );

  const handleCodeChange = useCallback(
    (value: string) => {
      setCode(value);
      if (selectedId) setAlgoCode(selectedId, lang, value);
    },
    [selectedId, lang],
  );

  const resetCode = useCallback(() => {
    if (!selectedId) return;
    resetAlgoCode(selectedId, lang);
    setCode(starters[lang] ?? '');
  }, [selectedId, lang, starters]);

  /* ---------- judge run ---------- */

  const run = useCallback(async () => {
    if (!selectedId || running) return;
    setRunning(true);
    setRunError(null);
    try {
      const payload = await algoApi.run({ id: selectedId, lang, code });
      setResult(payload);
      if (payload.ok) markAlgoDone(selectedId);
    } catch (err) {
      setResult(null);
      setRunError(err instanceof Error ? err.message : String(err));
    } finally {
      setRunning(false);
    }
  }, [selectedId, running, lang, code]);

  const runRef = useRef(run);
  runRef.current = run;

  const editorExtensions = useMemo(() => {
    const langExtension = lang === 'python' ? python() : javascript({ typescript: lang === 'typescript' });
    const runKeys = Prec.high(
      keymap.of([
        {
          key: 'Mod-Enter',
          run: () => {
            runRef.current();
            return true;
          },
        },
      ]),
    );
    return [langExtension, runKeys, EditorView.lineWrapping];
  }, [lang]);

  /* ---------- filtered / grouped problem list ---------- */

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return problems;
    return problems.filter(
      (p) =>
        p.title.toLowerCase().includes(q) ||
        String(p.lc).toLowerCase().includes(q) ||
        p.chapter.toLowerCase().includes(q),
    );
  }, [problems, query]);

  const chapters = useMemo(() => {
    const map = new Map<string, typeof filtered>();
    for (const p of filtered) {
      const list = map.get(p.chapter);
      if (list) list.push(p);
      else map.set(p.chapter, [p]);
    }
    return [...map.entries()];
  }, [filtered]);

  const searching = query.trim().length > 0;
  const toggleChapter = (chapter: string) => setCollapsed((prev) => ({ ...prev, [chapter]: !prev[chapter] }));

  /* ---------- run result summary ---------- */

  const testCases = result?.results || [];
  const passedCount = testCases.filter((t) => t.ok).length;
  const hasStdout = Boolean(result?.stdout);

  /* ---------- render ---------- */

  if (loading) return <LoadingBlock label="正在加载题目列表…" className="min-h-[60vh]" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;

  const listPane = (
    <aside className="hidden min-h-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-sm lg:flex">
      <div className="border-b border-line p-2.5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <Input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索题目 / LC 编号 / 章节…"
            className="h-8 pl-8 pr-7 text-xs"
            aria-label="搜索题目"
          />
          {query && (
            <button
              type="button"
              className="absolute right-1.5 top-1/2 flex h-5 w-5 -translate-y-1/2 items-center justify-center rounded text-muted hover:bg-elevated hover:text-foreground"
              onClick={() => setQuery('')}
              aria-label="清除搜索"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="p-1.5 pr-3">
          {chapters.length === 0 && <div className="px-3 py-8 text-center text-xs text-muted">没有匹配的题目</div>}
          {chapters.map(([chapter, list]) => {
            const isCollapsed = !searching && collapsed[chapter];
            const doneCount = list.filter((p) => doneMap[p.id]).length;
            return (
              <div key={chapter} className="mb-1">
                <button
                  type="button"
                  onClick={() => toggleChapter(chapter)}
                  className="flex w-full items-center gap-1.5 rounded-md px-2 py-1.5 text-left text-[11px] font-bold uppercase tracking-wider text-muted transition-colors hover:bg-elevated hover:text-secondary"
                >
                  {isCollapsed ? <ChevronRight className="h-3 w-3 shrink-0" /> : <ChevronDown className="h-3 w-3 shrink-0" />}
                  <span className="min-w-0 flex-1 truncate">{chapter}</span>
                  <span className="mono shrink-0 font-normal text-muted/70">
                    {doneCount}/{list.length}
                  </span>
                </button>
                {!isCollapsed &&
                  list.map((p) => {
                    const diff = difficultyMeta(p.difficulty);
                    const active = p.id === selectedId;
                    const done = Boolean(doneMap[p.id]);
                    return (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => selectProblem(p.id)}
                        className={cn(
                          'flex w-full items-center gap-1.5 rounded-md border-l-2 border-transparent px-2 py-1.5 text-left text-[13px] transition-colors',
                          active
                            ? 'border-accent bg-accent/10 text-foreground'
                            : 'text-secondary hover:bg-elevated hover:text-foreground',
                        )}
                      >
                        {p.hot && <Flame className="h-3.5 w-3.5 shrink-0 text-amber-500" aria-label="Hot100" />}
                        <span className="min-w-0 flex-1 truncate" title={p.title}>
                          {p.title}
                        </span>
                        <span
                          className={cn(
                            'inline-flex h-4.5 shrink-0 items-center rounded-full border px-1.5 text-[10px] font-medium leading-none',
                            diff.className,
                          )}
                        >
                          {diff.label}
                        </span>
                        {done && <Check className="h-3.5 w-3.5 shrink-0 text-accent" aria-label="已完成" />}
                      </button>
                    );
                  })}
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );

  const mobilePicker = (
    <div className="lg:hidden">
      <select
        className="h-10 w-full rounded-md border border-line-strong bg-surface px-3 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35"
        value={selectedId ?? ''}
        onChange={(event) => selectProblem(event.target.value)}
        aria-label="选择题目"
      >
        {chapters.map(([chapter, list]) => (
          <optgroup key={chapter} label={chapter}>
            {list.map((p) => (
              <option key={p.id} value={p.id}>
                {p.hot ? '🔥 ' : ''}
                {p.title}
                {doneMap[p.id] ? ' ✓' : ''}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );

  const diff = detail ? difficultyMeta(detail.difficulty) : null;

  const statementPane = (
    <section className="min-h-0 overflow-hidden rounded-xl border border-line bg-surface shadow-sm lg:overflow-auto">
      {detailLoading && <LoadingBlock label="加载题面…" />}
      {!detailLoading && detailError && <ErrorBlock error={detailError} />}
      {!detailLoading && !detailError && !detail && (
        <div className="flex min-h-40 items-center justify-center p-8 text-center text-sm text-muted">← 选一道题开始</div>
      )}
      {!detailLoading && !detailError && detail && (
        <article className="p-5 3xl:p-6">
          <h2 className="mb-2 flex items-center gap-2 text-lg font-semibold leading-snug tracking-tight text-foreground">
            {detail.hot && <Flame className="h-4.5 w-4.5 shrink-0 text-amber-500" aria-label="Hot100" />}
            {detail.title}
          </h2>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <Badge variant="secondary">{detail.chapter}</Badge>
            {diff && (
              <span className={cn('inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium', diff.className)}>
                {diff.label}
              </span>
            )}
            {detail.hot && <Badge variant="warning">Hot100</Badge>}
            {detail.url && (
              <a
                href={detail.url}
                target="_blank"
                rel="noopener"
                className="inline-flex items-center gap-1 text-xs text-accent hover:underline"
              >
                LeetCode {detail.lc} <ExternalLink className="h-3 w-3" />
              </a>
            )}
            {detail.solution && (
              <a
                href={detail.solution}
                target="_blank"
                rel="noopener"
                className="inline-flex items-center gap-1 text-xs text-accent hover:underline"
              >
                随想录题解 <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
          <div className="text-sm leading-7 text-secondary 3xl:text-[0.95rem] 3xl:leading-8">
            {detail.statement ? renderStatementMarkdown(detail.statement) : <p className="text-muted">暂无题面。</p>}
          </div>
        </article>
      )}
    </section>
  );

  const editorPane = (
    <section className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
      {/* language bar */}
      <div className="flex flex-none items-center gap-1 border-b border-line px-2 py-1.5">
        {starterLangs.map((l) => (
          <button
            key={l}
            type="button"
            onClick={() => switchLang(l)}
            className={cn(
              'h-7 rounded-md border px-3 text-xs transition-colors',
              l === lang
                ? 'border-accent/50 bg-accent/10 text-accent'
                : 'border-line bg-elevated text-muted hover:border-line-strong hover:text-foreground',
            )}
          >
            {LANG_LABEL[l] || l}
          </button>
        ))}
        <div className="flex-1" />
        <Button variant="ghost" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={resetCode} disabled={!detail} title="重置为初始代码骨架">
          <RotateCcw className="h-3.5 w-3.5" />
          重置
        </Button>
      </div>

      {/* editor */}
      <div className="relative h-[380px] min-h-0 bg-code lg:h-auto lg:flex-1">
        <CodeMirror
          value={code}
          onChange={handleCodeChange}
          extensions={editorExtensions}
          theme={mode === 'dark' ? oneDark : 'light'}
          height="100%"
          className="h-full text-[0.875rem] [&_.cm-editor]:h-full [&_.cm-editor]:outline-none [&_.cm-scroller]:font-mono"
          basicSetup={{ foldGutter: false }}
        />
      </div>

      {/* action bar */}
      <div className="flex flex-none flex-wrap items-center gap-2 border-t border-line px-2.5 py-2">
        <Button onClick={run} disabled={running || !detail} className="gap-1.5 font-semibold" size="sm">
          {running && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          {running ? '判题运行中…' : '▶ 提交运行 (Ctrl+Enter)'}
        </Button>
        <div className="ml-auto flex items-center gap-2">
          {!running && result?.ok && <Badge variant="success">全部通过 ✓</Badge>}
          {!running && result && !result.ok && testCases.length > 0 && (
            <Badge variant="warning">
              {passedCount}/{testCases.length} 通过
            </Badge>
          )}
          {!running && (runError || (result && !result.ok && testCases.length === 0)) && <Badge variant="destructive">运行失败</Badge>}
        </div>
      </div>

      {/* tabbed results */}
      <div className="flex min-h-0 flex-none flex-col border-t border-line lg:max-h-[46%] 3xl:min-h-[220px]">
        <Tabs defaultValue="tests" className="flex min-h-0 flex-col">
          <div className="flex-none px-2 pt-1.5">
            <TabsList className="h-8">
              <TabsTrigger value="tests" className="h-6 px-2.5 text-xs">
                测试用例
              </TabsTrigger>
              <TabsTrigger value="stdout" className="h-6 gap-1.5 px-2.5 text-xs">
                标准输出 (stdout)
                {hasStdout && <span className="inline-block h-1.5 w-1.5 rounded-full bg-accent" aria-label="有输出" />}
              </TabsTrigger>
            </TabsList>
          </div>
          <TabsContent value="tests" className="min-h-0 overflow-auto px-3 pb-3">
            {runError && (
              <div className="mt-1 whitespace-pre-wrap rounded-lg border border-red-500/30 bg-red-500/10 p-3 font-mono text-xs leading-relaxed text-red-500">
                请求失败: {runError}
              </div>
            )}
            {!runError && !result && <div className="py-6 text-center text-xs text-muted">运行判题后，这里会显示每个测试用例的结果</div>}
            {!runError && result && (
              <div className="divide-y divide-line">
                {testCases.map((t, index) => (
                  <div key={index} className="flex items-baseline gap-2 py-1.5 text-[13px]">
                    {t.ok ? (
                      <span className="shrink-0 font-bold text-accent">✓</span>
                    ) : (
                      <span className="shrink-0 font-bold text-red-500">✗</span>
                    )}
                    <span className="text-secondary">{t.name}</span>
                    {t.hint && <span className="min-w-0 flex-1 truncate text-xs text-muted" title={t.hint}>{t.hint}</span>}
                  </div>
                ))}
                {testCases.length === 0 && !result.error && <div className="py-4 text-center text-xs text-muted">无测试用例结果</div>}
              </div>
            )}
            {!runError && result?.error && (
              <div className="mt-2 whitespace-pre-wrap rounded-lg border border-red-500/30 bg-red-500/10 p-3 font-mono text-xs leading-relaxed text-red-500">
                {result.stage ? `[${result.stage}] ` : ''}
                {result.error}
                {result.tb ? `\n\n${result.tb}` : ''}
              </div>
            )}
          </TabsContent>
          <TabsContent value="stdout" className="min-h-0 overflow-auto px-3 pb-3">
            {hasStdout ? (
              <pre className="overflow-auto rounded-lg border border-line bg-code p-3 font-mono text-xs leading-relaxed text-foreground">
                {result?.stdout}
              </pre>
            ) : (
              <div className="py-6 text-center text-xs text-muted">暂无标准输出</div>
            )}
          </TabsContent>
        </Tabs>
      </div>
    </section>
  );

  return (
    <div className="flex flex-col gap-3 p-3 lg:h-[calc(100vh-var(--shell-top))] lg:overflow-hidden 3xl:gap-4 3xl:p-4">
      {mobilePicker}
      <div className="grid flex-1 grid-cols-1 gap-3 lg:min-h-0 lg:grid-cols-[260px_minmax(300px,0.95fr)_minmax(380px,1.15fr)] lg:grid-rows-[minmax(0,1fr)] 2xl:grid-cols-[296px_minmax(360px,0.82fr)_minmax(500px,1.35fr)] 3xl:gap-4 3xl:grid-cols-[320px_minmax(420px,640px)_minmax(640px,1fr)] 4xl:grid-cols-[340px_minmax(460px,720px)_minmax(760px,1fr)]">
        {listPane}
        {statementPane}
        {editorPane}
      </div>
    </div>
  );
}
