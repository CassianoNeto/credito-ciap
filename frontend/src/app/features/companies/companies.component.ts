import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';

import { ApiService } from '@core/api/api.service';
import { Empresa } from '@core/models/modelos';

/**
 * Cadastro e consulta das empresas da carteira.
 *
 * Componente de apresentacao: toda a comunicacao HTTP fica em `core/api/`.
 */
@Component({
  selector: 'app-companies',
  standalone: true,
  imports: [DecimalPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="feature">
      <h1>Empresas</h1>

      <table class="tabela">
        <thead>
          <tr>
            <th>CNPJ</th>
            <th>Razao social</th>
            <th>UF</th>
            <th>Regime</th>
            <th>Situacao</th>
          </tr>
        </thead>
        <tbody>
          @for (empresa of empresas(); track empresa.id) {
            <tr>
              <td>{{ empresa.cnpj }}</td>
              <td>{{ empresa.razaoSocial }}</td>
              <td>{{ empresa.uf }}</td>
              <td>{{ empresa.regimeTributario }}</td>
              <td>{{ empresa.situacao }}</td>
            </tr>
          } @empty {
            <tr>
              <td colspan="5" class="vazio">Nenhuma empresa visivel no escopo atual.</td>
            </tr>
          }
        </tbody>
      </table>

      <p class="rodape">{{ total() }} empresa(s) no escopo do usuario.</p>
    </section>
  `,
  styles: [
    `
      .tabela {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.85rem;
      }

      th,
      td {
        padding: 0.4rem 0.6rem;
        text-align: left;
        border-bottom: 1px solid var(--cor-borda);
      }

      th {
        color: var(--cor-suave);
        font-weight: 600;
      }

      .rodape {
        color: var(--cor-suave);
        font-size: 0.8rem;
      }
    `,
  ],
})
export class CompaniesComponent {
  private readonly api = inject(ApiService);

  /** Empresas visiveis ao usuario (o escopo de CNPJ e aplicado no gateway). */
  readonly empresas = signal<Empresa[]>([]);

  /** Total de empresas no escopo. */
  readonly total = signal(0);

  constructor() {
    this.carregar();
  }

  /** Carrega as empresas da carteira. */
  carregar(): void {
    this.api.listarEmpresas().subscribe((pagina) => {
      this.empresas.set(pagina.itens);
      this.total.set(pagina.total);
    });
  }
}
