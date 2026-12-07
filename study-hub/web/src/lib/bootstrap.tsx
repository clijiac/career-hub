import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react';
import { toast } from 'sonner';
import { learnApi, type LearnBootstrap, type LearnThemeId } from '@/lib/api';
import { useAsyncData } from '@/lib/useAsync';

interface BootstrapContextValue {
  bootstrap: LearnBootstrap | null;
  loading: boolean;
  error: Error | null;
  reload: () => void;
  theme: LearnThemeId;
  selectTheme: (theme: LearnThemeId) => Promise<void>;
}

const BootstrapContext = createContext<BootstrapContextValue | null>(null);

export function BootstrapProvider({ children }: { children: ReactNode }) {
  const { data, loading, error, reload } = useAsyncData(() => learnApi.bootstrap(), []);
  const theme = data?.current_theme || 'agent';

  const selectTheme = useCallback(async (next: LearnThemeId) => {
    try {
      await learnApi.setTheme(next);
      reload();
    } catch (err) {
      toast.error(`主题切换失败: ${err instanceof Error ? err.message : String(err)}`);
      throw err;
    }
  }, [reload]);

  const value = useMemo<BootstrapContextValue>(() => ({
    bootstrap: data,
    loading,
    error,
    reload,
    theme,
    selectTheme,
  }), [data, loading, error, reload, theme, selectTheme]);

  return <BootstrapContext.Provider value={value}>{children}</BootstrapContext.Provider>;
}

export function useBootstrap() {
  const value = useContext(BootstrapContext);
  if (!value) throw new Error('useBootstrap must be used inside BootstrapProvider');
  return value;
}
