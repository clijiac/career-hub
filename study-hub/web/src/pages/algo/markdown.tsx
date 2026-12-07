import { Fragment, type ReactNode } from 'react';

/**
 * Minimal markdown renderer for problem statements, mirroring ui/algo.html:
 * fenced code blocks, inline code, **bold**, and line breaks.
 * Output is React nodes — no dangerouslySetInnerHTML.
 */

function renderInline(text: string, keyBase: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const codeSplit = text.split(/`([^`]+)`/);
  codeSplit.forEach((part, i) => {
    if (i % 2 === 1) {
      nodes.push(
        <code key={`${keyBase}-ic${i}`} className="rounded bg-code px-1 py-0.5 font-mono text-[0.85em] text-accent">
          {part}
        </code>,
      );
      return;
    }
    const boldSplit = part.split(/\*\*([^*]+)\*\*/);
    boldSplit.forEach((seg, j) => {
      if (j % 2 === 1) {
        nodes.push(
          <strong key={`${keyBase}-b${i}-${j}`} className="font-semibold text-foreground">
            {seg}
          </strong>,
        );
        return;
      }
      const lines = seg.split('\n');
      lines.forEach((line, k) => {
        if (k > 0) nodes.push(<br key={`${keyBase}-br${i}-${j}-${k}`} />);
        if (line) nodes.push(<Fragment key={`${keyBase}-t${i}-${j}-${k}`}>{line}</Fragment>);
      });
    });
  });
  return nodes;
}

export function renderStatementMarkdown(statement: string): ReactNode[] {
  const blocks = statement.split(/```([\s\S]*?)```/);
  const out: ReactNode[] = [];
  blocks.forEach((block, i) => {
    if (i % 2 === 1) {
      out.push(
        <pre
          key={`pre-${i}`}
          className="my-3 overflow-auto rounded-lg border border-line bg-code p-3 font-mono text-xs leading-relaxed text-secondary"
        >
          <code>{block.trim()}</code>
        </pre>,
      );
    } else if (block) {
      out.push(...renderInline(block, `s${i}`));
    }
  });
  return out;
}
