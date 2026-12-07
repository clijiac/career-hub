import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ClipboardCopy, FileText, Globe2, Inbox, Loader2, RefreshCw, Send, Scissors } from 'lucide-react';
import { toast } from 'sonner';
import { studioApi } from '@/lib/api';
import { docPathFromRel } from '@/lib/links';
import { useAsyncData } from '@/lib/useAsync';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { MarkdownPreview } from './MarkdownPreview';
import type { StudioClipPayload, StudioInboxPayload } from './studioTypes';
import { copyText, errorMessage } from './studioUtils';

const TARGET_DIRS = ['03-materials/articles', '02-notes', '11-interview'] as const;

function ClipResultCard({ result }: { result: StudioClipPayload }) {
  return (
    <div className="rounded-xl border border-accent/35 bg-accent/8 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <FileText className="h-5 w-5 text-accent" />
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold text-foreground">{result.title || '剪藏完成'}</div>
          <div className="mt-0.5 truncate font-mono text-xs text-secondary" title={result.rel_path}>{result.rel_path}</div>
        </div>
        <Link to={docPathFromRel(result.rel_path)} className="inline-flex h-9 items-center gap-2 rounded-md border border-accent/40 bg-surface px-3 text-sm font-medium text-accent hover:bg-accent/10">
          打开文档<ArrowRight className="h-4 w-4" />
        </Link>
      </div>
      <div className="mt-4 rounded-lg border border-line bg-surface p-4">
        <div className="mb-2 flex items-center justify-between text-xs text-muted">
          <span>Markdown 预览</span>
          <span>接口返回前 1600 字符</span>
        </div>
        <MarkdownPreview markdown={result.preview_md} basePath={result.rel_path} className="max-h-[420px] overflow-auto pr-1" />
      </div>
    </div>
  );
}

function WebClipper() {
  const [url, setUrl] = useState('');
  const [arxivId, setArxivId] = useState('');
  const [html, setHtml] = useState('');
  const [slug, setSlug] = useState('');
  const [targetDir, setTargetDir] = useState<(typeof TARGET_DIRS)[number]>('03-materials/articles');
  const [clipping, setClipping] = useState(false);
  const [result, setResult] = useState<StudioClipPayload | null>(null);
  const [error, setError] = useState('');

  const canSubmit = Boolean(url.trim() || arxivId.trim() || html.trim());

  const submit = async () => {
    if (!canSubmit) {
      toast.error('请先填写 URL、arXiv ID 或粘贴 HTML');
      return;
    }
    setClipping(true);
    setError('');
    setResult(null);
    try {
      const body: Record<string, string> = { target_dir: targetDir };
      if (url.trim()) body.url = url.trim();
      if (arxivId.trim()) body.arxiv_id = arxivId.trim();
      if (html.trim()) body.html = html;
      if (slug.trim()) body.slug = slug.trim();
      const payload = await studioApi.clip(body).then((value) => value as unknown as StudioClipPayload);
      if (!payload.ok) throw new Error(payload.error || '剪藏失败');
      setResult(payload);
      toast.success(`已剪藏到 ${payload.rel_path}`);
    } catch (err) {
      const message = errorMessage(err);
      setError(message);
      toast.error(`剪藏失败: ${message}`);
    } finally {
      setClipping(false);
    }
  };

  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-line bg-elevated/40 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent"><Scissors className="h-4 w-4" /></div>
          <div className="min-w-0 flex-1">
            <CardTitle className="text-base">网页 / arXiv / 公众号剪藏</CardTitle>
            <CardDescription>抓取或粘贴正文，转成带 frontmatter 的干净 Markdown。</CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 p-4">
        <div className="grid gap-3 lg:grid-cols-2">
          <label className="block">
            <span className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-muted"><Globe2 className="h-3.5 w-3.5" />URL</span>
            <Input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://example.com/article 或 arxiv.org/abs/..." type="url" />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-muted">arXiv ID</span>
            <Input value={arxivId} onChange={(event) => setArxivId(event.target.value)} placeholder="2401.00000" className="font-mono" />
          </label>
        </div>
        <label className="block">
          <span className="mb-1.5 block text-xs font-medium text-muted">粘贴 HTML（公众号/网页源码；提供时优先于 URL）</span>
          <Textarea value={html} onChange={(event) => setHtml(event.target.value)} placeholder="<article>...</article>" className="min-h-28 font-mono text-xs leading-5" spellCheck={false} />
        </label>
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] lg:items-end">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-muted">slug（可选）</span>
            <Input value={slug} onChange={(event) => setSlug(event.target.value)} placeholder="agent-context-engineering" className="font-mono text-xs" />
          </label>
          <div>
            <span className="mb-1.5 block text-xs font-medium text-muted">target_dir</span>
            <div className="flex flex-wrap gap-2">
              {TARGET_DIRS.map((dir) => (
                <button
                  key={dir}
                  type="button"
                  onClick={() => setTargetDir(dir)}
                  className={cn(
                    'min-h-10 rounded-md border px-3 py-2 font-mono text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35',
                    targetDir === dir ? 'border-accent/55 bg-accent/10 text-accent' : 'border-line bg-elevated text-secondary hover:border-line-strong hover:text-foreground',
                  )}
                >
                  {dir}
                </button>
              ))}
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button onClick={() => void submit()} disabled={!canSubmit || clipping} className="bg-[#10b981] font-semibold text-white hover:bg-[#0da271]">
            {clipping ? <Loader2 className="animate-spin" /> : <Scissors />}{clipping ? '剪藏中…' : '开始剪藏'}
          </Button>
          <span className="text-xs text-muted">后端优先级：arXiv ID → 粘贴 HTML → URL 抓取。</span>
        </div>
        {error && <div className="rounded-lg border border-red-500/30 bg-red-500/8 px-3 py-2 text-sm text-red-500">{error}</div>}
        {result?.ok && <ClipResultCard result={result} />}
      </CardContent>
    </Card>
  );
}

