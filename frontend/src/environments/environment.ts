/**
 * Configuracao do ambiente de desenvolvimento.
 *
 * Apenas URLs publicas. Nenhum segredo no bundle do front.
 */
export const environment = {
  production: false,
  apiUrl: 'http://localhost:8080',
  /** Tempo maximo (ms) do handshake SSE antes de cair para polling. */
  sseTimeoutMs: 15_000,
  /** Intervalo inicial (ms) do polling de fallback. */
  pollingIntervalMs: 5_000,
} as const;
