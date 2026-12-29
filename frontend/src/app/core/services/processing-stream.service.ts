import { Injectable, NgZone, inject, signal } from '@angular/core';

import { environment } from '@env/environment';
import { ProgressoEmpresa } from '@core/models/modelos';

/**
 * Stream de progresso do processamento via **Server-Sent Events**.
 *
 * Caracteristicas:
 * - `EventSource` nativo (reconecta sozinho e aceita `Last-Event-ID`);
 * - recriacao **fora** da zona Angular, para nao disparar change detection a
 *   cada evento (o estado e publicado por signal);
 * - reconciliacao por `versao`: eventos fora de ordem sao descartados;
 * - **fallback** para polling com backoff quando o SSE cai;
 * - o processamento **nunca** e interrompido pelo front: a conexao e apenas
 *   de leitura.
 */
@Injectable({ providedIn: 'root' })
export class ProcessingStreamService {
  private readonly zona = inject(NgZone);

  /** Ultimo progresso recebido por CNPJ (mapa ordenavel por `versao`). */
  private readonly progressoPorCnpj = new Map<string, ProgressoEmpresa>();

  /** Estado agregado do stream, exposto como signal. */
  readonly conectado = signal(false);

  /** Ultimo evento recebido (para depuracao e exibicao). */
  readonly ultimoEvento = signal<ProgressoEmpresa | null>(null);

  private eventSource: EventSource | null = null;
  private timerFallback: ReturnType<typeof setTimeout> | null = null;
  private tentativas = 0;

  /**
   * Conecta ao stream de progresso.
   *
   * @param url URL do stream SSE.
   * @param aoReceber Callback com o progresso novo (ja reconciliado por versao).
   */
  conectar(url: string, aoReceber: (progresso: ProgressoEmpresa) => void): void {
    this.desconectar();

    this.zona.runOutsideAngular(() => {
      this.eventSource = new EventSource(url);

      this.eventSource.addEventListener('open', () => {
        this.tentativas = 0;
        this.zona.run(() => this.conectado.set(true));
      });

      this.eventSource.addEventListener('progresso', (evento: MessageEvent<string>) => {
        const progresso = this.interpretar(evento.data);
        if (!progresso) {
          return;
        }

        const anterior = this.progressoPorCnpj.get(progresso.cnpj);
        if (anterior && anterior.versao >= progresso.versao) {
          return; // evento fora de ordem
        }

        this.progressoPorCnpj.set(progresso.cnpj, progresso);
        this.zona.run(() => {
          this.ultimoEvento.set(progresso);
          aoReceber(progresso);
        });
      });

      this.eventSource.addEventListener('error', () => {
        this.zona.run(() => this.conectado.set(false));
        this.acionarFallback(url, aoReceber);
      });
    });
  }

  /** Encerra o stream e cancela o fallback de polling. */
  desconectar(): void {
    this.eventSource?.close();
    this.eventSource = null;

    if (this.timerFallback) {
      clearTimeout(this.timerFallback);
      this.timerFallback = null;
    }

    this.tentativas = 0;
    this.zona.run(() => this.conectado.set(false));
  }

  /**
   * Quando o SSE falha, reagenda a conexao com backoff crescente.
   *
   * O processamento continua no servidor; o front apenas degrada a
   * visualizacao.
   */
  private acionarFallback(url: string, aoReceber: (progresso: ProgressoEmpresa) => void): void {
    if (this.timerFallback) {
      return;
    }

    const intervalo = Math.min(environment.pollingIntervalMs * 2 ** this.tentativas, 60_000);
    this.tentativas += 1;

    this.timerFallback = setTimeout(() => {
      this.timerFallback = null;
      this.conectar(url, aoReceber);
    }, intervalo);
  }

  /** Interpreta o payload do evento, devolvendo `null` se invalido. */
  private interpretar(dados: string): ProgressoEmpresa | null {
    try {
      return JSON.parse(dados) as ProgressoEmpresa;
    } catch {
      return null;
    }
  }
}
