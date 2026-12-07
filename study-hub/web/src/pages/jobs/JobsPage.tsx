import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BriefcaseBusiness, ChevronLeft, ChevronRight, Database, Heart, KeyRound, ListFilter, NotebookPen, Play, Search } from 'lucide-react';
import { toast } from 'sonner';
import { jobsApi, type JobItem, type JobsListPayload } from '@/lib/api';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import { Input } from '@/components/ui/input';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { cn } from '@/lib/utils';
import { JdDialog } from './JdDialog';
import { JobCard } from './JobCard';
import { JobDetailSheet } from './JobDetailSheet';
import { PlatformDirectory } from './PlatformDirectory';
import { TrackBoardTab } from './TrackBoardTab';
import { TrendPanel } from './TrendPanel';
import {
  asNumber,
  asString,
  dedupeJobs,
  formatError,
  normalizeCollectStatus,
  normalizeConfig,
  normalizeEvalStatus,
  normalizeSourceCounts,
  normalizeSourceHealth,
  postJson,
  fetchJobsConfigShared,
} from './utils';
import type { CollectStatus, DisplayJob, EvalStatus, FilterState, JobsConfig, JobsTab, SourceCount, SourceHealthMap } from './types';

const PAGE_SIZE = 50;
const selectClass = 'h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35';

function positiveInt(value: string | null, fallback: number) {
  const n = Number(value);
  return Number.isFinite(n) && n >= 1 ? Math.floor(n) : fallback;
}

function parseFilters(search: string): FilterState {
  const params = new URLSearchParams(search);
  return {
    track: params.get('track') || '',
    source: params.get('source') || '',
    q: params.get('q') || '',
    city: params.get('city') || '',
    days: params.get('days') || '0',
    status: params.get('status') || '',
    sort: params.get('sort') || '',
    min_match: params.get('min_match') || '0',
    page: positiveInt(params.get('page'), 1),
  };
}

function filtersToSearch(filters: FilterState): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.track) params.set('track', filters.track);
  if (filters.source) params.set('source', filters.source);
  if (filters.q) params.set('q', filters.q);
  if (filters.city) params.set('city', filters.city);
  if (filters.days !== '0') params.set('days', filters.days);
  if (filters.status) params.set('status', filters.status);
  if (filters.sort) params.set('sort', filters.sort);
  if (filters.min_match !== '0') params.set('min_match', filters.min_match);
  if (filters.page > 1) params.set('page', String(filters.page));
  return params;
}

function EmptyJobs({ favorites = false }: { favorites?: boolean }) {
  return (
    <div className="rounded-xl border border-dashed border-line-strong bg-surface px-4 py-14 text-center">
      <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-accent-soft text-accent">
        {favorites ? <Heart className="h-5 w-5" /> : <BriefcaseBusiness className="h-5 w-5" />}
      </div>
      <div className="text-sm font-medium">{favorites ? '还没有收藏' : '没有匹配的岗位'}</div>
      <div className="mt-1 text-xs text-muted">{favorites ? '在岗位页点 ☆ 收藏想投的岗位' : '放宽筛选条件，或点「抓取一轮」采新数据'}</div>
    </div>
  );
}

