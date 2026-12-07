import { jobsApi, type JobItem } from '@/lib/api';
import type {
  CollectStatus,
  DisplayJob,
  EvalStatus,
  JobsConfig,
  PlatformItem,
  PlatformLink,
  SourceCount,
  SourceHealthMap,
  StatsModule,
  StatsPayload,
  StatsSkill,
} from './types';


let configInFlight: Promise<Record<string, unknown>> | null = null;

export function fetchJobsConfigShared() {
  if (!configInFlight) {
    configInFlight = jobsApi.config().finally(() => {
      configInFlight = null;
    });
  }
  return configInFlight;
}

export function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

export function asString(value: unknown, fallback = ''): string {
  return typeof value === 'string' ? value : value === undefined || value === null ? fallback : String(value);
}

export function asNumber(value: unknown, fallback = 0): number {
  const n = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(n) ? n : fallback;
}

export function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

function normalizePlatformLink(value: unknown): PlatformLink | null {
  if (Array.isArray(value) && value.length >= 2) {
    const label = asString(value[0]);
    const url = asString(value[1]);
    return label && url ? [label, url] : null;
  }
  const rec = asRecord(value);
  const label = asString(rec.label || rec.title || rec.name);
  const url = asString(rec.url || rec.href);
  return label && url ? [label, url] : null;
}

export function normalizeConfig(raw: unknown): JobsConfig {
  const rec = asRecord(raw);
  const jdRules = asRecord(rec.jd_rules);
  const tracks: JobsConfig['tracks'] = {};
  for (const [key, value] of Object.entries(asRecord(rec.tracks))) tracks[key] = asRecord(value) as JobsConfig['tracks'][string];
  const platforms = Array.isArray(rec.platforms)
    ? rec.platforms.map((groupValue) => {
        const group = asRecord(groupValue);
        const items = Array.isArray(group.items)
          ? group.items.map((itemValue) => {
              const item = asRecord(itemValue);
              return {
                name: asString(item.name),
                url: asString(item.url),
                st: asString(item.st),
                desc: asString(item.desc),
                note: asString(item.note),
                links: (Array.isArray(item.links) ? item.links : []).map(normalizePlatformLink).filter((link): link is PlatformLink => Boolean(link)),
              };
            }).filter((item) => item.name)
          : [];
        return { group: asString(group.group, '未分组'), hint: asString(group.hint), items };
      })
    : [];
  return {
    tracks,
    sources: asStringArray(rec.sources),
    platforms,
    learn_base: asString(rec.learn_base),
    jd_rules: {
      city_words: asStringArray(jdRules.city_words),
      salary_patterns: asStringArray(jdRules.salary_patterns),
      email_pattern: asString(jdRules.email_pattern),
      wechat_pattern: asString(jdRules.wechat_pattern),
    },
    statuses: Array.isArray(rec.statuses)
      ? rec.statuses.map((statusValue) => {
          const status = asRecord(statusValue);
          const value = asString(status.value);
          return { value, label: asString(status.label, value || '未处理') };
        })
      : [{ value: '', label: '未处理' }],
  };
}

export function normalizeSourceCounts(raw: unknown): SourceCount[] {
  if (!Array.isArray(raw)) return [];
  return raw.map((value) => {
    const rec = asRecord(value);
    return { source: asString(rec.source), count: asNumber(rec.count) };
  }).filter((item) => item.source);
}

export function normalizeSourceHealth(raw: unknown): SourceHealthMap {
  const out: SourceHealthMap = {};
  for (const [source, value] of Object.entries(asRecord(raw))) {
    const rec = asRecord(value);
    out[source] = {
      source: asString(rec.source, source),
      fetched: asNumber(rec.fetched),
      matched: asNumber(rec.matched),
      new: asNumber(rec.new),
      errors: asString(rec.errors),
      ts: asString(rec.ts),
    };
  }
  return out;
}

export function normalizeCollectStatus(raw: unknown): CollectStatus {
  const rec = asRecord(raw);
  return {
    running: rec.running === true,
    last: asString(rec.last),
    history: asStringArray(rec.history),
    cooldown_until: asString(rec.cooldown_until),
  };
}

export function normalizeEvalStatus(raw: unknown): EvalStatus {
  const rec = asRecord(raw);
  const results: Record<string, string> = {};
  for (const [key, value] of Object.entries(asRecord(rec.results))) results[key] = asString(value);
  return { pending: asNumber(rec.pending), results, available: rec.available === true };
}

