import type { JobItem } from '@/lib/api';

export interface StatusOption {
  value: string;
  label: string;
}

export interface JdRules {
  city_words: string[];
  salary_patterns: string[];
  email_pattern: string;
  wechat_pattern: string;
}

export interface TrackConfig {
  search_keywords?: unknown;
  [key: string]: unknown;
}

export type PlatformLink = [label: string, url: string];

export interface PlatformItem {
  name: string;
  url: string;
  st?: string;
  desc?: string;
  note?: string;
  links?: PlatformLink[];
}

export interface PlatformGroup {
  group: string;
  hint?: string;
  items: PlatformItem[];
}

export interface JobsConfig {
  tracks: Record<string, TrackConfig>;
  sources: string[];
  platforms: PlatformGroup[];
  learn_base: string;
  jd_rules: JdRules;
  statuses: StatusOption[];
}

export interface SourceCount {
  source: string;
  count: number;
}

export interface SourceHealthEntry {
  source: string;
  fetched: number;
  matched: number;
  new: number;
  errors: string;
  ts: string;
}

export type SourceHealthMap = Record<string, SourceHealthEntry>;

export interface CollectStatus {
  running: boolean;
  last: string;
  history: string[];
  cooldown_until: string;
}

export interface EvalStatus {
  pending: number;
  results: Record<string, string>;
  available: boolean;
}

export interface StatsModule {
  id: number | string;
  name: string;
  url: string;
}

export interface StatsSkill {
  count: number;
  pct: number;
  modules: StatsModule[];
  weekly: Record<string, number>;
}

export interface StatsPayload {
  total: number;
  recent7: number;
  skills: Record<string, StatsSkill>;
  weekly: Record<string, number>;
  sources: Record<string, number>;
  tracks: Record<string, number>;
  groups: Record<string, string[]>;
  learn_base: string;
}

export interface DisplayJob extends JobItem {
  dups?: string[];
}

export interface FilterState {
  track: string;
  source: string;
  q: string;
  city: string;
  days: string;
  status: string;
  sort: string;
  min_match: string;
  page: number;
}

export type JobsTab = 'jobs' | 'fav' | 'trend' | 'plat' | 'track';
