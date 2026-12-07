import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, BookOpenCheck, Check, Copy, ExternalLink, FileEdit, ListChecks, ListTree, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { learnApi, type DocSibling, type DocSubTopic, type LearnDocPayload, type NotesPhase, type QuizSummary } from '@/lib/api';
import { routeForInternalHref } from '@/lib/links';
import { renderPeleBlocks } from '@/lib/pele';
import { readCheckboxState, useProgress, useQuizRecords, writeCheckboxState } from '@/lib/storage';
import { useAsyncData } from '@/lib/useAsync';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';

function useDocPath() {
  const params = useParams();
  const splat = params['*'] || '';
  return decodeURIComponent(splat).replace(/^\/+|\/+$/g, '');
}

function injectCopyButtons(root: HTMLElement) {
  root.querySelectorAll('pre').forEach((pre) => {
    if (pre.classList.contains('mermaid') || pre.closest('.code-copy-wrap')) return;
    const wrap = document.createElement('div');
    wrap.className = 'code-copy-wrap';
    pre.parentNode?.insertBefore(wrap, pre);
    wrap.appendChild(pre);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'code-copy-btn';
    button.innerHTML = '复制';
    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(pre.innerText.replace(/\n$/, ''));
        button.textContent = '已复制';
        window.setTimeout(() => { button.textContent = '复制'; }, 1300);
      } catch {
        toast.error('复制失败，请手动选择代码');
      }
    });
    wrap.appendChild(button);
  });
}

function updateSectionBadges(root: HTMLElement) {
  root.querySelectorAll('.cb-section-badge').forEach((el) => el.remove());
  const headings = [...root.querySelectorAll<HTMLElement>('h2, h3')];
  for (const heading of headings) {
    let total = 0;
    let done = 0;
    let node = heading.nextElementSibling;
    while (node && !/^H[23]$/.test(node.tagName)) {
      node.querySelectorAll<HTMLInputElement>('input.task-cb').forEach((input) => {
        total += 1;
        if (input.checked) done += 1;
      });
      if (node.matches('li, tr') && node.querySelector('input.task-cb')) {
        // task rows are normally nested below headings; no-op guard retained for malformed HTML
      }
      node = node.nextElementSibling;
    }
    if (!total) continue;
    const badge = document.createElement('span');
    badge.className = `cb-section-badge${done === total ? ' done' : ''}`;
    badge.textContent = `${done}/${total}`;
    heading.appendChild(badge);
  }
}

function bindCheckboxes(root: HTMLElement, pageKey: string) {
  const inputs = [...root.querySelectorAll<HTMLInputElement>('input.task-cb[data-cb-id]')];
  if (!inputs.length) return;
  const ids = inputs.map((input) => input.dataset.cbId || '');
  const initial = readCheckboxState(pageKey, ids);
  const checked = { ...initial.checked };
  inputs.forEach((input) => {
    const id = input.dataset.cbId || '';
    input.checked = Boolean(checked[id]);
    input.addEventListener('change', () => {
      if (input.checked) checked[id] = true;
      else delete checked[id];
      writeCheckboxState(pageKey, checked);
      updateSectionBadges(root);
    });
  });
  updateSectionBadges(root);
}

