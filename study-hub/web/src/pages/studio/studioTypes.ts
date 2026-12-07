import { ApiError } from '@/lib/api';

export type StudioPromptKind = 'interview_pack' | 'quiz_only' | 'note_module' | 'algo_problem' | 'article_summary';

export interface StudioPromptKindMeta {
  id: string;
  title: string;
  description: string;
}

export interface StudioAlgorithmChapter {
  slug: string;
  title: string;
  meta_name: string;
  path: string;
}

export interface StudioPromptsPayload {
  ok: boolean;
  kinds: StudioPromptKindMeta[];
  tracks: string[];
  algorithm_chapters: StudioAlgorithmChapter[];
  themes: string[];
  prompts: Record<string, string>;
}

export interface StudioPromptJob {
  k: string;
  title: string | null;
  company: string | null;
}

export interface StudioGeneratedPromptPayload {
  ok: boolean;
  kind: string;
  title: string;
  prompt: string;
  warnings: string[];
  context_doc: string | null;
  job: StudioPromptJob | null;
}

export type StudioDiffAction = 'create' | 'update' | 'unchanged';

export interface StudioFileDiff {
  path: string;
  action: StudioDiffAction;
  lines_before: number;
  lines_after: number;
  diff: string;
  preview_type: 'markdown' | 'json' | 'code' | string;
}

export interface StudioRegisterPreview {
  track?: {
    slugs: string[];
    readme_missing_docs: string[];
  };
  quiz_track?: {
    track: string | null;
    quizzes: string[];
  };
  module_meta?: {
    keys: string[];
  };
  manifest?: boolean;
}

export interface StudioPreviewStats {
  files: number;
  create: number;
  update: number;
  unchanged: number;
  errors: number;
  warnings: number;
}

export interface StudioPreviewPayload {
  ok: boolean;
  detected_kind: string;
  summary: string;
  stats?: StudioPreviewStats;
  files_diff: StudioFileDiff[];
  register_preview: StudioRegisterPreview;
  errors: string[];
  warnings: string[];
}

export interface StudioCheckSummary {
  text: string;
  errors: number;
  warnings?: string[];
  written?: number;
  registries?: number;
  dry_run?: boolean;
}

export interface StudioImportPayload {
  ok: boolean;
  written_files: string[];
  updated_registries: string[];
  check_summary: StudioCheckSummary;
  links: string[];
  errors?: string[];
  warnings?: string[];
  preview?: StudioPreviewPayload;
}

export interface StudioClipPayload {
  ok: boolean;
  rel_path: string;
  title: string;
  preview_md: string;
  error?: string;
}

export interface StudioInboxPayload {
  ok: boolean;
  path: string;
  content: string;
  items: string[];
}

export interface StudioAddInboxPayload {
  ok: boolean;
  path: string;
  added: string[];
  content: string;
}

export interface StudioSaveFilePayload {
  ok: boolean;
  path: string;
  bytes: number;
  mtime: number;
}

export interface StudioUploadImagePayload {
  ok: boolean;
  path: string;
  rel_markdown_path: string;
  url: string;
  markdown: string;
}

export const STUDIO_PROMPT_KINDS: StudioPromptKind[] = ['interview_pack', 'quiz_only', 'note_module', 'algo_problem', 'article_summary'];

export const FALLBACK_PROMPT_META: Record<StudioPromptKind, StudioPromptKindMeta> = {
  interview_pack: {
    id: 'interview_pack',
    title: '岗位面试备战包',
    description: '一份 11-interview 讲义 + 一套 06-quiz 自测 + tracks.json 注册',
  },
  quiz_only: {
    id: 'quiz_only',
    title: '单套选择题自测',
    description: '基于既有讲义或给定资料生成 06-quiz JSON，可挂到已有面试 track',
  },
  note_module: {
    id: 'note_module',
    title: '学习讲义/模块笔记',
    description: '生成 02-notes 或 09-general 下的 Markdown 讲义，可合并模块元数据',
  },
  algo_problem: {
    id: 'algo_problem',
    title: '算法判题新题',
    description: '生成 meta.json/cases.json/三语言 starter 的 08-algorithm 判题目录',
  },
  article_summary: {
    id: 'article_summary',
    title: '文章精读摘要',
    description: '把文章资料转成结构化中文精读 Markdown，并可登记到 MANIFEST',
  },
};

export function isStudioPromptKind(value: string | null | undefined): value is StudioPromptKind {
  return Boolean(value && (STUDIO_PROMPT_KINDS as string[]).includes(value));
}

function stringsFromUnknown(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

export function previewFailure(error: unknown): StudioPreviewPayload {
  let message = error instanceof Error ? error.message : String(error);
  let errors = [message];
  if (error instanceof ApiError && error.payload && typeof error.payload === 'object' && !Array.isArray(error.payload)) {
    const payload = error.payload as Record<string, unknown>;
    const payloadErrors = stringsFromUnknown(payload.errors);
    if (payloadErrors.length) errors = payloadErrors;
    else if (typeof payload.error === 'string') errors = [payload.error];
    message = errors[0] || message;
  }
  return {
    ok: false,
    detected_kind: 'unparsed',
    summary: message,
    files_diff: [],
    register_preview: {},
    errors,
    warnings: [],
  };
}
