import { defineConfig } from '@rsbuild/core';
import { pluginReact } from '@rsbuild/plugin-react';

const backend = process.env.STUDY_HUB_BACKEND || 'http://127.0.0.1:8788';

export default defineConfig({
  plugins: [pluginReact()],
  source: {
    entry: {
      index: './src/main.tsx',
    },
  },
  resolve: {
    alias: {
      '@': './src',
    },
  },
  html: {
    title: 'STUDY://HUB',
  },
  server: {
    port: 5173,
    proxy: {
      '/api': backend,
      '/src': backend,
      '/03-materials': backend,
      '/assets': backend,
      '/healthz': backend,
    },
  },
  output: {
    distPath: {
      root: 'dist',
    },
  },
});