function normalizeStatsModule(value: unknown): StatsModule {
  const rec = asRecord(value);
  const rawId = rec.id;
  return {
    id: typeof rawId === 'number' ? rawId : asString(rawId),
    name: asString(rec.name),
    url: asString(rec.url),
  };
}

export function normalizeStats(raw: unknown): StatsPayload {
  const rec = asRecord(raw);
  const skills: Record<string, StatsSkill> = {};
  for (const [name, value] of Object.entries(asRecord(rec.skills))) {
    const skill = asRecord(value);
    skills[name] = {
      count: asNumber(skill.count),
      pct: asNumber(skill.pct),
      modules: (Array.isArray(skill.modules) ? skill.modules : []).map(normalizeStatsModule),
      weekly: Object.fromEntries(Object.entries(asRecord(skill.weekly)).map(([week, count]) => [week, asNumber(count)])),
    };
  }
  const numberMap = (value: unknown) => Object.fromEntries(Object.entries(asRecord(value)).map(([key, count]) => [key, asNumber(count)]));
  const groups: Record<string, string[]> = {};
  for (const [name, members] of Object.entries(asRecord(rec.groups))) groups[name] = asStringArray(members);
  return {
    total: asNumber(rec.total),
    recent7: asNumber(rec.recent7),
    skills,
    weekly: numberMap(rec.weekly),
    sources: numberMap(rec.sources),
    tracks: numberMap(rec.tracks),
    groups,
    learn_base: asString(rec.learn_base),
  };
}

async function parseResponse<T>(response: Response): Promise<T> {
  const text = await response.text();
  let payload: unknown = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = text;
  }
  if (!response.ok) {
    const rec = asRecord(payload);
    throw new Error(asString(rec.error || rec.msg, `HTTP ${response.status}`));
  }
  return payload as T;
}

export async function getJson<T>(url: string): Promise<T> {
  return parseResponse<T>(await fetch(url));
}

export async function postJson<T>(url: string, body: Record<string, unknown> = {}): Promise<T> {
  return parseResponse<T>(await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }));
}

export async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return;
    } catch {}
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.focus();
  area.select();
  const ok = document.execCommand('copy');
  area.remove();
  if (!ok) throw new Error('浏览器拒绝了剪贴板访问');
}

export function buildJobMarkdown(job: JobItem): string {
  return `# ${job.title || ''}\n\n- 公司：${job.company || ''}\n- 地点：${job.location || ''}\n- 薪资：${job.salary || ''}\n- 来源：${job.source || ''}\n- 链接：${job.url || ''}\n\n## JD\n\n${asString(job.description) || '（无 JD 正文，见链接）'}\n`;
}

function normalizeKeyPart(value: unknown): string {
  return asString(value).toLowerCase()
    .replace(/社招|校招|（社招）|\(社招\)|集团|有限公司|有限责任公司|股份有限公司/g, '')
    .replace(/[\s（）()【】\[\]·、，,。.\-—_/\\|｜]+/g, '');
}

export function canonJobKey(job: JobItem): string {
  return `${normalizeKeyPart(job.company)}|${normalizeKeyPart(job.title)}`;
}

export function dedupeJobs(items: JobItem[]): DisplayJob[] {
  const map = new Map<string, DisplayJob>();
  for (const item of items) {
    const job: DisplayJob = { ...item, dups: [] };
    const canon = canonJobKey(job);
    const key = canon === '|' ? `k:${job.k}` : canon;
    const existing = map.get(key);
    if (existing) existing.dups?.push(`${job.source || '未知'}${job.location ? `｜${job.location}` : ''}`);
    else map.set(key, job);
  }
  return [...map.values()];
}

export function rxOrNull(pattern: string, flags = ''): RegExp | null {
  try {
    return pattern ? new RegExp(pattern, flags) : null;
  } catch {
    return null;
  }
}

export interface JdAutoExtract {
  salary?: string;
  contact?: string;
  location?: string;
  title?: string;
}

