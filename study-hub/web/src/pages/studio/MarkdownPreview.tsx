import { Fragment, type ReactNode } from 'react';
import { cn } from '@/lib/utils';
import { markdownResourceUrl } from './studioUtils';

interface MarkdownPreviewProps {
  markdown: string;
  basePath?: string;
  className?: string;
}

function stripFrontmatter(markdown: string) {
  const lines = markdown.replace(/\r\n/g, '\n').split('\n');
  if (lines[0]?.trim() !== '---') return lines;
  for (let i = 1; i < Math.min(lines.length, 80); i += 1) {
    if (lines[i]?.trim() === '---') return lines.slice(i + 1);
  }
  return lines;
}

function safeHref(url: string) {
  const value = url.trim();
  if (/^(javascript|vbscript):/i.test(value)) return null;
  return value;
}

function parseLinkToken(token: string) {
  const match = token.match(/^(!?)\[([^\]\n]*)\]\(([^\s)\n]+)(?:\s+"([^"\n]*)")?\)$/);
  if (!match) return null;
  return { image: match[1] === '!', label: match[2] || '', url: match[3] || '', title: match[4] || '' };
}

function renderInline(text: string, keyBase: string, basePath?: string): ReactNode[] {
  const pattern = /(!?\[[^\]\n]*\]\([^\)\n]+\)|`[^`\n]+`|\*\*[^*\n]+\*\*|__[^_\n]+__|\*[^*\n]+\*)/g;
  const nodes: ReactNode[] = [];
  let cursor = 0;
  let index = 0;
  for (const match of text.matchAll(pattern)) {
    const token = match[0];
    const at = match.index ?? 0;
    if (at > cursor) nodes.push(<Fragment key={`${keyBase}-t${index}`}>{text.slice(cursor, at)}</Fragment>);
    const key = `${keyBase}-x${index}`;
    const link = token.startsWith('![') || token.startsWith('[') ? parseLinkToken(token) : null;
    if (link?.image) {
      const src = markdownResourceUrl(link.url, basePath);
      nodes.push(
        <img key={key} src={src} alt={link.label} title={link.title || undefined} className="my-2 max-w-full rounded-lg border border-line bg-surface" loading="lazy" />,
      );
    } else if (link) {
      const href = safeHref(markdownResourceUrl(link.url, basePath));
      nodes.push(
        href ? (
          <a key={key} href={href} title={link.title || undefined} className="font-medium text-accent underline decoration-accent/35 underline-offset-3 hover:decoration-accent" target={/^https?:/i.test(href) ? '_blank' : undefined} rel={/^https?:/i.test(href) ? 'noreferrer' : undefined}>
            {renderInline(link.label || link.url, `${key}-in`, basePath)}
          </a>
        ) : (
          <Fragment key={key}>{link.label}</Fragment>
        ),
      );
    } else if (token.startsWith('`')) {
      nodes.push(<code key={key} className="rounded border border-line bg-code px-1 py-0.5 font-mono text-[0.86em] text-accent">{token.slice(1, -1)}</code>);
    } else if (token.startsWith('**') || token.startsWith('__')) {
      nodes.push(<strong key={key} className="font-semibold text-foreground">{renderInline(token.slice(2, -2), `${key}-b`, basePath)}</strong>);
    } else if (token.startsWith('*')) {
      nodes.push(<em key={key}>{renderInline(token.slice(1, -1), `${key}-i`, basePath)}</em>);
    } else {
      nodes.push(<Fragment key={key}>{token}</Fragment>);
    }
    cursor = at + token.length;
    index += 1;
  }
  if (cursor < text.length) nodes.push(<Fragment key={`${keyBase}-tail`}>{text.slice(cursor)}</Fragment>);
  return nodes;
}

function fenceMatch(line: string) {
  return line.match(/^\s*```([^`]*)\s*$/);
}

