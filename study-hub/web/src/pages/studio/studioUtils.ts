import type { LearnBootstrap } from '@/lib/api';

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}

export async function copyText(text: string) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', 'true');
  textarea.style.position = 'fixed';
  textarea.style.left = '-9999px';
  textarea.style.top = '0';
  document.body.appendChild(textarea);
  textarea.select();
  try {
    if (!document.execCommand('copy')) throw new Error('浏览器拒绝了复制操作');
  } finally {
    textarea.remove();
  }
}

export function normalizeEditableRel(path: string | null | undefined) {
  const raw = (path || '').trim().replace(/\\/g, '/').replace(/^\.\//, '');
  if (!raw || raw.includes('..') || raw.startsWith('/')) return null;
  if (raw.toLowerCase().endsWith('.md')) return raw;
  if (raw.startsWith('docs/') && raw.endsWith('.html')) return `${raw.slice('docs/'.length, -'.html'.length)}.md`;
  return null;
}

export function collectEditablePaths(bootstrap: LearnBootstrap | null) {
  const paths = new Set<string>();
  const add = (path: string | null | undefined) => {
    const rel = normalizeEditableRel(path);
    if (rel) paths.add(rel);
  };

  for (const phase of bootstrap?.notes_tree || []) {
    for (const note of phase.modules || []) add(note.rel);
  }
  for (const track of Object.values(bootstrap?.tracks || {})) {
    for (const doc of track.docs || []) add(doc.path);
  }
  add('05-tracking/inbox.md');
  return [...paths].sort((a, b) => a.localeCompare(b, 'zh-CN'));
}

export function formatBytes(bytes: number) {
  if (!Number.isFinite(bytes)) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function formatMtime(mtime: number | null) {
  if (!mtime) return '—';
  return new Date(mtime * 1000).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function studioLinkLabel(link: string) {
  if (link.startsWith('/docs/')) return '去读讲义';
  if (link.startsWith('/quiz/')) return '去刷自测';
  if (link === '/algo/') return '去算法 IDE';
  if (link === '/theme/interview') return '去面试看板';
  if (link === '/theme/rn') return '去 RN 看板';
  if (link === '/theme/agent') return '去 Agent 首页';
  if (link === '/theme/algo') return '去算法首页';
  return '打开结果';
}

export function posixNormalize(path: string) {
  const segments: string[] = [];
  for (const part of path.replace(/\\/g, '/').split('/')) {
    if (!part || part === '.') continue;
    if (part === '..') segments.pop();
    else segments.push(part);
  }
  return segments.join('/');
}

export function markdownResourceUrl(src: string, basePath?: string) {
  const value = src.trim();
  if (!value) return value;
  if (/^(https?:|data:|blob:|mailto:|#)/i.test(value) || value.startsWith('/')) return value;
  const baseDir = basePath ? basePath.split('/').slice(0, -1).join('/') : '';
  const rel = posixNormalize(baseDir ? `${baseDir}/${value}` : value);
  return `/src/${rel.split('/').map(encodeURIComponent).join('/')}`;
}
