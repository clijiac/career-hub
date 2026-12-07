import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom';
import AppShell from '@/components/layout/AppShell';
import { useBootstrap } from '@/lib/bootstrap';
import type { LearnThemeId } from '@/lib/api';
import HomePage from '@/pages/learn/HomePage';
import DocView from '@/pages/learn/DocView';
import RoutePage from '@/pages/learn/RoutePage';
import LibraryPage from '@/pages/learn/LibraryPage';
import DirIndexPage from '@/pages/learn/DirIndexPage';
import QuizIndexPage from '@/pages/learn/QuizIndexPage';
import QuizRunnerPage from '@/pages/learn/QuizRunnerPage';
import AlgoPage from '@/pages/algo/AlgoPage';
import JobsPage from '@/pages/jobs/JobsPage';
import JobTrackPage from '@/pages/jobs/track/JobTrackPage';
import StudioPage from '@/pages/studio/StudioPage';

const validThemes: LearnThemeId[] = ['agent', 'algo', 'rn', 'interview'];

function ThemeSwitchPage() {
  const { tid } = useParams();
  const navigate = useNavigate();
  const { selectTheme } = useBootstrap();
  useEffect(() => {
    const next = validThemes.includes(tid as LearnThemeId) ? (tid as LearnThemeId) : 'agent';
    selectTheme(next).finally(() => navigate('/', { replace: true }));
  }, [tid, selectTheme, navigate]);
  return <div className="flex min-h-[45vh] items-center justify-center text-sm text-muted">正在切换学习主题…</div>;
}

function NotFound() {
  return (
    <div className="placeholder-page">
      <h1>404</h1>
      <p>这个页面还没有接入 SPA。</p>
      <Navigate to="/" replace />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<HomePage />} />
          <Route path="theme/:tid" element={<ThemeSwitchPage />} />
          <Route path="docs/*" element={<DocView />} />
          <Route path="dir/*" element={<DirIndexPage />} />
          <Route path="quiz" element={<QuizIndexPage />} />
          <Route path="quiz/index.html" element={<QuizIndexPage />} />
          <Route path="quiz/:qid" element={<QuizRunnerPage />} />
          <Route path="route" element={<RoutePage />} />
          <Route path="route.html" element={<Navigate to="/route" replace />} />
          <Route path="library" element={<LibraryPage />} />
          <Route path="library.html" element={<Navigate to="/library" replace />} />
          <Route path="algo/*" element={<AlgoPage />} />
          <Route path="jobs/track" element={<JobTrackPage />} />
          <Route path="jobs/*" element={<JobsPage />} />
          <Route path="studio/*" element={<StudioPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
