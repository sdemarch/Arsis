export interface NavigationArea {
  readonly label: string;
  readonly path: string;
  /** False for areas with a sidebar but no top bar tab. */
  readonly inTopbar?: boolean;
  readonly children: readonly {
    label: string;
    path: string;
    queryParams?: Readonly<Record<string, string>>;
  }[];
}

/** The Soci area: its sidebar is rebuilt from the configured roles (see AppShellComponent). */
export const PEOPLE_AREA_PATH = '/people';

export const NAVIGATION: readonly NavigationArea[] = [
  { label: 'Home', path: '/home', children: [{ label: 'Dashboard', path: '/home' }] },
  {
    label: 'Soci',
    path: PEOPLE_AREA_PATH,
    // Fallback while the role catalogue loads.
    children: [
      { label: 'Tutte le persone', path: '/people' },
      { label: 'Soci', path: '/people', queryParams: { role: 'member' } },
      { label: 'Musicanti', path: '/people', queryParams: { role: 'musician' } },
      { label: 'Allievi', path: '/people', queryParams: { role: 'student' } },
      { label: 'Insegnanti', path: '/people', queryParams: { role: 'teacher' } },
    ],
  },
  {
    label: 'Attività',
    path: '/activities',
    children: [
      { label: 'Calendario', path: '/activities/calendar' },
      { label: 'Tutte le attività', path: '/activities' },
      { label: 'Prove', path: '/activities', queryParams: { type: 'rehearsal' } },
      { label: 'Concerti', path: '/activities', queryParams: { type: 'concert' } },
      { label: 'Processioni', path: '/activities', queryParams: { type: 'event' } },
      { label: 'Presenze', path: '/activities/attendance' },
    ],
  },
  {
    label: 'Obiettivi',
    path: '/goals',
    children: [
      { label: 'Traguardi', path: '/goals' },
      { label: 'Storico', path: '/goals/history' },
      { label: 'Configura obiettivi', path: '/goals/config' },
    ],
  },
  {
    label: 'Scuola',
    path: '/school/courses',
    children: [
      { label: 'Corsi', path: '/school/courses' },
      { label: 'Iscrizioni', path: '/school/enrollments' },
      { label: 'Lezioni', path: '/school/lessons' },
      { label: 'Registro presenze', path: '/school/attendance' },
    ],
  },
  { label: 'Archivio', path: '/archive', children: [{ label: 'Apri Google Drive', path: '/archive' }] },
  {
    label: 'Contabilità',
    path: '/accounting',
    children: [
      { label: 'Registro contabile', path: '/accounting', queryParams: { tab: 'register' } },
      { label: 'Bilancio', path: '/accounting', queryParams: { tab: 'balance' } },
    ],
  },
  {
    label: 'Segnalazioni',
    path: '/issues',
    children: [{ label: 'Apri una segnalazione', path: '/issues' }],
  },
  {
    // Reached from the user menu, not the top bar (functional spec §13).
    label: 'Configurazioni',
    path: '/settings',
    inTopbar: false,
    children: [
      { label: 'Generali e responsabili', path: '/settings' },
      { label: 'Ruoli', path: '/settings/roles' },
      { label: 'Strumenti e sezioni', path: '/settings/catalogues' },
      { label: 'Categorie contabili', path: '/settings/accounting-categories' },
      { label: 'Salvataggi', path: '/settings/saves' },
    ],
  },
];
