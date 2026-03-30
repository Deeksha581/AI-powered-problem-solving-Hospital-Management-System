import { defineConfig } from 'vitest/config';
import baseConfig from './vite.config';

export default defineConfig({
  ...baseConfig,
  test: {
    ...baseConfig.test,
    include: [
      'src/pages/ai/__tests__/AIRecommendationsPage.test.tsx',
      'src/pages/ai/__tests__/NLQueryPage.test.tsx',
      'src/pages/ai/__tests__/ReportsPage.test.tsx',
    ],
    watch: false,
    reporters: ['verbose'],
  },
});
