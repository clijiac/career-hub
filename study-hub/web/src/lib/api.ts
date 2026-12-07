export type LearnThemeId = 'agent' | 'algo' | 'rn' | 'interview';

export class ApiError extends Error {
  status: number;
  payload: unknown;

  constructor(message: string, status: number, payload?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && init?.body instanceof FormData;
  const response = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body && !isFormData ? { 'Content-Type': 'application/json' } : {}),
      ...(init?.headers || {}),
    },
  });
  const text = await response.text();
  let payload: unknown = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = text;
  }
  if (!response.ok) {
    const message =
      payload && typeof payload === 'object' && 'error' in payload
        ? String((payload as { error?: unknown }).error)
        : `HTTP ${response.status}`;
    throw new ApiError(message, response.status, payload);
  }
  return payload as T;
}

function qs(params: Record<string, string | number | boolean | null | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value));
  }
  const out = search.toString();
  return out ? `?${out}` : '';
}

/* ---------- Learn API: exact response shapes verified through app.test_client() ---------- */

export type ThemeNavItem = [label: string, url: string, key: string];

export interface LearnThemeDef {
  name: string;
  short: string;
  brand: string;
  home: string;
  nav: ThemeNavItem[];
}

export interface ModuleFlags {
  core?: boolean;
  optional?: boolean;
  freq?: string;
}

export interface LearnMeta {
  moduleFlags: Record<string, ModuleFlags>;
  phases: PhaseBase[];
  practiceToModules: Record<string, number[]>;
}

export interface PhaseBase {
  id: string;
  name: string;
  tag: string;
  color: string;
  countable: boolean;
  modules: number[];
}

export interface NotesPhase {
  id: string;
  name: string;
  tag: string;
  color: string;
  countable: boolean;
  modules: NoteEntry[];
}

export interface NoteEntry {
  n: number;
  title: string;
  rel: string;
  url: string | null;
  phase: string;
  phase_color: string;
  current?: boolean;
}

export interface TotalsPayload {
  core: number;
  notes: number;
  practice: number;
  algo_total: number;
  agent_quiz_ids: string[];
  core_mods: number[];
}

export interface TrackSourceDoc {
  badge: string;
  desc: string;
  path: string;
}

export interface TrackSource {
  title: string;
  summary: string;
  status: string;
  outDir: string;
  rhythm?: string;
  theme: string;
  docs: TrackSourceDoc[];
  quizzes: string[];
}

export interface DirTopEntry {
  name: string;
  path: string;
  url: string;
  title: string;
  is_dir: boolean;
}

export type TopicItem =
  | { type: 'doc'; rel: string; title: string; url: string; badge?: string; desc?: string; n?: number }
  | { type: 'quiz'; id: string; title: string; count: number; url: string; note?: string }
  | { type: 'link'; label: string; url: string };

export interface TopicSubMeta {
  status?: string;
  outDir?: string;
  rhythm?: string;
}

export interface TopicSub {
  id: string;
  title: string;
  desc?: string;
  color?: string;
  meta?: TopicSubMeta;
  items: TopicItem[];
}

export interface LearnBootstrap {
  themes: Record<LearnThemeId, LearnThemeDef>;
  current_theme: LearnThemeId;
  meta: LearnMeta;
  tracks: Record<string, TrackSource>;
  totals: TotalsPayload;
  notes_tree: NotesPhase[];
  topic_tree: Record<string, TopicSub[]>;
  dirs: DirTopEntry[];
}

export interface FlowStep {
  n: number | string;
  step: string;
  what: string;
  out: string;
  files: Array<{ label: string; url: string | null }>;
}

export interface HomePhaseModule extends NoteEntry {
  core: boolean;
  optional: boolean;
  freq: string;
}

export interface HomePhase {
  id: string;
  name: string;
  tag: string;
  color: string;
  countable: boolean;
  modules: HomePhaseModule[];
}

export interface FreqModule {
  freq: string;
  question: string;
  modules: number[];
  links: Array<{ label: string; url: string | null }>;
}

export interface AgentHomePayload {
  theme: 'agent';
  totals: TotalsPayload;
  core_mods: number[];
  agent_quiz_ids: string[];
  flow_steps: FlowStep[];
  phases: HomePhase[];
  freq_modules: FreqModule[];
  note_urls: Record<string, string>;
}