function headingMatch(line: string) {
  return line.match(/^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
}

function hrMatch(line: string) {
  return /^\s{0,3}(?:-\s*){3,}$/.test(line) || /^\s{0,3}(?:\*\s*){3,}$/.test(line) || /^\s{0,3}(?:_\s*){3,}$/.test(line);
}

function listMatch(line: string) {
  const unordered = line.match(/^\s{0,3}[-+*]\s+(.+)$/);
  if (unordered) return { ordered: false, body: unordered[1] };
  const ordered = line.match(/^\s{0,3}\d+[.)]\s+(.+)$/);
  if (ordered) return { ordered: true, body: ordered[1] };
  return null;
}

function splitTableRow(line: string) {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return trimmed.split('|').map((cell) => cell.trim());
}

function tableSeparatorMatch(line: string) {
  if (!line.includes('|')) return false;
  const cells = splitTableRow(line);
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell.replace(/\s/g, '')));
}

function tableStart(lines: string[], index: number) {
  return index + 1 < lines.length && lines[index].includes('|') && tableSeparatorMatch(lines[index + 1]);
}

function startsBlock(lines: string[], index: number) {
  const line = lines[index] || '';
  return Boolean(fenceMatch(line) || headingMatch(line) || hrMatch(line) || listMatch(line) || /^\s{0,3}>/.test(line) || tableStart(lines, index));
}