function SiblingTree({ payload }: { payload: LearnDocPayload }) {
  const siblings = payload.siblings;
  if (!siblings.length) return null;
  if ('modules' in siblings[0]) {
    return (
      <div className="doc-side-section">
        <div className="doc-side-title"><ListTree />讲义目录</div>
        {(siblings as NotesPhase[]).map((phase) => (
          <div key={phase.id} className="mb-3">
            <div className="mb-1 flex items-center gap-2 text-xs font-semibold text-muted"><span className="phase-color-dot" style={{ background: phase.color }} />{phase.id} · {phase.name}</div>
            {phase.modules.filter((mod) => mod.url).map((mod) => (
              <Link key={mod.n} to={mod.url!} className={cn('doc-side-link', mod.current && 'current')} title={mod.title}>
                <span className="mono text-[10px] text-muted">M{mod.n}</span><span className="truncate">{mod.title}</span>
              </Link>
            ))}
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="doc-side-section">
      <div className="doc-side-title"><ListTree />同目录</div>
      {(siblings as DocSibling[]).map((item) => (
        <Link key={item.rel} to={item.url} className={cn('doc-side-link', item.current && 'current')} title={item.title}>{item.title}</Link>
      ))}
    </div>
  );
}

function DocQuizStrip({ quizzes, subTopic }: { quizzes: QuizSummary[]; subTopic?: DocSubTopic | null }) {
  const records = useQuizRecords(quizzes.map((quiz) => quiz.id));
  return (
    <div className="doc-quiz-strip">
      <span className="doc-quiz-label"><ListChecks className="h-3.5 w-3.5" />本页自测</span>
      {quizzes.map((quiz) => {
        const rec = records[quiz.id];
        return (
          <Link key={quiz.id} to={`/quiz/${quiz.id}.html`} className="doc-quiz-chip" title={`${quiz.count} 题 · 80% 通过`}>
            {quiz.module || quiz.id}
            <span className={cn('doc-quiz-score', rec?.passed && 'passed')}>{rec?.at ? `${Math.round(rec.best)}%` : `${quiz.count}题`}</span>
          </Link>
        );
      })}
      {subTopic && <span className="doc-quiz-sub">小主题 · {subTopic.title}</span>}
    </div>
  );
}

function DocToc({ payload, activeSlug }: { payload: LearnDocPayload; activeSlug: string }) {
  const headings = payload.headings.filter((h) => h.level >= 2 && h.level <= 3);
  if (!headings.length) return <div className="px-2 text-xs text-muted">本文没有目录</div>;
  return (
    <nav className="toc-list" aria-label="页面目录">
      {headings.map((heading) => (
        <a key={heading.slug} href={`#${heading.slug}`} className={cn('toc-link', heading.level === 3 && 'lv3', activeSlug === heading.slug && 'active')}>
          {heading.text}
        </a>
      ))}
    </nav>
  );
}

function useScrollSpy(containerRef: React.RefObject<HTMLDivElement | null>, payload: LearnDocPayload | null) {
  const [active, setActive] = useState('');
  useEffect(() => {
    const root = containerRef.current;
    if (!root || !payload) return;
    const headings = payload.headings
      .map((h) => root.querySelector<HTMLElement>(`#${CSS.escape(h.slug)}`))
      .filter((el): el is HTMLElement => Boolean(el));
    if (!headings.length) return;
    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]) setActive(visible[0].target.id);
    }, { rootMargin: '-72px 0px -65% 0px', threshold: [0, 1] });
    headings.forEach((heading) => observer.observe(heading));
    return () => observer.disconnect();
  }, [containerRef, payload]);
  return active;
}