export interface AlgoChapter {
  title: string;
  rel: string;
  url: string;
}

export interface AlgoHomePayload {
  theme: 'algo';
  chapters: AlgoChapter[];
  readme_url: string;
  problem_count: number;
}

export interface TrackDocPayload {
  title: string;
  url: string | null;
  rel: string;
  badge: string;
  desc: string;
}

export interface QuizSummary {
  id: string;
  module: string;
  note: string;
  count: number;
}

export interface TrackPayload {
  slug: string;
  title: string;
  summary: string;
  status: string;
  outDir: string;
  rhythm: string;
  docs: TrackDocPayload[];
  quizzes: QuizSummary[];
}

export interface TracksHomePayload {
  theme: 'rn' | 'interview';
  tracks: TrackPayload[];
}

export type LearnHomePayload = AgentHomePayload | AlgoHomePayload | TracksHomePayload;

export interface DocHeading {
  level: number;
  text: string;
  slug: string;
}

export interface DocCrumb {
  label: string;
  url: string | null;
}

export interface DocSibling {
  rel: string;
  title: string;
  url: string;
  current: boolean;
}

export interface DocPrevNext {
  rel: string;
  title: string;
  url: string;
}

export interface NoteTogglePayload {
  type: 'note';
  mod: number;
  countable: boolean;
}

export interface PracticeTogglePayload {
  type: 'practice';
  slug: string;
  links: Record<'starter' | 'solution' | 'tests', string>;
}

export type DocToggles = NoteTogglePayload | PracticeTogglePayload | null;

export interface DocSubTopic {
  theme: string;
  id: string;
  title: string;
}

export interface LearnDocPayload {
  rel: string;
  title: string;
  fm: Record<string, string> | null;
  html: string;
  headings: DocHeading[];
  siblings: NotesPhase[] | DocSibling[];
  crumbs: DocCrumb[];
  prev: DocPrevNext | null;
  next: DocPrevNext | null;
  raw_url: string;
  toggles: DocToggles;
  quizzes?: QuizSummary[];
  sub_topic?: DocSubTopic | null;
  page_key: string;
  section: string;
}

export interface LearnDirPayload {
  dir: string;
  items: DirTopEntry[];
}

export interface RouteModule {
  n: number;
  title: string;
  focus: string;
  practice: string;
  standard: string;
  phase: string;
  phase_color: string;
  phase_name: string;
  core: boolean;
  optional: boolean;
  freq: string;
  note_rel: string;
  url: string | null;
  practices: string[];
  materials: Array<{ label: string; url: string | null }>;
  quiz: QuizSummary | null;
}

export interface LearnRoutePayload {
  phases: PhaseBase[];
  modules: Record<string, RouteModule>;
  quizzes_by_mod: Record<string, QuizSummary>;
  note_urls: Record<string, string>;
}

export interface LibraryLocalRef {
  path: string;
  rel: string;
  url: string | null;
  exists: boolean;
  is_dir: boolean;
}

export interface LibraryEntry {
  cat: string;
  category: string;
  section: string;
  name: string;
  type: string;
  online: Array<{ label: string; url: string | null }>;
  local: LibraryLocalRef[];
  local_text: string;
  usage: string;
  note?: string;
  module?: string;
}

export interface LibraryPayload {
  categories: Array<{ title: string; tables: Array<{ title: string; rows: LibraryEntry[] }> }>;
  entries: LibraryEntry[];
  count: number;
}

export interface QuizTrackGroup {
  slug: string;
  title: string;
  summary: string;
  status: string;
  outDir: string;
  quizzes: QuizSummary[];
}

export interface QuizGroup {
  id: string;
  title: string;
  desc?: string;
  quizzes: QuizSummary[];
}

export interface QuizzesPayload {
  theme: LearnThemeId;
  tracks: QuizTrackGroup[];
  quizzes: QuizSummary[];
  ungrouped: QuizSummary[];
  groups?: QuizGroup[];
}

export interface QuizQuestion {
  q: string;
  options: string[];
  answer: number;
  explain: string;
  ref: string;
}

export interface QuizDetail {
  id: string;
  module: string;
  note: string;
  note_rel: string | null;
  note_title: string | null;
  questions: QuizQuestion[];
  theme?: string;
}

export interface SearchEntry {
  p: string;
  t: string;
  h: string;
  a: string;
  x: string;
}

