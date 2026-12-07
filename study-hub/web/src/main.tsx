import React from 'react';
import ReactDOM from 'react-dom/client';
import App from '@/App';
import { initializeStoredPreferences } from '@/lib/storage';
import '@/styles/globals.css';

initializeStoredPreferences();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
