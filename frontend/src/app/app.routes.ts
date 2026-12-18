import { Routes } from '@angular/router';

import { anonymousGuard, authenticatedGuard } from './core/auth/auth.guards';

export const appRoutes: Routes = [
  {
    path: 'login',
    canActivate: [anonymousGuard],
    loadComponent: () =>
      import('./features/auth/login-page.component').then((module) => module.LoginPageComponent),
  },
  {
    path: '',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./core/layout/app-shell.component').then((module) => module.AppShellComponent),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'home' },
      {
        path: 'home',
        loadComponent: () =>
          import('./features/home/home-page.component').then((module) => module.HomePageComponent),
      },
      {
        path: 'people',
        loadChildren: () => import('./features/people/people.routes').then((module) => module.PEOPLE_ROUTES),
      },
      {
        path: 'activities',
        loadChildren: () =>
          import('./features/activities/activities.routes').then((module) => module.ACTIVITIES_ROUTES),
      },
      {
        path: 'goals',
        loadChildren: () => import('./features/goals/goals.routes').then((module) => module.GOALS_ROUTES),
      },
      {
        path: 'school',
        loadChildren: () => import('./features/school/school.routes').then((module) => module.SCHOOL_ROUTES),
      },
      {
        path: 'archive',
        loadComponent: () =>
          import('./features/archive/archive-page.component').then((module) => module.ArchivePageComponent),
      },
      {
        path: 'accounting',
        loadComponent: () =>
          import('./features/accounting/accounting-page.component').then(
            (module) => module.AccountingPageComponent,
          ),
      },
      {
        path: 'settings/roles',
        loadComponent: () =>
          import('./features/settings/roles-page.component').then((module) => module.RolesPageComponent),
      },
      {
        path: 'settings/catalogues',
        loadComponent: () =>
          import('./features/settings/catalogues-page.component').then((module) => module.CataloguesPageComponent),
      },
      {
        path: 'settings/accounting-categories',
        loadComponent: () =>
          import('./features/settings/accounting-categories-page.component').then(
            (module) => module.AccountingCategoriesPageComponent,
          ),
      },
      {
        path: 'settings/places',
        loadComponent: () =>
          import('./features/settings/places-page.component').then((module) => module.PlacesPageComponent),
      },
      {
        path: 'settings/discount-rules',
        loadComponent: () =>
          import('./features/settings/discount-rules-page.component').then((module) => module.DiscountRulesPageComponent),
      },
      {
        path: 'settings/activity-types',
        loadComponent: () =>
          import('./features/settings/activity-types-page.component').then((module) => module.ActivityTypesPageComponent),
      },
      {
        path: 'settings/activity-roles',
        loadComponent: () =>
          import('./features/settings/activity-roles-page.component').then((module) => module.ActivityRolesPageComponent),
      },
      {
        path: 'settings/activity-refund-rules',
        loadComponent: () =>
          import('./features/settings/activity-refund-rules-page.component').then(
            (module) => module.ActivityRefundRulesPageComponent,
          ),
      },
      {
        path: 'settings/saves',
        loadComponent: () =>
          import('./features/settings/saves-page.component').then((module) => module.SavesPageComponent),
      },
      {
        path: 'settings',
        loadComponent: () =>
          import('./features/settings/settings-page.component').then((module) => module.SettingsPageComponent),
      },
    ],
  },
  { path: '**', redirectTo: 'home' },
];
