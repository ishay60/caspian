import { render, screen } from '@testing-library/react';
import { beforeEach, expect, test } from 'vitest';
import { AuthModal } from './AuthModal';
import { AuthProvider } from '../lib/authContext';
import { SettingsProvider } from '../lib/settingsContext';

beforeEach(() => localStorage.clear());

const open = () => render(
  <AuthProvider><SettingsProvider>
    <header className="cover"><AuthModal isOpen onClose={() => {}} /></header>
  </SettingsProvider></AuthProvider>,
);

// Phone UX pass (13 Dec 2026): opened from the header, the sign-in window took the
// header's dark colours, so its tab, button and link text were dark on dark.
test('the sign-in window is drawn on the page body, not inside the header', () => {
  open();
  const dialog = screen.getByRole('dialog');
  expect(dialog.closest('header')).toBeNull();
  expect(dialog.parentElement).toBe(document.body);
});

// It was English only on the Hebrew site.
test('the sign-in window speaks Hebrew on the Hebrew site', () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  open();
  expect(screen.getAllByText('התחברות').length).toBeGreaterThan(0);
  expect(screen.getByText('אימייל')).toBeTruthy();
  expect(screen.getByText('הרשמה')).toBeTruthy();
  expect(screen.queryByText(/Sign up|Email/)).toBeNull();
});