export function JobsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const searchText = searchParams.toString();
  const filters = useMemo(() => parseFilters(searchText), [searchText]);
  const [draftQ, setDraftQ] = useState(filters.q);
  const [draftCity, setDraftCity] = useState(filters.city);
  const activeTab = useMemo<JobsTab>(() => {
    const tab = new URLSearchParams(searchText).get('tab') || '';
    return tab === 'fav' || tab === 'trend' || tab === 'plat' || tab === 'track' ? tab : 'jobs';
  }, [searchText]);

  const [config, setConfig] = useState<JobsConfig | null>(null);
  const [sourceCounts, setSourceCounts] = useState<SourceCount[]>([]);
  const [sourceHealth, setSourceHealth] = useState<SourceHealthMap>({});
  const [collectStatus, setCollectStatus] = useState<CollectStatus | null>(null);
  const [evalState, setEvalState] = useState<EvalStatus>({ pending: 0, results: {}, available: false });
  const [bootstrapLoading, setBootstrapLoading] = useState(true);
  const [bootstrapError, setBootstrapError] = useState<Error | null>(null);
  const [bootstrapNonce, setBootstrapNonce] = useState(0);

  const [jobsData, setJobsData] = useState<JobsListPayload | null>(null);
  const [jobsLoading, setJobsLoading] = useState(false);
  const [jobsError, setJobsError] = useState<Error | null>(null);
  const [jobsNonce, setJobsNonce] = useState(0);

  const [favData, setFavData] = useState<JobsListPayload | null>(null);
  const [favLoading, setFavLoading] = useState(false);
  const [favError, setFavError] = useState<Error | null>(null);
  const [favNonce, setFavNonce] = useState(0);

  const [selectedJob, setSelectedJob] = useState<DisplayJob | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [detailNonce, setDetailNonce] = useState(0);
  const [jdOpen, setJdOpen] = useState(false);
  const [editingJob, setEditingJob] = useState<JobItem | null>(null);
  const [selectedSources, setSelectedSources] = useState<Set<string>>(new Set());
  const [collectBusy, setCollectBusy] = useState(false);
  const [loginBusy, setLoginBusy] = useState(false);
  const [now, setNow] = useState(Date.now());

  const sourceSelectionReady = useRef(false);
  const pollingRef = useRef(false);

  useEffect(() => {
    setDraftQ(filters.q);
  }, [filters.q]);

  useEffect(() => {
    setDraftCity(filters.city);
  }, [filters.city]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => window.clearInterval(timer);
  }, []);

  const refreshSourceHealth = useCallback(async () => {
    setSourceHealth(normalizeSourceHealth(await jobsApi.sourceHealth()));
  }, []);

  const reloadJobs = useCallback(() => setJobsNonce((n) => n + 1), []);
  const reloadFavs = useCallback(() => setFavNonce((n) => n + 1), []);

  useEffect(() => {
    let cancelled = false;
    setBootstrapLoading(true);
    setBootstrapError(null);
    Promise.all([
      fetchJobsConfigShared(),
      jobsApi.sources(),
      jobsApi.sourceHealth(),
      jobsApi.collectStatus(),
      jobsApi.evalStatus(),
    ])
      .then(([configRaw, sourcesRaw, healthRaw, collectRaw, evalRaw]) => {
        if (cancelled) return;
        setConfig(normalizeConfig(configRaw));
        setSourceCounts(normalizeSourceCounts(sourcesRaw));
        setSourceHealth(normalizeSourceHealth(healthRaw));
        setCollectStatus(normalizeCollectStatus(collectRaw));
        setEvalState(normalizeEvalStatus(evalRaw));
      })
      .catch((err) => {
        if (!cancelled) setBootstrapError(err instanceof Error ? err : new Error(formatError(err)));
      })
      .finally(() => {
        if (!cancelled) setBootstrapLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [bootstrapNonce]);

  useEffect(() => {
    if (!config || sourceSelectionReady.current) return;
    sourceSelectionReady.current = true;
    setSelectedSources(new Set(config.sources));
  }, [config]);

  const listFilters = useMemo(() => ({
    track: filters.track || undefined,
    source: filters.source || undefined,
    q: filters.q || undefined,
    city: filters.city || undefined,
    days: asNumber(filters.days) || undefined,
    status: filters.status || undefined,
    sort: filters.sort || undefined,
    min_match: asNumber(filters.min_match) || undefined,
    page: filters.page,
    size: PAGE_SIZE,
  }), [filters]);

  useEffect(() => {
    if (!config) return;
    let cancelled = false;
    setJobsLoading(true);
    setJobsError(null);
    jobsApi.list(listFilters)
      .then((payload) => {
        if (!cancelled) setJobsData(payload);
      })
      .catch((err) => {
        if (!cancelled) setJobsError(err instanceof Error ? err : new Error(formatError(err)));
      })
      .finally(() => {
        if (!cancelled) setJobsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [config, listFilters, jobsNonce]);

  useEffect(() => {
    if (activeTab !== 'fav') return;
    let cancelled = false;
    setFavLoading(true);
    setFavError(null);
    jobsApi.list({ fav: 1, size: 200 })
      .then((payload) => {
        if (!cancelled) setFavData(payload);
      })
      .catch((err) => {
        if (!cancelled) setFavError(err instanceof Error ? err : new Error(formatError(err)));
      })
      .finally(() => {
        if (!cancelled) setFavLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeTab, favNonce]);

  const patchJobEverywhere = useCallback((k: string, patch: Partial<JobItem>) => {
    setJobsData((prev) => prev ? { ...prev, items: prev.items.map((item) => item.k === k ? { ...item, ...patch } : item) } : prev);
    setFavData((prev) => {
      if (!prev) return prev;
      const removing = patch.fav === 0 && prev.items.some((item) => item.k === k);
      const items = prev.items
        .map((item) => item.k === k ? { ...item, ...patch } : item)
        .filter((item) => !(item.k === k && patch.fav === 0));
      return { ...prev, items, total: removing ? Math.max(0, prev.total - 1) : prev.total };
    });
    setSelectedJob((prev) => prev && prev.k === k ? { ...prev, ...patch } : prev);
  }, []);

  const removeJobEverywhere = useCallback((k: string) => {
    setJobsData((prev) => prev ? { ...prev, items: prev.items.filter((item) => item.k !== k), total: Math.max(0, prev.total - 1) } : prev);
    setFavData((prev) => prev ? { ...prev, items: prev.items.filter((item) => item.k !== k), total: Math.max(0, prev.total - 1) } : prev);
  }, []);

  const toggleFavorite = useCallback(async (job: JobItem, note = asString(job.note)) => {
    const nextFav = job.fav ? 0 : 1;
    try {
      await jobsApi.setFav(job.k, nextFav, note);
      patchJobEverywhere(job.k, { fav: nextFav, note });
      reloadFavs();
      toast.success(nextFav ? '已收藏' : '已取消收藏');
      return nextFav;
    } catch (err) {
      toast.error(`收藏操作失败: ${formatError(err)}`);
      return -1;
    }
  }, [patchJobEverywhere, reloadFavs]);

  const saveNote = useCallback(async (job: JobItem, note: string) => {
    try {
      await jobsApi.setFav(job.k, job.fav ? 1 : 0, note);
      patchJobEverywhere(job.k, { note, fav: job.fav ? 1 : 0 });
      toast.success('备注已保存');
      return true;
    } catch (err) {
      toast.error(`备注保存失败: ${formatError(err)}`);
      return false;
    }
  }, [patchJobEverywhere]);

  const changeJobStatus = useCallback(async (job: JobItem, status: string) => {
    try {
      await jobsApi.setStatus(job.k, status);
      patchJobEverywhere(job.k, { status });
      toast.success('投递状态已更新');
      return true;
    } catch (err) {
      toast.error(`状态更新失败: ${formatError(err)}`);
      return false;
    }
  }, [patchJobEverywhere]);

  const deleteManualJob = useCallback(async (k: string) => {
    try {
      const payload = await jobsApi.deleteJd({ k });
      if (payload.ok !== true) throw new Error(asString(payload.error, '删除失败'));
      removeJobEverywhere(k);
      reloadJobs();
      reloadFavs();
      toast.success('录入 JD 已删除');
      return true;
    } catch (err) {
      toast.error(`删除失败: ${formatError(err)}`);
      return false;
    }
  }, [reloadFavs, reloadJobs, removeJobEverywhere]);

  const pollCollect = useCallback(async (announce = false) => {
    if (pollingRef.current) return;
    pollingRef.current = true;
    try {
      let latest: CollectStatus | null = null;
      while (true) {
        await new Promise((resolve) => window.setTimeout(resolve, 3000));
        latest = normalizeCollectStatus(await jobsApi.collectStatus());
        setCollectStatus(latest);
        if (!latest.running) break;
      }
      if (announce && latest.last) toast.success('采集完成', { description: latest.last });
      reloadJobs();
      await refreshSourceHealth();
    } catch (err) {
      toast.error(`采集状态轮询失败: ${formatError(err)}`);
    } finally {
      pollingRef.current = false;
    }
  }, [refreshSourceHealth, reloadJobs]);

  useEffect(() => {
    if (collectStatus?.running) void pollCollect(false);
  }, [collectStatus?.running, pollCollect]);

  const selectTab = useCallback((tab: JobsTab) => {
    const params = filtersToSearch(filters);
    if (tab !== 'jobs') params.set('tab', tab);
    setSearchParams(params, { replace: true });
  }, [filters, setSearchParams]);

  const commitFilters = useCallback((patch: Partial<FilterState>) => {
    const next: FilterState = { ...filters, ...patch, q: draftQ, city: draftCity, page: 1 };
    const params = filtersToSearch(next);
    if (activeTab !== 'jobs') params.set('tab', activeTab);
    setSearchParams(params, { replace: true });
  }, [draftQ, draftCity, filters, activeTab, setSearchParams]);

  const changePage = useCallback((page: number) => {
    const params = filtersToSearch({ ...filters, page });
    if (activeTab !== 'jobs') params.set('tab', activeTab);
    setSearchParams(params, { replace: true });
  }, [filters, activeTab, setSearchParams]);

  const toggleSource = useCallback((source: string) => {
    setSelectedSources((prev) => {
      const next = new Set(prev);
      if (next.has(source)) next.delete(source);
      else next.add(source);
      return next;
    });
  }, []);

  const runCollect = useCallback(async () => {
    if (!config) return;
    const selected = config.sources.filter((source) => selectedSources.has(source));
    const suffix = selected.length > 0 && selected.length < config.sources.length
      ? `?sources=${selected.map(encodeURIComponent).join(',')}`
      : '';
    setCollectBusy(true);
    try {
      const payload = await postJson<Record<string, unknown>>(`/api/harvest${suffix}`);
      const message = asString(payload.msg, '采集请求已提交');
      if (payload.ok === true) {
        toast.success(message);
        const localMatch = message.match(/已开始采集\s*(\d+)\s*个源/);
        if (!localMatch || Number(localMatch[1]) > 0) void pollCollect(true);
      } else {
        toast.warning(message);
        if (typeof payload.cooldown_until === 'string') {
          setCollectStatus((prev) => ({ running: prev?.running || false, last: prev?.last || '', history: prev?.history || [], cooldown_until: asString(payload.cooldown_until) }));
        }
      }
    } catch (err) {
      toast.error(`采集启动失败: ${formatError(err)}`);
    } finally {
      setCollectBusy(false);
    }
  }, [config, pollCollect, selectedSources]);

  const loginBrowserSources = useCallback(async () => {
    setLoginBusy(true);
    try {
      const payload = await postJson<Record<string, unknown>>('/api/harvest/login');
      const message = asString(payload.msg, '已提交浏览器登录请求');
      if (payload.ok === true) toast.success(message);
      else toast.warning(message);
    } catch (err) {
      toast.error(`浏览器源登录失败: ${formatError(err)}`);
    } finally {
      setLoginBusy(false);
    }
  }, []);

  const openJob = useCallback((job: DisplayJob) => {
    setSelectedJob(job);
    setSheetOpen(true);
  }, []);

  const openNewJd = useCallback(() => {
    setEditingJob(null);
    setJdOpen(true);
  }, []);

  const openEditJd = useCallback((job: JobItem) => {
    setEditingJob(job);
    setJdOpen(true);
  }, []);

  const handleJdSaved = useCallback(() => {
    reloadJobs();
    reloadFavs();
    setDetailNonce((n) => n + 1);
  }, [reloadFavs, reloadJobs]);

  const handleDeepLink = useCallback((_source: string) => {
    selectTab('jobs');
  }, [selectTab]);

  const sourceOptions = useMemo(() => {
    const counts = new Map(sourceCounts.map((item) => [item.source, item.count]));
    const ordered: string[] = [];
    const push = (source: string) => {
      if (source && !ordered.includes(source)) ordered.push(source);
    };
    sourceCounts.forEach((item) => push(item.source));
    if (filters.source) push(filters.source);
    return ordered.map((source) => ({ source, count: counts.get(source) || 0 }));
  }, [sourceCounts, filters.source]);

  const displayJobs = useMemo(() => dedupeJobs(jobsData?.items || []), [jobsData]);
  const displayFavs = useMemo(() => dedupeJobs(favData?.items || []), [favData]);
  const totalPages = Math.max(1, Math.ceil((jobsData?.total || 0) / PAGE_SIZE));
  const statusOptions = useMemo(() => {
    const statuses = config?.statuses || [];
    return statuses.some((status) => status.value === '') ? statuses : [{ value: '', label: '未处理' }, ...statuses];
  }, [config]);
  const statusLabel = useCallback((value: string) => statusOptions.find((status) => status.value === value)?.label || value || '未处理', [statusOptions]);
  const cooldownEnd = collectStatus?.cooldown_until ? new Date(collectStatus.cooldown_until.replace(' ', 'T')).getTime() : 0;
  const cooldownLeft = Number.isFinite(cooldownEnd) && cooldownEnd > now ? Math.ceil((cooldownEnd - now) / 60000) : 0;
  const collectLine = collectStatus?.running
    ? '采集中…'
    : `${collectStatus?.last || '尚未采集'}${cooldownLeft ? ` · 冷却中(${cooldownLeft}分钟)` : ''}`;
  const trackOptions = Object.keys(config?.tracks || {});

  if (bootstrapLoading) return <LoadingBlock label="正在加载岗位工作台…" className="min-h-[60vh]" />;
  if (bootstrapError) return <ErrorBlock error={bootstrapError} retry={() => setBootstrapNonce((n) => n + 1)} />;
  if (!config) return null;

  return (
    <div className="page-wrap">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <Badge variant="success" className="mb-2">JOBS COMMAND</Badge>
          <h1 className="m-0 font-mono text-3xl font-bold tracking-tight">岗位工作台</h1>
          <p className="mt-1 text-sm text-muted">高密度筛选、收藏流转、JD 深评与面试冲刺 Prompt，一站式闭环。</p>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted">
          <Database className="h-4 w-4 text-accent" />
          <span>{sourceCounts.reduce((sum, item) => sum + item.count, 0)} 条已入库</span>
          {evalState.pending > 0 && <Badge variant="warning">{evalState.pending} 条深评待处理</Badge>}
        </div>
      </div>

      <Tabs value={activeTab} onValueChange={(value) => selectTab(value as JobsTab)}>
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <TabsList>
            <TabsTrigger value="jobs">岗位</TabsTrigger>
            <TabsTrigger value="fav">收藏</TabsTrigger>
            <TabsTrigger value="track">追踪</TabsTrigger>
            <TabsTrigger value="trend">趋势·短板</TabsTrigger>
            <TabsTrigger value="plat">平台</TabsTrigger>
          </TabsList>

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <div className="hidden max-w-72 3xl:max-w-md truncate font-mono text-[11px] text-muted xl:block" title={[collectStatus?.last || '', ...(collectStatus?.history || [])].filter(Boolean).join('\n')}>{collectLine}</div>
            <DropdownMenu>
              <DropdownMenuTrigger className="inline-flex h-8 items-center justify-center gap-2 rounded-md border border-line-strong bg-surface px-2.5 text-xs font-medium text-secondary shadow-sm transition-colors hover:bg-elevated hover:text-foreground">
                来源 {selectedSources.size}/{config.sources.length || 0} ▾
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-[520px] max-w-[calc(100vw-32px)] p-2">
                <div className="grid gap-3 sm:grid-cols-[190px_minmax(0,1fr)]">
                  <div>
                    <DropdownMenuLabel>采集源</DropdownMenuLabel>
                    <div className="max-h-72 overflow-y-auto pr-1">
                      {config.sources.map((source) => (
                        <DropdownMenuItem key={source} className="cursor-pointer text-xs" onSelect={(event) => event.preventDefault()} onClick={() => toggleSource(source)}>
                          <input type="checkbox" readOnly checked={selectedSources.has(source)} className="h-3.5 w-3.5 accent-emerald-500" />
                          <span className="truncate">{source}</span>
                        </DropdownMenuItem>
                      ))}
                    </div>
                    <DropdownMenuSeparator />
                    <div className="px-2 py-1 text-[10px] text-muted">不勾任何项 = 用配置默认源</div>
                  </div>
                  <div className="border-l border-line pl-3">
                    <DropdownMenuLabel>上次采集健康</DropdownMenuLabel>
                    <div className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
                      {config.sources.map((source) => {
                        const health = sourceHealth[source];
                        return (
                          <div key={source} className="rounded-md bg-elevated/60 px-2 py-1.5 text-[11px]">
                            <div className="flex items-center justify-between gap-2">
                              <b className="truncate font-medium text-secondary">{source}</b>
                              {health ? <span className={cn('font-mono text-[10px]', health.errors ? 'text-red-500' : 'text-accent')} title={health.errors || '上次采集无错误'}>{health.errors ? '✗' : '✓'}</span> : <span className="text-[10px] text-muted">—</span>}
                            </div>
                            {health ? (
                              <div className="mt-0.5 text-muted">抓{health.fetched} 匹配{health.matched} 新{health.new} <span className="font-mono text-[10px]">{health.ts.slice(5, 16)}</span></div>
                            ) : (
                              <div className="mt-0.5 text-muted">尚无采集记录</div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </DropdownMenuContent>
            </DropdownMenu>
            <Button id="jdAddBtn" variant="outline" size="sm" onClick={openNewJd}><NotebookPen />录入 JD</Button>
            <Button size="sm" onClick={() => void runCollect()} disabled={collectBusy || collectStatus?.running === true || cooldownLeft > 0} title={cooldownLeft ? `冷却中，还需 ${cooldownLeft} 分钟` : '抓取一轮'}>
              <Play />{collectStatus?.running ? '采集中…' : cooldownLeft ? `冷却 ${cooldownLeft}m` : '抓取一轮'}
            </Button>
            <Button variant="outline" size="sm" onClick={() => void loginBrowserSources()} disabled={loginBusy}><KeyRound />浏览器源登录</Button>
          </div>
        </div>

        <TabsContent value="jobs" className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-2.5">
            <ListFilter className="ml-1 h-4 w-4 text-accent" />
            <select value={filters.track} className={selectClass} onChange={(event) => commitFilters({ track: event.target.value })}>
              <option value="">全部赛道</option>
              {trackOptions.map((track) => <option key={track} value={track}>{track}</option>)}
            </select>
            <select value={filters.source} className={selectClass} onChange={(event) => commitFilters({ source: event.target.value })}>
              <option value="">全部来源</option>
              {sourceOptions.map((item) => <option key={item.source} value={item.source}>{item.source} ({item.count})</option>)}
            </select>
            <Input value={draftQ} onChange={(event) => setDraftQ(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') commitFilters({}); }} placeholder="搜索 标题/公司/JD…" className="h-8 w-48 3xl:w-72 text-xs" />
            <Input value={draftCity} onChange={(event) => setDraftCity(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') commitFilters({}); }} onBlur={() => { if (draftCity !== filters.city) commitFilters({}); }} placeholder="城市" className="h-8 w-20 3xl:w-28 text-xs" />
            <select value={filters.days} className={selectClass} onChange={(event) => commitFilters({ days: event.target.value })}>
              <option value="0">全部时间</option><option value="1">近1天</option><option value="3">近3天</option><option value="7">近7天</option><option value="30">近30天</option>
            </select>
            <select value={filters.status} className={selectClass} onChange={(event) => commitFilters({ status: event.target.value })}>
              <option value="">全部状态</option>
              {statusOptions.filter((status) => status.value).map((status) => <option key={status.value} value={status.value}>{status.label}</option>)}
            </select>
            <select value={filters.sort} className={selectClass} title="排序" onChange={(event) => commitFilters({ sort: event.target.value })}>
              <option value="">按时间</option><option value="match">按匹配度</option>
            </select>
            <select value={filters.min_match} className={selectClass} title="CV匹配分下限" onChange={(event) => commitFilters({ min_match: event.target.value })}>
              <option value="0">匹配不限</option><option value="3">匹配≥3</option><option value="4">匹配≥4</option><option value="5">仅5分</option>
            </select>
            <Button size="sm" onClick={() => commitFilters({})}><Search />查询</Button>
          </div>

          <div className="flex items-center justify-between text-xs text-muted">
            <span>
              {jobsData ? `共 ${jobsData.total} 条岗位 · 第 ${jobsData.page} 页${displayJobs.length < (jobsData.items?.length || 0) ? ` · 本页合并显示 ${displayJobs.length} 条` : ''}` : '正在读取岗位…'}
            </span>
            {filters.q && <span className="font-mono">q={filters.q}</span>}
          </div>

          {jobsLoading && <LoadingBlock label="正在加载岗位…" />}
          {jobsError && <ErrorBlock error={jobsError} retry={reloadJobs} />}
          {!jobsLoading && !jobsError && displayJobs.length === 0 && <EmptyJobs />}
          {!jobsError && displayJobs.length > 0 && (
            <div className="grid grid-cols-1 gap-2.5 3xl:grid-cols-2">
              {displayJobs.map((job) => (
                <JobCard
                  key={job.k}
                  job={job}
                  statusLabel={statusLabel(String(job.status || ''))}
                  evalResult={evalState.results[job.k]}
                  onOpen={openJob}
                  onToggleFav={(item) => void toggleFavorite(item)}
                />
              ))}
            </div>
          )}

          <div className="flex items-center justify-center gap-3 pt-2">
            <Button variant="outline" size="sm" disabled={filters.page <= 1} onClick={() => changePage(filters.page - 1)}><ChevronLeft />上一页</Button>
            <span className="font-mono text-xs text-muted">{filters.page} / {totalPages}</span>
            <Button variant="outline" size="sm" disabled={filters.page >= totalPages} onClick={() => changePage(filters.page + 1)}>下一页<ChevronRight /></Button>
          </div>
        </TabsContent>

        <TabsContent value="fav" className="space-y-3">
          <div className="flex items-center justify-between rounded-xl border border-line bg-surface px-3 py-2 text-xs text-muted">
            <span>{favData ? `已收藏 ${favData.total} 条` : '读取收藏中…'}</span>
            <span>备注保存在本地 watch.db 的 fav 表</span>
          </div>
          {favLoading && <LoadingBlock label="正在加载收藏…" />}
          {favError && <ErrorBlock error={favError} retry={reloadFavs} />}
          {!favLoading && !favError && displayFavs.length === 0 && <EmptyJobs favorites />}
          {!favError && displayFavs.length > 0 && (
            <div className="grid grid-cols-1 gap-2.5 3xl:grid-cols-2">
              {displayFavs.map((job) => (
                <JobCard
                  key={job.k}
                  job={job}
                  statusLabel={statusLabel(String(job.status || ''))}
                  evalResult={evalState.results[job.k]}
                  onOpen={openJob}
                  onToggleFav={(item) => void toggleFavorite(item)}
                />
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="track">
          <TrackBoardTab active={activeTab === 'track'} />
        </TabsContent>

        <TabsContent value="trend">
          <TrendPanel active={activeTab === 'trend'} tracks={trackOptions} />
        </TabsContent>

        <TabsContent value="plat">
          <PlatformDirectory groups={config.platforms} configuredSources={config.sources} observedSources={sourceCounts.map((item) => item.source)} onDeepLink={handleDeepLink} />
        </TabsContent>
      </Tabs>

      <JobDetailSheet
        job={selectedJob}
        open={sheetOpen}
        onOpenChange={setSheetOpen}
        statuses={statusOptions}
        evalResult={selectedJob ? evalState.results[selectedJob.k] : undefined}
        refreshNonce={detailNonce}
        onToggleFav={toggleFavorite}
        onSaveNote={saveNote}
        onStatusChange={changeJobStatus}
        onEdit={openEditJd}
        onDelete={deleteManualJob}
      />
      <JdDialog open={jdOpen} onOpenChange={setJdOpen} editingJob={editingJob} config={config} onSaved={handleJdSaved} />
    </div>
  );
}

export default JobsPage;