function renderTable(lines: string[], start: number, keyBase: string, basePath?: string) {
  const headers = splitTableRow(lines[start]);
  const rows: string[][] = [];
  let index = start + 2;
  while (index < lines.length && lines[index].trim() && lines[index].includes('|')) {
    rows.push(splitTableRow(lines[index]));
    index += 1;
  }
  const width = Math.max(headers.length, ...rows.map((row) => row.length), 1);
  const normalize = (row: string[]) => Array.from({ length: width }, (_, i) => row[i] || '');
  const node = (
    <div key={keyBase} className="my-4 overflow-x-auto rounded-lg border border-line">
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="bg-elevated">
            {normalize(headers).map((cell, i) => <th key={`${keyBase}-h${i}`} className="border-b border-line px-3 py-2 text-left font-semibold text-foreground">{renderInline(cell, `${keyBase}-h${i}`, basePath)}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={`${keyBase}-r${rowIndex}`} className="odd:bg-surface even:bg-elevated/45">
              {normalize(row).map((cell, cellIndex) => <td key={`${keyBase}-r${rowIndex}c${cellIndex}`} className="border-b border-line px-3 py-2 align-top text-secondary last:border-b-0">{renderInline(cell, `${keyBase}-r${rowIndex}c${cellIndex}`, basePath)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  return { node, next: index };
}

function taskParts(body: string) {
  const match = body.match(/^\[( |x|X)\]\s+([\s\S]*)$/);
  if (!match) return null;
  return { checked: match[1].toLowerCase() === 'x', body: match[2] };
}

function renderBlocks(lines: string[], basePath: string | undefined, keyBase: string): ReactNode[] {
  const out: ReactNode[] = [];
  let index = 0;
  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    const fence = fenceMatch(line);
    if (fence) {
      const language = (fence[1] || '').trim();
      const codeLines: string[] = [];
      index += 1;
      while (index < lines.length && !fenceMatch(lines[index])) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;
      out.push(
        <div key={`${keyBase}-code${index}`} className="my-4 overflow-hidden rounded-lg border border-line bg-code">
          {language && <div className="border-b border-line px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.14em] text-muted">{language}</div>}
          <pre className="overflow-x-auto p-3 font-mono text-xs leading-6 text-secondary"><code>{codeLines.join('\n')}</code></pre>
        </div>,
      );
      continue;
    }

    const heading = headingMatch(line);
    if (heading) {
      const level = heading[1].length;
      const content = renderInline(heading[2], `${keyBase}-h${index}`, basePath);
      const classes: Record<number, string> = {
        1: 'mb-4 mt-2 text-2xl font-semibold tracking-tight text-foreground',
        2: 'mb-3 mt-6 border-b border-line pb-2 text-xl font-semibold tracking-tight text-foreground',
        3: 'mb-2 mt-5 text-lg font-semibold text-foreground',
        4: 'mb-2 mt-4 text-base font-semibold text-foreground',
        5: 'mb-1.5 mt-4 text-sm font-semibold text-foreground',
        6: 'mb-1.5 mt-3 text-xs font-semibold uppercase tracking-wide text-secondary',
      };
      const Tag = `h${level}` as 'h1' | 'h2' | 'h3' | 'h4' | 'h5' | 'h6';
      out.push(<Tag key={`${keyBase}-hd${index}`} className={classes[level]}>{content}</Tag>);
      index += 1;
      continue;
    }

    if (hrMatch(line)) {
      out.push(<hr key={`${keyBase}-hr${index}`} className="my-6 border-line" />);
      index += 1;
      continue;
    }

    if (tableStart(lines, index)) {
      const table = renderTable(lines, index, `${keyBase}-table${index}`, basePath);
      out.push(table.node);
      index = table.next;
      continue;
    }

    if (/^\s{0,3}>/.test(line)) {
      const quoteLines: string[] = [];
      while (index < lines.length && /^\s{0,3}>/.test(lines[index])) {
        quoteLines.push(lines[index].replace(/^\s{0,3}>\s?/, ''));
        index += 1;
      }
      out.push(
        <blockquote key={`${keyBase}-q${index}`} className="my-4 rounded-r-lg border-l-2 border-accent bg-accent/5 px-4 py-2 text-secondary">
          {renderBlocks(quoteLines, basePath, `${keyBase}-q${index}`)}
        </blockquote>,
      );
      continue;
    }

    const firstList = listMatch(line);
    if (firstList) {
      const ordered = firstList.ordered;
      const items: string[] = [];
      while (index < lines.length) {
        const item = listMatch(lines[index]);
        if (!item || item.ordered !== ordered) break;
        items.push(item.body);
        index += 1;
      }
      const ListTag = ordered ? 'ol' : 'ul';
      out.push(
        <ListTag key={`${keyBase}-l${index}`} className={cn('my-3 space-y-1.5 pl-5 text-secondary', ordered ? 'list-decimal' : 'list-disc')}>
          {items.map((item, itemIndex) => {
            const task = taskParts(item);
            return (
              <li key={`${keyBase}-li${index}-${itemIndex}`} className="pl-1 leading-7 marker:text-muted">
                {task && <span className={cn('mr-2 inline-flex h-3.5 w-3.5 translate-y-0.5 items-center justify-center rounded-sm border', task.checked ? 'border-accent bg-accent text-accent-fg' : 'border-line-strong')} aria-label={task.checked ? '已完成' : '未完成'}>{task.checked ? '✓' : ''}</span>}
                {renderInline(task?.body || item, `${keyBase}-li${index}-${itemIndex}`, basePath)}
              </li>
            );
          })}
        </ListTag>,
      );
      continue;
    }

    const paragraph: string[] = [line];
    index += 1;
    while (index < lines.length && lines[index].trim() && !startsBlock(lines, index)) {
      paragraph.push(lines[index]);
      index += 1;
    }
    out.push(
      <p key={`${keyBase}-p${index}`} className="my-3 whitespace-pre-line leading-7 text-secondary">
        {renderInline(paragraph.join('\n'), `${keyBase}-p${index}`, basePath)}
      </p>,
    );
  }
  return out;
}

export function MarkdownPreview({ markdown, basePath, className }: MarkdownPreviewProps) {
  const lines = stripFrontmatter(markdown || '');
  return <div className={cn('min-w-0 text-sm', className)}>{renderBlocks(lines, basePath, 'md')}</div>;
}
