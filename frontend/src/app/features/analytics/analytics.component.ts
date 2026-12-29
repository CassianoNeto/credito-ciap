import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { ApiService } from '@core/api/api.service';
import { DivergenciaImobilizado } from '@core/models/modelos';
import { TabelaDivergenciasComponent } from '@shared/components/tabela-divergencias.component';

/**
 * Drill-down operacional: analise do portfolio de credito de ICMS.
 *
 * A leitura e servida por projecoes do `analytics-service` — o dashboard
 * nunca faz fan-out para os demais servicos.
 */
@Component({
  selector: 'app-analytics',
  standalone: true,
  imports: [TabelaDivergenciasComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="feature">
      <h1>Analise</h1>
      <p class="subtitulo">Divergencias mais relevantes do portfolio.</p>

      <app-tabela-divergencias [divergencias]="divergencias()" />
    </section>
  `,
  styles: [
    `
      .subtitulo {
        color: var(--cor-suave);
        font-size: 0.85rem;
      }
    `,
  ],
})
export class AnalyticsComponent {
  private readonly api = inject(ApiService);

  /** Divergencias exibidas na tela. */
  readonly divergencias = signal<DivergenciaImobilizado[]>([]);

  constructor() {
    this.carregar();
  }

  /** Carrega as divergencias do portfolio. */
  carregar(): void {
    this.api.listarDivergencias().subscribe((itens) => this.divergencias.set(itens));
  }
}
