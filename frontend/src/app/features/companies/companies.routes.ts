import { Routes } from '@angular/router';

export const rotas: Routes = [
  {
    path: '',
    loadComponent: () => import('./companies.component').then((m) => m.CompaniesComponent),
    title: 'Empresas | Credito-CIAP',
  },
];
