import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '@env/environment';
import {
  DivergenciaImobilizado,
  Empresa,
  Pagina,
  ProgressoEmpresa,
  ResumoProcessamento,
} from '@core/models/modelos';

const BASE = environment.apiUrl;

/**
 * Cliente HTTP tipado por recurso.
 *
 * Toda a comunicacao com a API fica em `core/api/`. Os componentes de
 * interface sao burros: recebem `input()` e emitem `output()`.
 */
@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);

  /** URL base da API (gateway). */
  baseUrl(): string {
    return BASE;
  }

  /** Lista as empresas visiveis ao usuario (o escopo de CNPJ e do gateway). */
  listarEmpresas(
    params: {
      pagina?: number;
      tamanho?: number;
      uf?: string;
      regimeTributario?: string;
      situacao?: string;
      busca?: string;
    } = {},
  ): Observable<Pagina<Empresa>> {
    let query = new HttpParams()
      .set('pagina', params.pagina ?? 1)
      .set('tamanho', params.tamanho ?? 50);

    for (const [chave, valor] of Object.entries(params)) {
      if (
        valor !== undefined &&
        valor !== null &&
        valor !== '' &&
        chave !== 'pagina' &&
        chave !== 'tamanho'
      ) {
        query = query.set(chave, String(valor));
      }
    }

    return this.http.get<Pagina<Empresa>>(`${BASE}/api/v1/empresas`, { params: query });
  }

  /** Progresso de uma empresa especifica. */
  obterProgresso(cnpj: string): Observable<ProgressoEmpresa> {
    return this.http.get<ProgressoEmpresa>(`${BASE}/api/v1/processamento/empresas/${cnpj}/status`);
  }

  /** Contadores agregados do processamento. */
  obterResumo(): Observable<ResumoProcessamento> {
    return this.http.get<ResumoProcessamento>(`${BASE}/api/v1/processamento/resumo`);
  }

  /** Divergencias de imobilizado detectadas. */
  listarDivergencias(
    params: { cnpj?: string; competencia?: string; severidade?: string } = {},
  ): Observable<DivergenciaImobilizado[]> {
    let query = new HttpParams();
    for (const [chave, valor] of Object.entries(params)) {
      if (valor) {
        query = query.set(chave, String(valor));
      }
    }
    return this.http.get<DivergenciaImobilizado[]>(`${BASE}/api/v1/cruzamento/divergencias`, {
      params: query,
    });
  }

  /** URL do stream SSE de progresso (usada pelo EventSource). */
  urlStreamProgresso(): string {
    return `${BASE}/api/v1/processamento/stream`;
  }
}
