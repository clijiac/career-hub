import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw, TrendingUp } from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { jobsApi } from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ErrorBlock, LoadingBlock } from '@/components/feedback';
import { asNumber, formatError, getJson, moduleDocRoute, normalizeStats } from './utils';
import type { StatsModule, StatsPayload } from './types';

const selectClass = 'h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35';

function ModuleBadge({ module }: { module: StatsModule }) {
  const raw = String(module.id);
  const numeric = /^\d+$/.test(raw);
  const label = `${numeric ? 'M' : 'G'}${raw.replace(/^g/i, '')} ${module.name}`;
  const route = moduleDocRoute(module.url);
  const className = 'inline-flex max-w-full items-center rounded-full border border-accent/30 bg-accent-soft px-2 py-0.5 text-[11px] text-accent transition-colors hover:border-accent/60 hover:no-underline';
  if (!route) return <span className={className} title="该模块还没有可打开的讲义链接">{label}</span>;
  return <Link to={route} className={className}>{label}</Link>;
}

function KpiCard({ value, label }: { value: number | string; label: string }) {
  return (
    <div className="stat-card">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}

interface TrendPanelProps {
  active: boolean;
  tracks: string[];
}

export function TrendPanel({ active, tracks }: TrendPanelProps) {
  const [track, setTrack] = useState('');
  const [stats, setStats] = useState<StatsPayload | null>(null);
  const [favTotal, setFavTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    if (!active) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    const suffix = track ? `?track=${encodeURIComponent(track)}` : '';
    Promise.all([
      getJson<unknown>(`/api/stats${suffix}`).then(normalizeStats),
      jobsApi.list({ fav: 1, size: 1 }),
    ])
      .then(([statsPayload, favPayload]) => {
        if (cancelled) return;
        setStats(statsPayload);
        setFavTotal(asNumber(favPayload.total));
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err : new Error(formatError(err)));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [active, track, nonce]);

  const weeklyData = useMemo(() => Object.entries(stats?.weekly || {})
    .filter(([week]) => week !== 'unknown')
    .sort(([a], [b]) => a.localeCompare(b))
    .slice(-20)
    .map(([week, count]) => ({ week: week.slice(5) || week, count })), [stats]);

  const skillEntries = useMemo(() => Object.entries(stats?.skills || {}).sort((a, b) => b[1].count - a[1].count), [stats]);
  const skillChartData = useMemo(() => skillEntries.slice(0, 12).map(([name, skill]) => ({ name, count: skill.count, pct: skill.pct })), [skillEntries]);

  const groupedSkills = useMemo(() => {
    if (!stats) return [];
    const groups = Object.keys(stats.groups).length ? stats.groups : { 全部: Object.keys(stats.skills) };
    return Object.entries(groups)
      .map(([name, members]) => ({
        name,
        skills: members.filter((member) => stats.skills[member]).map((member) => [member, stats.skills[member]] as const).sort((a, b) => b[1].count - a[1].count),
      }))
      .filter((group) => group.skills.length > 0);
  }, [stats]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3">
        <div className="flex items-center gap-2 text-sm font-medium"><TrendingUp className="h-4 w-4 text-accent" />趋势·短板</div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-xs text-muted">赛道
            <select value={track} className={selectClass} onChange={(event) => setTrack(event.target.value)}>
              <option value="">全部赛道</option>
              {tracks.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
          </label>
          <Button variant="outline" size="sm" onClick={() => setNonce((n) => n + 1)}><RefreshCw />刷新</Button>
        </div>
      </div>

      {loading && <LoadingBlock label="正在分析岗位趋势…" />}
      {error && <ErrorBlock error={error} retry={() => setNonce((n) => n + 1)} />}

      {!loading && !error && stats && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <KpiCard value={stats.total} label="岗位总数" />
            <KpiCard value={favTotal} label="已收藏" />
            <KpiCard value={Object.keys(stats.sources).length} label="数据源" />
            <KpiCard value={stats.recent7} label="近7天新入库" />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">每周新岗位数</CardTitle></CardHeader>
              <CardContent>
                <div className="h-64 3xl:h-80">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={weeklyData} margin={{ top: 8, right: 12, bottom: 0, left: -18 }}>
                      <XAxis dataKey="week" tickLine={false} axisLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                      <Tooltip cursor={{ fill: 'var(--accent-softer)' }} contentStyle={{ background: 'var(--bg-sidebar)', border: '1px solid var(--border-strong)', borderRadius: 10, color: 'var(--text-primary)' }} />
                      <Bar dataKey="count" name="新岗位" fill="var(--accent)" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">技能需求频次 Top 12</CardTitle></CardHeader>
              <CardContent>
                <div className="h-64 3xl:h-80">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={skillChartData} layout="vertical" margin={{ top: 4, right: 18, bottom: 4, left: 8 }}>
                      <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                      <YAxis type="category" dataKey="name" width={116} tickLine={false} axisLine={false} tick={{ fill: 'var(--text-secondary)', fontSize: 11 }} />
                      <Tooltip cursor={{ fill: 'var(--accent-softer)' }} contentStyle={{ background: 'var(--bg-sidebar)', border: '1px solid var(--border-strong)', borderRadius: 10, color: 'var(--text-primary)' }} formatter={(value) => [String(value), '命中岗位数']} />
                      <Bar dataKey="count" fill="#10b981" radius={[0, 5, 5, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-sm">短板 → 学习模块</CardTitle>
                <Badge variant="outline">M = 02-notes 模块 · G = 09-general 清单</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {groupedSkills.map((group) => (
                <div key={group.name}>
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">{group.name}</div>
                  <div className="grid grid-cols-1 gap-2 3xl:grid-cols-2">
                    {group.skills.map(([name, skill]) => (
                      <div key={name} className="grid gap-2 rounded-lg border border-line bg-elevated/45 p-2.5 lg:grid-cols-[150px_90px_minmax(0,1fr)] lg:items-center">
                        <div className="truncate text-sm font-medium" title={name}>{name}</div>
                        <div className="font-mono text-xs text-accent">{skill.count} · {skill.pct}%</div>
                        <div className="flex flex-wrap gap-1.5">
                          {skill.modules.map((module) => <ModuleBadge key={`${name}-${module.id}`} module={module} />)}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
              {groupedSkills.length === 0 && <div className="py-8 text-center text-sm text-muted">当前筛选下还没有技能命中数据</div>}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