export const learnApi = {
  bootstrap: () => fetchJson<LearnBootstrap>('/api/learn/bootstrap'),
  home: (theme: LearnThemeId) => fetchJson<LearnHomePayload>(`/api/learn/home${qs({ theme })}`),
  doc: (path: string) => fetchJson<LearnDocPayload>(`/api/learn/doc${qs({ path })}`),
  dir: (path: string) => fetchJson<LearnDirPayload>(`/api/learn/dir${qs({ path })}`),
  route: () => fetchJson<LearnRoutePayload>('/api/learn/route'),
  library: () => fetchJson<LibraryPayload>('/api/learn/library'),
  quizzes: (theme: LearnThemeId) => fetchJson<QuizzesPayload>(`/api/learn/quizzes${qs({ theme })}`),
  quiz: (qid: string) => fetchJson<QuizDetail>(`/api/learn/quiz/${encodeURIComponent(qid)}`),
  searchIndex: () => fetchJson<SearchEntry[]>('/api/learn/search-index'),
  setTheme: (theme: LearnThemeId) =>
    fetchJson<{ ok: boolean; theme: LearnThemeId }>('/api/learn/theme', {
      method: 'POST',
      body: JSON.stringify({ theme }),
    }),
};

/* ---------- Algo API ---------- */

export interface AlgoProblemSummary {
  id: string;
  title: string;
  difficulty: 'E' | 'M' | 'H' | string;
  chapter: string;
  lc: number | string;
  url: string;
  hot?: boolean;
}

export interface AlgoProblemDetail extends AlgoProblemSummary {
  statement?: string;
  solution?: string;
  starters?: Record<string, string>;
  [key: string]: unknown;
}

export interface AlgoRunResult {
  ok?: boolean;
  stage?: string;
  error?: string;
  stdout?: string;
  tb?: string;
  results?: Array<{ name: string; ok: boolean; hint?: string }>;
}

export const algoApi = {
  problems: () => fetchJson<{ problems: AlgoProblemSummary[] }>('/api/algo/problems'),
  problem: (id: string) => fetchJson<AlgoProblemDetail>(`/api/algo/problem${qs({ id })}`),
  run: (body: { id: string; lang: string; code: string }) =>
    fetchJson<AlgoRunResult>('/api/algo/run', { method: 'POST', body: JSON.stringify(body) }),
};

/* ---------- Jobs API ---------- */

export interface JobItem {
  k: string;
  title: string;
  company: string;
  location?: string;
  salary?: string;
  source?: string;
  url?: string;
  track?: string;
  publish_time?: string;
  first_seen?: string;
  status?: string;
  fav?: number;
  note?: string;
  match?: number;
  match_hits?: string[];
  tracked?: number;
  round_label?: string;
  next_action?: string;
  [key: string]: unknown;
}

export interface JobsListPayload {
  total: number;
  page: number;
  items: JobItem[];
}

export interface JobsFilters {
  source?: string;
  q?: string;
  city?: string;
  fav?: number;
  days?: number;
  track?: string;
  status?: string;
  page?: number;
  size?: number;
  sort?: string;
  min_match?: number;
}

export const jobsApi = {
  list: (filters: JobsFilters = {}) => fetchJson<JobsListPayload>(`/api/jobs${qs({ ...filters })}`),
  detail: (k: string) => fetchJson<JobItem>(`/api/job${qs({ k })}`),
  setFav: (k: string, fav: number, note = '') =>
    fetchJson<{ ok: boolean }>('/api/fav', { method: 'POST', body: JSON.stringify({ k, fav, note }) }),
  setStatus: (k: string, status: string) =>
    fetchJson<{ ok: boolean }>('/api/status', { method: 'POST', body: JSON.stringify({ k, status }) }),
  config: () => fetchJson<Record<string, unknown>>('/api/config'),
  sourceHealth: () => fetchJson<Record<string, unknown>>('/api/source_health'),
  sources: () => fetchJson<Record<string, unknown>>('/api/sources'),
  stats: () => fetchJson<Record<string, unknown>>('/api/stats'),
  collect: (body: Record<string, unknown> = {}) =>
    fetchJson<Record<string, unknown>>('/api/harvest', { method: 'POST', body: JSON.stringify(body) }),
  collectStatus: () => fetchJson<Record<string, unknown>>('/api/harvest/status'),
  createJd: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/jd', { method: 'POST', body: JSON.stringify(body) }),
  updateJd: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/jd/update', { method: 'POST', body: JSON.stringify(body) }),
  deleteJd: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/jd/delete', { method: 'POST', body: JSON.stringify(body) }),
  evalJob: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/eval', { method: 'POST', body: JSON.stringify(body) }),
  evalStatus: () => fetchJson<Record<string, unknown>>('/api/eval/status'),
};