function InboxPanel() {
  const { data, loading, error, reload } = useAsyncData(
    () => studioApi.inbox().then((payload) => payload as unknown as StudioInboxPayload),
    [],
  );
  const [text, setText] = useState('');
  const [adding, setAdding] = useState(false);
  const [copying, setCopying] = useState(false);

  const addItem = async () => {
    const value = text.trim();
    if (!value || adding) return;
    setAdding(true);
    try {
      await studioApi.addInbox(value);
      setText('');
      reload();
      toast.success('已加入 Inbox');
    } catch (err) {
      toast.error(`Inbox 写入失败: ${errorMessage(err)}`);
    } finally {
      setAdding(false);
    }
  };

  const copyInbox = async () => {
    const content = data?.content || '';
    if (!content.trim()) {
      toast.error('Inbox 目前为空');
      return;
    }
    setCopying(true);
    try {
      await copyText(`请把以下学习 Inbox 速记整理成分类清单、行动项与可导入 study-hub 的素材建议：\n\n${content}`);
      toast.success('Inbox 已复制，可粘贴给 AI 整理');
    } catch (err) {
      toast.error(`复制失败: ${errorMessage(err)}`);
    } finally {
      setCopying(false);
    }
  };

  const items = data?.items || [];
  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-line bg-elevated/40 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent"><Inbox className="h-4 w-4" /></div>
          <div className="min-w-0 flex-1">
            <CardTitle className="text-base">Inbox 速记收集箱</CardTitle>
            <CardDescription>碎片想法先收集，再复制给 AI 归类成讲义、练习或面试材料。</CardDescription>
          </div>
          <Badge variant="outline" className="font-mono">{items.length} items</Badge>
          <Button variant="ghost" size="icon" onClick={reload} aria-label="刷新 Inbox"><RefreshCw className="h-4 w-4" /></Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 p-4">
        <div className="flex gap-2">
          <Input
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.nativeEvent.isComposing) void addItem();
            }}
            placeholder="输入一条速记，Enter 追加到 05-tracking/inbox.md"
            disabled={adding}
          />
          <Button onClick={() => void addItem()} disabled={!text.trim() || adding} className="shrink-0">
            {adding ? <Loader2 className="animate-spin" /> : <Send />}追加
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => void copyInbox()} disabled={copying || !data?.content?.trim()}>
            {copying ? <Loader2 className="animate-spin" /> : <ClipboardCopy />}复制 Inbox 给 AI 整理
          </Button>
          {data?.path && <span className="font-mono text-xs text-muted">{data.path}</span>}
        </div>
        {error && <div className="rounded-lg border border-red-500/30 bg-red-500/8 px-3 py-2 text-sm text-red-500">Inbox 加载失败：{error.message}</div>}
        {loading ? (
          <div className="flex min-h-28 items-center justify-center text-sm text-muted"><Loader2 className="mr-2 h-4 w-4 animate-spin text-accent" />正在读取 Inbox…</div>
        ) : items.length ? (
          <div className="max-h-72 3xl:max-h-[540px] overflow-auto rounded-lg border border-line bg-elevated/35 p-2">
            {items.slice().reverse().map((item, index) => (
              <div key={`${item}-${index}`} className="border-b border-line px-2 py-2 font-mono text-xs leading-5 text-secondary last:border-b-0">
                {item}
              </div>
            ))}
          </div>
        ) : (
          <div className="rounded-lg border border-dashed border-line-strong p-5 text-center text-sm text-muted">Inbox 还没有条目。把临时想法、链接和待整理素材先丢进来。</div>
        )}
      </CardContent>
    </Card>
  );
}

export function ClipTab() {
  return (
    <div className="grid grid-cols-1 gap-5 3xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] 3xl:items-start">
      <WebClipper />
      <InboxPanel />
    </div>
  );
}
