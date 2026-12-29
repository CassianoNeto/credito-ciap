import { Routes } from '@angular/router';

export const rotas: Routes = [
  {
    path: '',
    loadComponent: () => import('./processing.component').then((m) => m.ProcessingComponent),
    title: 'Processamento | Credito-CIAP',
  },
];
