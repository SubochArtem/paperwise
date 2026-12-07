import { defineConfig } from 'orval'

export default defineConfig({
  paperwise: {
    input: { target: './openapi.json' },
    output: {
      mode: 'tags-split',
      target: './src/api/generated',
      schemas: './src/api/generated/model',
      client: 'react-query',
      httpClient: 'fetch',
      clean: true,
      override: {
        mutator: { path: './src/api/client.ts', name: 'apiFetch' },
      },
    },
  },
})
