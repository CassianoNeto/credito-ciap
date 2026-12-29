import { Routes } from '@angular/router';

export const rotas: Routes = [
  {
    path: '',
    loadComponent: () => import('./matching.component').then((m) => m.MatchingComponent),
    title: 'Cruzamento | Credito-CIAP',
  },
];
