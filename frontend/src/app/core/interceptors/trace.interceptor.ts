import { HttpInterceptorFn } from '@angular/common/http';

/**
 * Adiciona o `X-Trace-Id` a toda requisicao, para correlacionar a acao do
 * usuario com os logs do backend.
 */
export const traceInterceptor: HttpInterceptorFn = (requisicao, proximo) => {
  const traceId = crypto.randomUUID();
  return proximo(requisicao.clone({ setHeaders: { 'X-Trace-Id': traceId } }));
};
