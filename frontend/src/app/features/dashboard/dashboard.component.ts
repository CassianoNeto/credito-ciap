import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

import { ApiService } from '@core/api/api.service';
import { DivergenciaImobilizado } from '@core/models/modelos';

/**
 * Visao **gerencial**: indicadores consolidados da carteira.
 *
 * Cada card abre o drill-down (gerencial -> empresa -> bem/NF-e/XML).
 * A leitura e servida por projecoes do `analytics-service` - o dashboard
 * nunca faz fan-out para os 9 servicos.
 */
@Component({
  selector: 'app-dashboard',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="dashboard">
      <h1>Visao geral da carteira</h1>

      <div class="cards">
        @for (card of cards(); track card.rotulo) {
          <article class="card">
            <span class="card__rotulo">{{ card.rotulo }}</span>
            <strong class="card__valor">{{ card.valor }}</strong>
          </article>
        }
      </div>

      <section class="alertas">
        <h2>Ultimas divergencias</h2>
        @for (divergencia of divergencias(); track divergencia.id) {
          <article class="alerta">
            <span class="alerta__cnpj">{{ divergencia.cnpj }}</span>
            <span class="alerta__ncm">NCM {{ divergencia.ncm }}</span>
            <span class="alerta__valor">{{ divergencia.valorItem }}</span>
            <span class="alerta__tipo">{{ divergencia.tipo }}</span>
          </article>
        } @empty {
          <p class="vazio">Nenhuma divergencia no periodo selecionado.</p>
        }
      </section>
    </section>
  `,
  styles: [
    `
      .cards {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
        gap: 1rem;
        margin-block: 1.5rem;
      }

      .card {
        display: grid;
        gap: 0.25rem;
        padding: 1rem;
        border: 1px solid var(--cor-borda);
        border-radius: 0.75rem;
        background: var(--cor-painel);
      }

      .card__rotulo {
        font-size: 0.78rem;
        color: var(--cor-suave);
      }

      .card__valor {
        font-size: 1.6rem;
        font-variant-numeric: tabular-nums;
      }

      .alerta {
        display: grid;
        grid-template-columns: 12rem 8rem 10rem 1fr;
        gap: 0.75rem;
        padding: 0.5rem 0;
        border-bottom: 1px solid var(--cor-borda);
      }
    `,
  ],
})
export class DashboardComponent {
  private readonly api = inject(ApiService);

  /** Resumo agregado do processamento. */
  readonly resumo = toSignal(this.api.obterResumo(), { initialValue: null });

  /** Divergencias mais recentes (drill-down). */
  readonly divergencias = signal<DivergenciaImobilizado[]>([]);

  constructor() {
    this.api.listarDivergencias().subscribe((itens) => this.divergencias.set(itens));
  }

  /** Cards gerenciais derivados do resumo (computed sobre o signal). */
  readonly cards = computed(() => {
    const resumo = this.resumo();
    if (!resumo) {
      return [];
    }
    return [
      { rotulo: 'Empresas processadas', valor: `${resumo.concluidas} de ${resumo.totalEmpresas}` },
      { rotulo: 'Em processamento', valor: String(resumo.emProcessamento) },
      { rotulo: 'Com alerta', valor: String(resumo.comAlerta) },
      { rotulo: 'Com erro', valor: String(resumo.comErro) },
    ];
  });
}