/* ---------- Studio API ---------- */

export interface StudioFilePayload {
  ok: boolean;
  path: string;
  content: string;
  mtime: number;
}

export const studioApi = {
  prompts: (params: Record<string, string> = {}) =>
    fetchJson<Record<string, unknown>>(`/api/studio/prompts${qs(params)}`),
  generatePrompt: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/studio/prompts', { method: 'POST', body: JSON.stringify(body) }),
  preview: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/studio/preview', { method: 'POST', body: JSON.stringify(body) }),
  import: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/studio/import', { method: 'POST', body: JSON.stringify(body) }),
  clip: (body: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>('/api/studio/clip', { method: 'POST', body: JSON.stringify(body) }),
  file: (path: string) => fetchJson<StudioFilePayload>(`/api/studio/file${qs({ path })}`),
  saveFile: (path: string, content: string) =>
    fetchJson<Record<string, unknown>>('/api/studio/file', { method: 'PUT', body: JSON.stringify({ path, content }) }),
  uploadImage: (docRel: string, file: File) => {
    const form = new FormData();
    form.set('doc_rel', docRel);
    form.set('file', file);
    return fetchJson<Record<string, unknown>>('/api/studio/upload-image', { method: 'POST', body: form });
  },
  inbox: () => fetchJson<Record<string, unknown>>('/api/studio/inbox'),
  addInbox: (text: string) =>
    fetchJson<Record<string, unknown>>('/api/studio/inbox', { method: 'POST', body: JSON.stringify({ text }) }),
};

/* ---------- JD Tracking API (/api/track/*) ---------- */

export interface TrackStatusOption {
  value: string;
  label: string;
}

export interface TrackProfile {
  k?: string;
  tracked?: number;
  round_label?: string;
  priority?: number;
  applied_at?: string;
  channel?: string;
  hr_name?: string;
  hr_contact?: string;
  expected_salary?: string;
  offered_salary?: string;
  out_dir?: string;
  track_slug?: string;
  next_action?: string;
  next_action_at?: string;
  summary?: string;
  created_at?: string;
  updated_at?: string;
}

export interface TrackedJobItem extends JobItem {
  priority?: number;
  applied_at?: string;
  channel?: string;
  hr_name?: string;
  hr_contact?: string;
  expected_salary?: string;
  offered_salary?: string;
  out_dir?: string;
  track_slug?: string;
  next_action_at?: string;
  summary?: string;
  updated_at?: string;
  email_count?: number;
  upcoming_count?: number;
  next_schedule_at?: string;
  mock_count?: number;
  mock_solid_count?: number;
  research_count?: number;
  study_count?: number;
}

export interface TrackListPayload {
  ok: boolean;
  items: TrackedJobItem[];
  status_counts: Record<string, number>;
  upcoming_schedules: TrackSchedule[];
  statuses: TrackStatusOption[];
}

export interface TrackEvent {
  id: number;
  job_k: string;
  event_type: string;
  title: string;
  body?: string;
  event_at?: string;
  created_at?: string;
}

export interface TrackEmail {
  id: number;
  job_k: string;
  direction: string;
  sent_at?: string;
  sender?: string;
  recipient?: string;
  subject?: string;
  summary?: string;
  body?: string;
  attachments?: string;
  source_file?: string;
  created_at?: string;
  updated_at?: string;
}

export interface TrackEmailParsed {
  sender?: string;
  recipient?: string;
  subject?: string;
  sent_at?: string;
  body?: string;
  attachments?: string[] | string;
  direction_guess?: string;
}

export interface TrackSchedule {
  id: number;
  job_k?: string;
  kind: string;
  title: string;
  start_at: string;
  end_at?: string;
  timezone?: string;
  location_or_link?: string;
  interviewer?: string;
  status?: string;
  prep_note?: string;
  feedback?: string;
  company?: string;
  job_title?: string;
  created_at?: string;
  updated_at?: string;
}

export interface TrackMockQuestion {
  id: number;
  job_k: string;
  category: string;
  difficulty: string;
  question: string;
  intent?: string;
  reference_answer?: string;
  follow_ups?: string;
  my_answer?: string;
  mastery?: string;
  source?: string;
  created_at?: string;
  updated_at?: string;
}

export interface TrackArtifact {
  id: number;
  job_k: string;
  kind: string;
  title?: string;
  summary?: string;
  content_md?: string;
  meta_json?: string;
  file_path?: string;
  learn_url?: string;
  created_at?: string;
  updated_at?: string;
}

export interface TrackAiRun {
  id: string;
  job_k: string;
  task_kind: string;
  engine: string;
  model?: string;
  status: string;
  prompt_preview?: string;
  recent_steps?: string;
  raw_output?: string;
  result_summary?: string;
  error?: string;
  started_at?: string;
  finished_at?: string;
}

export interface TrackOutFile {
  name: string;
  kind: string;
  size: number;
  mtime: string;
}

export interface TrackOutDir {
  slug: string;
  exists: boolean;
  files: TrackOutFile[];
}

export interface TrackOutDirCandidate {
  slug: string;
  file_count: number;
  has_jd_zh: boolean;
  has_email: boolean;
  has_resume_pdf: boolean;
}

export interface InterviewTrackDoc {
  path?: string;
  url?: string | null;
  title?: string;
  badge?: string;
  desc?: string;
  [key: string]: unknown;
}

export interface InterviewTrack {
  slug: string;
  title?: string;
  summary?: string;
  status?: string;
  theme?: string;
  docs?: InterviewTrackDoc[];
  quizzes?: string[];
  quiz_links?: Array<{ id: string; url: string }>;
  [key: string]: unknown;
}

export interface TrackDetailPayload {
  ok: boolean;
  job: JobItem;
  tracking: TrackProfile;
  events: TrackEvent[];
  emails: TrackEmail[];
  schedules: TrackSchedule[];
  mock_questions: TrackMockQuestion[];
  artifacts: TrackArtifact[];
  ai_runs: TrackAiRun[];
  out: TrackOutDir;
  suggested_out_dir: string;
  out_dir_candidates: TrackOutDirCandidate[];
  interview_track: InterviewTrack | null;
  available_tracks: InterviewTrack[];
  statuses: TrackStatusOption[];
}

export interface TrackAiModel {
  id: string;
  name?: string;
  family?: string;
  variantLabel?: string;
  costTier?: string;
}

export interface TrackAiEngine {
  id: string;
  label: string;
  online: boolean;
  installed?: boolean;
  configured?: boolean;
  default_model?: string;
  model?: string;
  base_url?: string;
  models?: TrackAiModel[];
  error?: string;
}

export interface TrackAiEnginesPayload {
  ok: boolean;
  engines: TrackAiEngine[];
  task_kinds: string[];
}

export interface TrackAiRunPayload {
  ok: boolean;
  run: TrackAiRun | null;
  import?: Record<string, unknown>;
  error?: string;
}

export interface TrackPromptPayload {
  ok: boolean;
  prompt: string;
  kind: string;
  title?: string;
  out_dir?: string;
  warnings?: string[];
  error?: string;
}

export const trackApi = {
  list: (filters: { status?: string; priority?: string | number; q?: string } = {}) =>
    fetchJson<TrackListPayload>(`/api/track/list${qs({ ...filters })}`),
  detail: (k: string) => fetchJson<TrackDetailPayload>(`/api/track/detail${qs({ k })}`),
  upsert: (body: { k: string } & Partial<TrackProfile> & { status?: string }) =>
    fetchJson<{ ok: boolean; tracking: TrackProfile; status: string }>('/api/track/upsert', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  untrack: (k: string) =>
    fetchJson<{ ok: boolean }>('/api/track/untrack', { method: 'POST', body: JSON.stringify({ k }) }),
  addEvent: (body: { k: string; event_type: string; title: string; body?: string; event_at?: string }) =>
    fetchJson<{ ok: boolean; id: number }>('/api/track/events', { method: 'POST', body: JSON.stringify(body) }),
  deleteEvent: (id: number) =>
    fetchJson<{ ok: boolean }>('/api/track/events/delete', { method: 'POST', body: JSON.stringify({ id }) }),
  addEmail: (body: Record<string, unknown>) =>
    fetchJson<{ ok: boolean; id: number; parsed?: TrackEmailParsed }>('/api/track/emails', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  deleteEmail: (id: number) =>
    fetchJson<{ ok: boolean }>('/api/track/emails/delete', { method: 'POST', body: JSON.stringify({ id }) }),
  parseEmail: (raw_text: string) =>
    fetchJson<{ ok: boolean; parsed: TrackEmailParsed }>('/api/track/emails/parse', {
      method: 'POST',
      body: JSON.stringify({ raw_text }),
    }),
  importOutEmails: (k: string, slug?: string) =>
    fetchJson<{ ok: boolean; slug?: string; imported?: Array<{ id: number; file: string; subject: string }>; skipped?: string[]; error?: string }>(
      '/api/track/emails/import-out',
      { method: 'POST', body: JSON.stringify({ k, slug }) },
    ),
  schedules: (k?: string) => fetchJson<{ ok: boolean; items: TrackSchedule[] }>(`/api/track/schedules${qs({ k })}`),
  upsertSchedule: (body: Record<string, unknown>) =>
    fetchJson<{ ok: boolean; id: number }>('/api/track/schedules', { method: 'POST', body: JSON.stringify(body) }),
  deleteSchedule: (id: number) =>
    fetchJson<{ ok: boolean }>('/api/track/schedules/delete', { method: 'POST', body: JSON.stringify({ id }) }),
  upsertMock: (body: Record<string, unknown>) =>
    fetchJson<{ ok: boolean; id: number }>('/api/track/mock', { method: 'POST', body: JSON.stringify(body) }),
  deleteMock: (id: number) =>
    fetchJson<{ ok: boolean }>('/api/track/mock/delete', { method: 'POST', body: JSON.stringify({ id }) }),
  mockFromResearch: (k: string, artifact_id?: number) =>
    fetchJson<Record<string, unknown>>('/api/track/mock/from-research', {
      method: 'POST',
      body: JSON.stringify({ k, artifact_id }),
    }),
  addArtifact: (body: Record<string, unknown>) =>
    fetchJson<{ ok: boolean; id: number }>('/api/track/artifacts', { method: 'POST', body: JSON.stringify(body) }),
  deleteArtifact: (id: number) =>
    fetchJson<{ ok: boolean }>('/api/track/artifacts/delete', { method: 'POST', body: JSON.stringify({ id }) }),
  saveArtifactToLearn: (id: number) =>
    fetchJson<{ ok: boolean; file_path?: string; learn_url?: string; error?: string }>('/api/track/artifacts/save-to-learn', {
      method: 'POST',
      body: JSON.stringify({ id }),
    }),
  outFile: (slug: string, file: string) =>
    fetchJson<{ ok: boolean; name: string; kind: string; content: string }>(`/api/track/out-file${qs({ slug, file })}`),
  aiEngines: () => fetchJson<TrackAiEnginesPayload>('/api/track/ai/engines'),
  aiPrompt: (k: string, kind: string, custom_focus = '') =>
    fetchJson<TrackPromptPayload>('/api/track/ai/prompt', {
      method: 'POST',
      body: JSON.stringify({ k, kind, custom_focus }),
    }),
  aiRun: (body: { k: string; kind: string; engine?: string; model?: string; effort?: string; custom_focus?: string }) =>
    fetchJson<TrackAiRunPayload>('/api/track/ai/run', { method: 'POST', body: JSON.stringify(body) }),
  getAiRun: (id: string) => fetchJson<TrackAiRunPayload>(`/api/track/ai/run${qs({ id })}`),
  stopAiRun: (id: string) =>
    fetchJson<TrackAiRunPayload>('/api/track/ai/stop', { method: 'POST', body: JSON.stringify({ id }) }),
  importAiOutput: (body: { k?: string; kind?: string; id?: string; raw_text?: string }) =>
    fetchJson<Record<string, unknown>>('/api/track/ai/import', { method: 'POST', body: JSON.stringify(body) }),
};

export function icsUrl(k?: string) {
  return `/api/track/schedules.ics${qs({ k })}`;
}

export function outFileUrl(slug: string, file: string) {
  return `/api/track/out-file${qs({ slug, file })}`;
}
