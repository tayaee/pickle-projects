const DARK_QUERY = '(prefers-color-scheme: dark)';

const apply = (): void => {
  const root = document.documentElement;
  const prefersDark = window.matchMedia(DARK_QUERY).matches;
  const forcedDark = root.classList.contains('dark');
  root.dataset['theme'] = forcedDark || prefersDark ? 'dark' : 'light';
};

/** Reddit can hand the web view either a `.dark` class or a system-level theme. */
export const watchTheme = (): void => {
  apply();
  const query = window.matchMedia(DARK_QUERY);
  query.addEventListener('change', apply);
};
