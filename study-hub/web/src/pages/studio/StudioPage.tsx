import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FileEdit, Import, Link2, Scissors, Sparkles } from 'lucide-react';
import { useBootstrap } from '@/lib/bootstrap';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ClipTab } from './ClipTab';
import { EditTab } from './EditTab';
import { ImportTab } from './ImportTab';
import { collectEditablePaths } from './studioUtils';

type StudioTab = 'import' | 'clip' | 'edit';

const VALID_TABS: StudioTab[] = ['import', 'clip', 'edit'];

function isStudioTab(value: string | null): value is StudioTab {
  return Boolean(value && VALID_TABS.includes(value as StudioTab));
}

function initialTabFromParams(params: URLSearchParams): StudioTab {
  const explicit = params.get('tab');
  if (isStudioTab(explicit)) return explicit;
  if (params.get('file')) return 'edit';
  return 'import';
}

export function StudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState<StudioTab>(() => initialTabFromParams(searchParams));
  const { bootstrap, reload: reloadBootstrap } = useBootstrap();
  const fileCandidates = useMemo(() => collectEditablePaths(bootstrap), [bootstrap]);

  useEffect(() => {
    const explicit = searchParams.get('tab');
    if (isStudioTab(explicit) && explicit !== activeTab) setActiveTab(explicit);
  }, [searchParams, activeTab]);

  const changeTab = (value: string) => {
    if (!isStudioTab(value)) return;
    setActiveTab(value);
    const next = new URLSearchParams(searchParams);
    next.set('tab', value);
    setSearchParams(next);
  };

  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div className="absolute inset-x-0 top-0 h-1 bg-[#10b981]/75" />
        <div className="relative z-[1] flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-3xl">
            <Badge variant="success" className="mb-3">AI STUDIO</Badge>
            <h1 className="hero-title">AI 内容工作台</h1>
            <p className="hero-subtitle">把大模型产物、网页剪藏和文档微调收束到同一个可追溯工作流：先预检，再落盘；先速记，再整理。</p>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center sm:min-w-[360px]">
            {([
              ['05', 'Prompt 模板'],
              ['03', '工作区'],
              ['v1', 'Bundle 契约'],
            ] as const).map(([value, label]) => (
              <div key={label} className="rounded-xl border border-line bg-surface/80 px-3 py-3 shadow-sm">
                <div className="font-mono text-lg font-semibold text-accent">{value}</div>
                <div className="mt-1 text-[11px] text-muted">{label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <Tabs value={activeTab} onValueChange={changeTab} className="min-w-0">
        <TabsList className="grid h-auto w-full grid-cols-3 rounded-xl border border-line bg-elevated p-1">
          <TabsTrigger value="import" className="h-11 gap-2 text-sm data-[state=active]:border data-[state=active]:border-line data-[state=active]:bg-surface">
            <Import className="h-4 w-4" /><span className="hidden sm:inline">AI 产物一键导入</span><span className="sm:hidden">导入</span>
          </TabsTrigger>
          <TabsTrigger value="clip" className="h-11 gap-2 text-sm data-[state=active]:border data-[state=active]:border-line data-[state=active]:bg-surface">
            <Scissors className="h-4 w-4" /><span className="hidden sm:inline">链接剪藏与速记</span><span className="sm:hidden">剪藏</span>
          </TabsTrigger>
          <TabsTrigger value="edit" className="h-11 gap-2 text-sm data-[state=active]:border data-[state=active]:border-line data-[state=active]:bg-surface">
            <FileEdit className="h-4 w-4" /><span className="hidden sm:inline">文档快速微调</span><span className="sm:hidden">微调</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="import" forceMount className="mt-5 focus-visible:ring-0 data-[state=inactive]:hidden">
          <ImportTab
            initialPrompt={searchParams.get('prompt')}
            initialDoc={searchParams.get('doc')}
            initialJob={searchParams.get('job')}
            fileCandidates={fileCandidates}
            onImported={reloadBootstrap}
          />
        </TabsContent>
        <TabsContent value="clip" forceMount className="mt-5 focus-visible:ring-0 data-[state=inactive]:hidden">
          <ClipTab />
        </TabsContent>
        <TabsContent value="edit" forceMount className="mt-5 focus-visible:ring-0 data-[state=inactive]:hidden">
          <EditTab initialFile={searchParams.get('file')} fileCandidates={fileCandidates} />
        </TabsContent>
      </Tabs>

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface px-4 py-3 text-xs text-muted">
        <Sparkles className="h-3.5 w-3.5 text-accent" />
        <span>URL 参数支持：</span>
        <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-secondary">?tab=import|clip|edit</code>
        <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-secondary">?prompt=quiz_only&amp;doc=02-notes/x.md&amp;job=k</code>
        <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-secondary">?file=02-notes/x.md</code>
        <Link2 className="ml-auto h-3.5 w-3.5 text-accent" />
      </div>
    </div>
  );
}

export default StudioPage;
