/**
 * Configuracao do ambiente de producao.
 *
 * A URL da API e resolvida em tempo de build (ou por reverse proxy no mesmo host).
 */
export const environment = {
  production: true,
  apiUrl: '/api',
  sseTimeoutMs: 15_000,
  pollingIntervalMs: 5_000,
} as const;
