import { Routes } from '@angular/router';

export const rotas: Routes = [
  {
    path: '',
    loadComponent: () => import('./dashboard.component').then((m) => m.DashboardComponent),
    title: 'Visao geral | Credito-CIAP',
  },
];