export default function DocView() {
  const docPath = useDocPath();
  const location = useLocation();
  const navigate = useNavigate();
  const contentRef = useRef<HTMLDivElement>(null);
  const { progress, toggleMastered, toggleRead, togglePractice } = useProgress();
  const { data, loading, error, reload } = useAsyncData<LearnDocPayload>(() => learnApi.doc(docPath), [docPath]);
  const activeSlug = useScrollSpy(contentRef, data);

  useEffect(() => {
    const root = contentRef.current;
    if (!root || !data) return;
    injectCopyButtons(root);
    bindCheckboxes(root, data.page_key);
    renderPeleBlocks(root).catch((err) => toast.error(`图表渲染失败: ${err instanceof Error ? err.message : String(err)}`));
  }, [data]);

  const onContentClick = (event: React.MouseEvent<HTMLDivElement>) => {
    const anchor = (event.target as HTMLElement).closest('a');
    if (!anchor || event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const href = anchor.getAttribute('href');
    if (!href) return;
    if (href.startsWith('#')) return;
    const route = routeForInternalHref(href);
    if (route) {
      event.preventDefault();
      navigate(route);
    } else if (anchor.hostname === window.location.hostname) {
      event.preventDefault();
      window.open(anchor.href, '_blank', 'noopener,noreferrer');
    }
  };

  const noteToggle = data?.toggles?.type === 'note' ? data.toggles : null;
  const practiceToggle = data?.toggles?.type === 'practice' ? data.toggles : null;
  const isRead = noteToggle ? progress.read.includes(noteToggle.mod) : false;
  const isMastered = noteToggle ? progress.mastered.includes(noteToggle.mod) : false;
  const practiceDone = practiceToggle ? progress.practice.includes(practiceToggle.slug) : false;

  const contentClass = useMemo(() => cn('doc-content prose-doc', data?.section && `section-${data.section}`), [data?.section]);

  if (loading) return <LoadingBlock label="正在渲染文档…" />;
  if (error) return <ErrorBlock error={error} retry={reload} />;
  if (!data) return null;

  return (
    <div className="doc-layout">
      <aside className="doc-left-rail"><SiblingTree payload={data} /></aside>
      <article className="doc-center">
        <div className="doc-toolbar">
          <div className="min-w-0 flex-1">
            <div className="mb-1 flex flex-wrap items-center gap-1 text-xs text-muted">
              {data.crumbs.map((crumb, index) => (
                <span key={`${crumb.label}-${index}`} className="flex items-center gap-1">
                  {index > 0 && <span>/</span>}
                  {crumb.url ? <Link className="table-link" to={crumb.url}>{crumb.label}</Link> : <span>{crumb.label}</span>}
                </span>
              ))}
            </div>
            <h1 className="doc-page-title">{data.title}</h1>
          </div>
          <div className="doc-actions">
            {noteToggle?.countable && (
              <>
                <Button variant={isRead ? 'secondary' : 'outline'} size="sm" onClick={() => toggleRead(noteToggle.mod)}><BookOpenCheck />{isRead ? '已读' : '标记已读'}</Button>
                <Button variant={isMastered ? 'default' : 'outline'} size="sm" onClick={() => toggleMastered(noteToggle.mod)}><Check />{isMastered ? '已掌握' : '标记掌握'}</Button>
              </>
            )}
            {practiceToggle && (
              <Button variant={practiceDone ? 'default' : 'outline'} size="sm" onClick={() => togglePractice(practiceToggle.slug)}><Check />{practiceDone ? '练习已完成' : '标记练习完成'}</Button>
            )}
            <Link to={`/studio?tab=edit&file=${encodeURIComponent(data.rel)}`} className={buttonVariants({ variant: 'secondary', size: 'sm' })}><FileEdit />快速编辑</Link>
            <Link to={`/studio?prompt=quiz_only&doc=${encodeURIComponent(data.rel)}`} className={buttonVariants({ size: 'sm' })}><Sparkles />让 AI 出自测</Link>
            <a href={data.raw_url} target="_blank" rel="noreferrer" className={buttonVariants({ variant: 'ghost', size: 'sm' })}><ExternalLink />源文件</a>
          </div>
        </div>
        {data.quizzes && data.quizzes.length > 0 && <DocQuizStrip quizzes={data.quizzes} subTopic={data.sub_topic} />}
        <div ref={contentRef} className={contentClass} onClick={onContentClick} dangerouslySetInnerHTML={{ __html: data.html }} key={`${data.page_key}-${location.key}`} />
        <footer className="doc-prevnext">
          {data.prev ? <Link to={data.prev.url} className="doc-prevnext-link"><ArrowLeft /><span><small>上一篇</small>{data.prev.title}</span></Link> : <span />}
          {data.next ? <Link to={data.next.url} className="doc-prevnext-link next"><span><small>下一篇</small>{data.next.title}</span><ArrowRight /></Link> : <span />}
        </footer>
      </article>
      <aside className="doc-toc-rail">
        <div className="toc-panel">
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-muted"><Copy className="h-3.5 w-3.5" />本页目录</div>
          <DocToc payload={data} activeSlug={activeSlug} />
        </div>
      </aside>
    </div>
  );
}