export function extractJdFields(text: string, rules: JobsConfig['jd_rules']): JdAutoExtract {
  const out: JdAutoExtract = {};
  for (const pattern of rules.salary_patterns) {
    const rx = rxOrNull(pattern, 'i');
    const match = rx ? text.match(rx) : null;
    if (match) {
      out.salary = match[0].trim();
      break;
    }
  }
  const email = rxOrNull(rules.email_pattern);
  const wechat = rxOrNull(rules.wechat_pattern, 'i');
  const contactMatch = (email && text.match(email)) || (wechat && text.match(wechat));
  if (contactMatch) out.contact = contactMatch[1] ? `微信:${contactMatch[1]}` : contactMatch[0];
  const positions = rules.city_words
    .map((word): [number, string] => [text.indexOf(word), word])
    .filter(([index]) => index >= 0)
    .sort((a, b) => a[0] - b[0]);
  if (positions.length) out.location = positions[0][1];
  const first = text.split('\n').map((line) => line.trim()).find((line) => line.length >= 4 && line.length <= 40);
  if (first) out.title = first;
  return out;
}

export function moduleDocRoute(url: string): string | null {
  if (!url) return null;
  if (url.startsWith('/docs/')) return url;
  try {
    const parsed = new URL(url, window.location.origin);
    if (parsed.pathname.startsWith('/docs/')) return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return null;
  }
  return null;
}

const PLATFORM_SOURCE_ALIASES: Array<[needle: string, source: string]> = [
  ['remoteai', 'remoteai'],
  ['hacker news', 'hn_hiring'],
  ['linkedin', 'linkedin'],
  ['remoteok', 'remoteok'],
  ['weworkremotely', 'weworkremotely'],
  ['terac', 'terac'],
  ['boss直聘', 'boss'],
  ['猎聘', 'liepin'],
  ['谁在招人', 'github_hiring'],
  ['v2ex', 'v2ex'],
  ['indeed', 'jobspy'],
  ['字节跳动', 'bytedance'],
  ['小米', 'xiaomi'],
  ['腾讯', 'tencent'],
  ['百度', 'baidu'],
  ['美团', 'meituan'],
  ['京东', 'jd'],
  ['b站', 'bilibili'],
  ['小红书', 'xiaohongshu'],
  ['滴滴', 'didi'],
  ['北森', 'beisen'],
];


const COLLECTOR_SOURCE_LABELS: Record<string, string[]> = {
  bytedance: ['字节跳动(社招)'],
  xiaomi: ['小米(社招)'],
  tencent: ['腾讯(社招)'],
  baidu: ['百度(社招)'],
  meituan: ['美团(社招)'],
  jd: ['京东(社招)'],
  getjobs_db: ['boss直聘(get_jobs)', '猎聘(get_jobs)'],
  jobspy: ['indeed(jobspy)', 'linkedin(jobspy)'],
  github_hiring: ['谁在招人(github)'],
  remoteok: ['remoteok'],
  weworkremotely: ['weworkremotely'],
  hn_hiring: ['hn_hiring'],
  v2ex: ['v2ex酷工作'],
  boss: ['boss直聘', 'boss直聘(get_jobs)'],
  liepin: ['猎聘', '猎聘(get_jobs)'],
  linkedin: ['linkedin', 'linkedin(jobspy)'],
  bilibili: ['B站(社招)'],
  xiaohongshu: ['小红书(社招)'],
  didi: ['滴滴(社招)'],
  beisen: ['泡泡玛特(社招)', '喜茶(社招)', '蒙牛(社招)', '名创优品(社招)'],
  remoteai: ['remoteai'],
  terac: ['terac'],
  hn_jobs: ['hn_jobs'],
};

export function storedSourceForCollector(sourceKey: string, observedSources: string[]): string | null {
  const candidates = [sourceKey, ...(COLLECTOR_SOURCE_LABELS[sourceKey] || [])];
  for (const candidate of candidates) {
    if (observedSources.includes(candidate)) return candidate;
  }
  return candidates.length > 1 ? candidates[1] : observedSources.includes(sourceKey) ? sourceKey : null;
}

export function inferPlatformSource(platform: PlatformItem, configuredSources: string[]): string | null {
  const available = new Set(configuredSources);
  const note = `${platform.note || ''} ${platform.desc || ''}`;
  for (const match of note.matchAll(/([a-z][a-z0-9_]{1,40})\s*源/gi)) {
    const candidate = match[1].toLowerCase();
    if (available.has(candidate)) return candidate;
  }
  const haystack = `${platform.name} ${note}`.toLowerCase();
  for (const [needle, source] of PLATFORM_SOURCE_ALIASES) {
    if (haystack.includes(needle.toLowerCase()) && available.has(source)) return source;
  }
  return null;
}

export function formatError(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}
