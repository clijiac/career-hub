import { AlertCircle, Loader2 } from 'lucide-react';
import { cn } from '@/lib/utils';

export function LoadingBlock({ label = '加载中…', className }: { label?: string; className?: string }) {
  return (
    <div className={cn('flex min-h-40 items-center justify-center gap-2 text-sm text-muted', className)}>
      <Loader2 className="h-4 w-4 animate-spin text-accent" />{label}
    </div>
  );
}

export function ErrorBlock({ error, retry }: { error: Error | null; retry?: () => void }) {
  return (
    <div className="mx-auto my-16 max-w-xl rounded-xl border border-red-500/30 bg-red-500/8 p-5 text-sm">
      <div className="flex items-center gap-2 font-medium text-red-500"><AlertCircle className="h-4 w-4" />加载失败</div>
      <p className="mt-2 text-secondary">{error?.message || '未知错误'}</p>
      {retry && <button type="button" className="mt-4 rounded-md border border-line-strong px-3 py-1.5 text-xs hover:bg-elevated" onClick={retry}>重试</button>}
    </div>
  );
}
