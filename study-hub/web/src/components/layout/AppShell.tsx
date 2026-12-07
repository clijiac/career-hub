import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  BookOpen,
  Braces,
  BriefcaseBusiness,
  Check,
  ChevronDown,
  ChevronRight,
  Code2,
  Download,
  ExternalLink,
  FileText,
  GraduationCap,
  Heart,
  Home,
  LayoutGrid,
  LibraryBig,
  ListChecks,
  Moon,
  NotebookPen,
  PanelLeft,
  Plus,
  Route as RouteIcon,
  Search,
  Sparkles,
  Sun,
  TrendingUp,
  Upload,
} from 'lucide-react';
import { toast } from 'sonner';
import { Toaster } from 'sonner';
import { BootstrapProvider, useBootstrap } from '@/lib/bootstrap';
import { cn, percent } from '@/lib/utils';
import { exportProgressData, importProgressData, useFontScale, useProgress, useQuizRecords, useThemeMode } from '@/lib/storage';
import type { TopicItem, TopicSub } from '@/lib/api';
import { Button, buttonVariants } from '@/components/ui/button';
import { CommandPalette } from '@/components/layout/CommandPalette';

const toolItems = [
  { label: 'Algo IDE', path: '/algo/', icon: Code2 },
  { label: 'AI Studio', path: '/studio', icon: Sparkles },
];

const jobsNavItems = [
  { key: 'jobs', label: '岗位看板', path: '/jobs/', icon: BriefcaseBusiness },
  { key: 'fav', label: '收藏岗位', path: '/jobs/?tab=fav', icon: Heart },
  { key: 'track', label: 'JD 追踪', path: '/jobs/?tab=track', icon: NotebookPen },
  { key: 'trend', label: '趋势短板', path: '/jobs/?tab=trend', icon: TrendingUp },
  { key: 'plat', label: '平台目录', path: '/jobs/?tab=plat', icon: LayoutGrid },
];

const agentQuickLinks = [
  ['流程', '/docs/LEARNING-FLOW.html', FileText],
  ['路线', '/route', RouteIcon],
  ['讲义', '/docs/02-notes/index.html', BookOpen],
  ['练习', '/docs/04-practice/README.html', Braces],
  ['通用', '/docs/09-general/README.html', GraduationCap],
  ['英文', '/docs/10-english/README.html', FileText],
  ['自测', '/quiz', ListChecks],
  ['速查', '/docs/07-cheatsheets/README.html', FileText],
  ['追踪', '/docs/05-tracking/progress-checklist.html', FileText],
  ['资料库', '/library', LibraryBig],
] as const;

const studyQuickLinks = [
  ['自测', '/quiz', ListChecks],
  ['路线', '/route', RouteIcon],
  ['资料库', '/library', LibraryBig],
] as const;

function isPathActive(pathname: string, target: string) {
  const clean = target.replace(/\/index\.html$/, '/').replace(/\.html$/, '');
  const current = pathname.replace(/\/index\.html$/, '/').replace(/\.html$/, '');
  if (clean === '/') return current === '/';
  return current === clean || current.startsWith(clean.endsWith('/') ? clean : `${clean}/`);
}

