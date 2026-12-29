import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';

import { SessaoService } from '@core/services/sessao.service';

/**
 * Adiciona o cabecalho `Authorization` quando ha sessao ativa.
 *
 * O gateway e o unico que valida o token: o front apenas o transporta.
 */
export const authInterceptor: HttpInterceptorFn = (requisicao, proximo) => {
  const sessao = inject(SessaoService);
  const token = sessao.token();

  if (!token) {
    return proximo(requisicao);
  }

  return proximo(requisicao.clone({ setHeaders: { Authorization: `Bearer ${token}` } }));
};
