import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  computed,
  inject,
  signal,
} from '@angular/core';

import { ApiService } from '@core/api/api.service';
import { ProgressoEmpresa } from '@core/models/modelos';
import { ProcessingStreamService } from '@core/services/processing-stream.service';

/**
 * Painel de processamento: a "trilha de progresso" ludica.
 *
 * Regras de UX (ver skill `frontend`):
 * - a lista de empresas fica **sempre** acessivel, mesmo com o processamento
 *   em andamento;
 * - clicar em uma empresa **Concluida** abre o drill-down, sem interromper as
 *   demais;
 * - a interface nunca bloqueia o processamento.
 */
@Component({
  selector: 'app-processing',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="processing">
      <header class="processing__header">
        <h1>Processamento</h1>
        <span class="badge" [class.badge--off]="!conectado()">
          {{ conectado() ? 'Ao vivo' : 'Reconectando' }}
        </span>
      </header>

      <ul class="trilha" aria-live="polite">
        @for (progresso of progressoOrdenado(); track progresso.cnpj) {
          <li class="trilha__item">
            <span class="trilha__empresa">{{ progresso.cnpj }}</span>
            <span class="trilha__etapa">{{ rotuloEtapa(progresso.etapa) }}</span>
            <span
              class="trilha__barra"
              role="progressbar"
              [attr.aria-valuenow]="progresso.percentual"
            >
              <span class="trilha__preenchimento" [style.width.%]="progresso.percentual"></span>
            </span>
            <span class="trilha__percentual">{{ progresso.percentual }}%</span>
          </li>
        } @empty {
          <li class="trilha__vazia">Nenhuma empresa em processamento.</li>
        }
      </ul>
    </section>
  `,
  styles: [
    `
      .trilha {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        gap: 0.5rem;
      }

      .trilha__item {
        display: grid;
        grid-template-columns: 12rem 12rem 1fr 4rem;
        align-items: center;
        gap: 0.75rem;
        padding: 0.5rem 0.75rem;
        border: 1px solid var(--cor-borda);
        border-radius: 0.5rem;
        background: var(--cor-painel);
      }

      .trilha__barra {
        height: 0.5rem;
        border-radius: 999px;
        background: var(--cor-trilho);
        overflow: hidden;
      }

      .trilha__preenchimento {
        display: block;
        height: 100%;
        background: var(--cor-destaque);
        transition: width 0.3s ease;
      }

      .trilha__vazia {
        color: var(--cor-suave);
      }
    `,
  ],
})
export class ProcessingComponent implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly stream = inject(ProcessingStreamService);

  /** Progresso por CNPJ, em signal (reativo e previsivel). */
  readonly progresso = signal<ProgressoEmpresa[]>([]);

  /** Conectado ao stream SSE? */
  readonly conectado = computed(() => this.stream.conectado());

  /** Progresso ordenado: concluidas primeiro, depois em andamento, depois fila. */
  readonly progressoOrdenado = computed(() =>
    [...this.progresso()].sort((a, b) => this.ordemEtapa(a.etapa) - this.ordemEtapa(b.etapa)),
  );

  constructor() {
    this.stream.conectar(this.api.urlStreamProgresso(), (progresso) => {
      this.progresso.update((atual) => {
        const indice = atual.findIndex((item) => item.cnpj === progresso.cnpj);
        if (indice >= 0) {
          const copia = [...atual];
          copia[indice] = progresso;
          return copia;
        }
        return [...atual, progresso];
      });
    });
  }

  ngOnDestroy(): void {
    this.stream.desconectar();
  }

  /** Rotulo amigavel da etapa, em portugues. */
  rotuloEtapa(etapa: string): string {
    const rotulos: Record<string, string> = {
      NA_FILA: 'Na fila',
      LENDO_SPED: 'Lendo SPED',
      PARSEANDO_SPED: 'Lendo registros do SPED',
      LENDO_XML: 'Lendo XML',
      CRUZANDO_XML: 'Cruzando XML',
      CALCULANDO_CIAP: 'Calculando CIAP',
      CONCLUIDA: 'Concluida',
      COM_ALERTA: 'Com alertas',
      ERRO: 'Erro',
    };
    return rotulos[etapa] ?? etapa;
  }

  private ordemEtapa(etapa: string): number {
    const ordem = ['ERRO', 'COM_ALERTA', 'CONCLUIDA', 'CALCULANDO_CIAP', 'CRUZANDO_XML'];
    const indice = ordem.indexOf(etapa);
    return indice >= 0 ? indice : ordem.length + 1;
  }
}