function ThemePills() {
  const { bootstrap, theme, selectTheme } = useBootstrap();
  const navigate = useNavigate();
  const themes = bootstrap?.themes;
  const order = ['agent', 'algo', 'rn', 'interview'] as const;
  return (
    <div className="workspace-grid">
      {order.map((id) => (
        <button
          key={id}
          type="button"
          className={cn('workspace-pill', theme === id && 'active')}
          title={themes?.[id]?.name || id}
          onClick={async () => {
            await selectTheme(id);
            navigate('/');
          }}
        >
          {themes?.[id]?.short || id.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

function TopicItemRow({ item, closeMobile }: { item: TopicItem; closeMobile: () => void }) {
  const location = useLocation();
  const { progress } = useProgress();
  if (item.type === 'doc') {
    const mastered = item.n != null && progress.mastered.includes(item.n);
    return (
      <Link to={item.url} onClick={closeMobile} className={cn('tree-link', isPathActive(location.pathname, item.url) && 'current')} title={item.desc || item.title}>
        {item.badge ? <span className="tree-number">{item.badge}</span> : <FileText className="tree-ico" />}
        <span className="tree-text">{item.title}</span>
        {item.n != null && <Check className={cn('tree-tick', !mastered && 'off')} aria-label={mastered ? '已掌握' : '未掌握'} />}
      </Link>
    );
  }
  if (item.type === 'quiz') {
    return <QuizItemRow item={item} closeMobile={closeMobile} />;
  }
  return (
    <Link to={item.url} onClick={closeMobile} className={cn('nav-item', isPathActive(location.pathname, item.url) && 'active')}>
      <ExternalLink className="tree-ico" /><span className="tree-text">{item.label}</span>
    </Link>
  );
}

function QuizItemRow({ item, closeMobile }: { item: Extract<TopicItem, { type: 'quiz' }>; closeMobile: () => void }) {
  const location = useLocation();
  const records = useQuizRecords([item.id]);
  const rec = records[item.id];
  return (
    <Link to={item.url} onClick={closeMobile} className={cn('tree-link tree-quiz', isPathActive(location.pathname, item.url) && 'current')} title={`${item.title} · ${item.count} 题`}>
      <ListChecks className="tree-ico" />
      <span className="tree-text">{item.title}</span>
      <span className={cn('quiz-mini', rec?.passed && 'passed')}>{rec?.at ? `${Math.round(rec.best)}%` : `${item.count}题`}</span>
    </Link>
  );
}

function SubTopicTree({ closeMobile }: { closeMobile: () => void }) {
  const { bootstrap, theme } = useBootstrap();
  const location = useLocation();
  const subs = bootstrap?.topic_tree?.[theme] || [];
  const [closedIds, setClosedIds] = useState<Record<string, boolean>>({});

  const activeSubIds = useMemo(() => new Set(
    subs.filter((sub) => sub.items.some((it) => isPathActive(location.pathname, it.url))).map((sub) => sub.id),
  ), [subs, location.pathname]);

  // 导航后自动展开包含当前页的小主题 (不会收回用户手动展开的)
  useEffect(() => {
    if (!activeSubIds.size) return;
    setClosedIds((prev) => {
      const next = { ...prev };
      for (const id of activeSubIds) delete next[id];
      return next;
    });
  }, [activeSubIds]);

  if (!bootstrap) return <div className="px-2 py-3 text-xs text-muted">加载目录…</div>;
  const isOpen = (sub: TopicSub) => (sub.id in closedIds ? !closedIds[sub.id] : activeSubIds.size === 0 || activeSubIds.has(sub.id));

  return (
    <>
      {subs.map((sub) => {
        const open = isOpen(sub);
        return (
          <div className="tree-phase" key={sub.id} style={{ ['--phase-color' as string]: sub.color || undefined }}>
            <button type="button" className="tree-phase-title sub-head" onClick={() => setClosedIds((prev) => ({ ...prev, [sub.id]: open }))} title={sub.desc || sub.title}>
              {sub.id.length <= 3 && <span className="mono sub-id">{sub.id}</span>}
              <span className="tree-text">{sub.title}</span>
              <ChevronDown className={cn('sub-chevron', !open && 'closed')} />
            </button>
            {open && sub.items.map((item) => <TopicItemRow key={item.type === 'doc' ? item.rel : item.type === 'quiz' ? `q-${item.id}` : `l-${item.url}`} item={item} closeMobile={closeMobile} />)}
          </div>
        );
      })}
    </>
  );
}

function StudyArea({ closeMobile }: { closeMobile: () => void }) {
  const { theme } = useBootstrap();
  const location = useLocation();
  const quickLinks = theme === 'agent' ? agentQuickLinks : studyQuickLinks;
  return (
    <>
      <div className="sidebar-section">
        <div className="sidebar-section-title">大主题</div>
        <ThemePills />
      </div>
      <div className="sidebar-section">
        <div className="sidebar-section-title">快速入口</div>
        {quickLinks.map(([label, url, Icon]) => (
          <Link key={url} to={url} onClick={closeMobile} className={cn('nav-item', isPathActive(location.pathname, url) && 'active')}>
            <Icon /><span className="tree-text sidebar-label">{label}</span>
          </Link>
        ))}
      </div>
      <div className="sidebar-section">
        <div className="sidebar-section-title">小主题</div>
        <SubTopicTree closeMobile={closeMobile} />
      </div>
      <div className="sidebar-section">
        <div className="sidebar-section-title">工具</div>
        {toolItems.map(({ label, path, icon: Icon }) => (
          <Link key={path} to={path} onClick={closeMobile} className={cn('workspace-item', isPathActive(location.pathname, path) && 'active')}>
            <Icon /><span className="sidebar-label">{label}</span>
          </Link>
        ))}
      </div>
    </>
  );
}

function JobsArea({ closeMobile }: { closeMobile: () => void }) {
  const location = useLocation();
  const inJobs = location.pathname.startsWith('/jobs');
  const tab = new URLSearchParams(location.search).get('tab') || 'jobs';
  const activeKey = !inJobs ? '' : location.pathname.startsWith('/jobs/track') ? 'track' : tab;
  return (
    <>
      <div className="sidebar-section">
        <div className="sidebar-section-title">求职工作台</div>
        {jobsNavItems.map(({ key, label, path, icon: Icon }) => (
          <Link key={key} to={path} onClick={closeMobile} className={cn('nav-item', activeKey === key && 'active')}>
            <Icon /><span className="tree-text sidebar-label">{label}</span>
          </Link>
        ))}
      </div>
      <div className="sidebar-section">
        <div className="sidebar-section-title">工具</div>
        {toolItems.map(({ label, path, icon: Icon }) => (
          <Link key={path} to={path} onClick={closeMobile} className={cn('workspace-item', isPathActive(location.pathname, path) && 'active')}>
            <Icon /><span className="sidebar-label">{label}</span>
          </Link>
        ))}
      </div>
      <div className="sidebar-hint">采集 / 去重 / ◆匹配分在看板顶栏；深评指令与追踪详情在岗位卡里。</div>
    </>
  );
}

function SidebarBottom() {
  const { bootstrap } = useBootstrap();
  const { progress } = useProgress();
  const fileRef = useRef<HTMLInputElement>(null);
  const total = bootstrap?.totals.core || bootstrap?.totals.core_mods.length || 0;
  const coreMods = bootstrap?.totals.core_mods || [];
  const done = progress.mastered.filter((n) => coreMods.includes(n)).length;
  const pct = percent(done, total);

  const exportJson = () => {
    const data = exportProgressData();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'agent-learning-progress.json';
    a.click();
    URL.revokeObjectURL(url);
    toast.success('已导出进度 JSON');
  };

  return (
    <div className="sidebar-bottom">
      <div className="sidebar-bottom-inner">
        <div className="progress-summary">
          <div className="progress-line"><span>核心掌握</span><span className="mono text-accent">{done}/{total}</span></div>
          <div className="progress-track"><div className="progress-fill" style={{ width: `${pct}%` }} /></div>
          <div className="sidebar-icon-row">
            <Button size="sm" variant="secondary" className="h-7 flex-1 px-2 text-xs" onClick={exportJson}><Download />导出</Button>
            <Button size="sm" variant="secondary" className="h-7 flex-1 px-2 text-xs" onClick={() => fileRef.current?.click()}><Upload />导入</Button>
          </div>
          <input
            ref={fileRef}
            hidden
            type="file"
            accept=".json,application/json"
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = '';
              if (!file) return;
              const reader = new FileReader();
              reader.onload = () => {
                try {
                  importProgressData(JSON.parse(String(reader.result)));
                  toast.success('进度导入完成');
                } catch (err) {
                  toast.error(`导入失败: ${err instanceof Error ? err.message : String(err)}`);
                }
              };
              reader.readAsText(file);
            }}
          />
          <a className="legacy-link" href="/legacy/">legacy 静态版 ↗</a>
        </div>
      </div>
    </div>
  );
}

function Sidebar({ mobileOpen, closeMobile }: { mobileOpen: boolean; closeMobile: () => void }) {
  const location = useLocation();
  const inJobs = location.pathname.startsWith('/jobs');
  return (
    <aside className={cn('shell-sidebar', mobileOpen && 'mobile-open')} id="sidebar">
      <Link to="/" className="sidebar-brand" onClick={closeMobile}>
        <span className="brand-mark">S</span>
        <span className="sidebar-label">STUDY<span className="brand-dim">://</span>HUB</span>
      </Link>
      <div className="sidebar-scroll">
        <div className="sidebar-section">
          <div className="sidebar-section-title">入口</div>
          <div className="workspace-grid">
            <Link to="/" className={cn('workspace-pill area-pill', !inJobs && 'active')}>STUDY</Link>
            <Link to="/jobs/" className={cn('workspace-pill area-pill', inJobs && 'active')}>JOBS</Link>
          </div>
        </div>
        {inJobs ? <JobsArea closeMobile={closeMobile} /> : <StudyArea closeMobile={closeMobile} />}
      </div>
      <SidebarBottom />
    </aside>
  );
}

function breadcrumbsFor(pathname: string) {
  if (pathname === '/') return ['首页'];
  const parts = pathname.split('/').filter(Boolean).map((part) => decodeURIComponent(part));
  const labels: Record<string, string> = {
    docs: '文档', quiz: '自测', route: '学习路线', library: '资料库', algo: 'Algo IDE', jobs: 'Jobs Panel', studio: 'AI Studio',
    track: 'JD 追踪',
  };
  return parts.map((part, index) => {
    if (index === 0) return labels[part] || part;
    return labels[part] || part.replace(/\.html$/, '').replace(/\.md$/, '');
  });
}

function Topbar({ onToggleSidebar, onOpenPalette }: { onToggleSidebar: () => void; onOpenPalette: () => void }) {
  const location = useLocation();
  const theme = useThemeMode();
  const font = useFontScale();
  const crumbs = breadcrumbsFor(location.pathname);
  return (
    <header className="shell-topbar">
      <Button variant="ghost" size="icon" onClick={onToggleSidebar} aria-label="切换侧栏"><PanelLeft /></Button>
      <nav className="topbar-breadcrumbs" aria-label="面包屑">
        <Home className="h-3.5 w-3.5" />
        {crumbs.map((crumb, index) => (
          <span key={`${crumb}-${index}`} className="flex items-center gap-1">
            {index > 0 && <ChevronRight className="h-3 w-3" />}
            <span className={index === crumbs.length - 1 ? 'crumb-current' : ''}>{crumb}</span>
          </span>
        ))}
      </nav>
      <button type="button" className="command-trigger" onClick={onOpenPalette}>
        <Search className="h-3.5 w-3.5" />
        <span className="flex-1 text-left text-xs">搜索文档、标题、自测…</span>
        <span className="kbd">Ctrl</span><span className="kbd">K</span>
      </button>
      <div className="topbar-actions">
        <Link to="/studio" className={cn(buttonVariants({ size: "sm" }), "hidden h-8 gap-1.5 sm:inline-flex")}><Plus className="h-3.5 w-3.5" />AI 录入</Link>
        <div className="font-buttons flex items-center gap-1">
          <Button variant="ghost" size="sm" className="h-8 px-2 font-mono" onClick={font.stepDown} title={`缩小字号（当前 ${Math.round(font.scale * 100)}%）`}>A-</Button>
          <Button variant="ghost" size="sm" className="h-8 px-2 font-mono" onClick={font.stepUp} title={`放大字号（当前 ${Math.round(font.scale * 100)}%）`}>A+</Button>
        </div>
        <Button variant="ghost" size="icon" onClick={theme.toggle} aria-label="切换明暗主题">
          {theme.mode === 'dark' ? <Sun /> : <Moon />}
        </Button>
      </div>
    </header>
  );
}

function ShellFrame({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const closeMobile = () => setMobileOpen(false);
  const toggleSidebar = () => {
    if (window.matchMedia('(max-width: 1023px)').matches) setMobileOpen((v) => !v);
    else setCollapsed((v) => !v);
  };
  return (
    <div className={cn('app-shell', collapsed && 'shell-collapsed')}>
      <Sidebar mobileOpen={mobileOpen} closeMobile={closeMobile} />
      <div className={cn('shell-mask', mobileOpen && 'show')} onClick={closeMobile} />
      <Topbar onToggleSidebar={toggleSidebar} onOpenPalette={() => setPaletteOpen(true)} />
      <main className="shell-main" onClick={(event) => {
        if (mobileOpen && !(event.target as HTMLElement).closest('.shell-sidebar')) closeMobile();
      }}>{children}</main>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
      <Toaster position="bottom-right" richColors closeButton theme={document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'} />
    </div>
  );
}

export default function AppShell() {
  return (
    <BootstrapProvider>
      <ShellFrame><Outlet /></ShellFrame>
    </BootstrapProvider>
  );
}
