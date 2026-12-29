import { Routes } from '@angular/router';

export const rotas: Routes = [
  {
    path: '',
    loadComponent: () => import('./analytics.component').then((m) => m.AnalyticsComponent),
    title: 'Analise | Credito-CIAP',
  },
];
