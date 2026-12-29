import { Routes } from '@angular/router';

/**
 * Rotas raiz.
 *
 * Cada feature e lazy-loaded: o bundle so e baixado quando a rota e visitada.
 * `withComponentInputBinding()` (em `app.config.ts`) liga os parametros de rota
 * direto nos inputs do componente.
 */
export const rotas: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./features/auth/login.component').then((m) => m.LoginComponent),
    title: 'Entrar | Credito-CIAP',
  },
  {
    path: 'dashboard',
    loadChildren: () => import('./features/dashboard/dashboard.routes').then((m) => m.rotas),
  },
  {
    path: 'processamento',
    loadChildren: () => import('./features/processing/processing.routes').then((m) => m.rotas),
  },
  {
    path: 'empresas',
    loadChildren: () => import('./features/companies/companies.routes').then((m) => m.rotas),
  },
  {
    path: 'analise',
    loadChildren: () => import('./features/analytics/analytics.routes').then((m) => m.rotas),
  },
  {
    path: 'cruzamento',
    loadChildren: () => import('./features/matching/matching.routes').then((m) => m.rotas),
  },
  { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
  { path: '**', redirectTo: 'dashboard' },
];
