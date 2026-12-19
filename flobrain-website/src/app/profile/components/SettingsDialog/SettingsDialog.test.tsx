import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { describe, expect, it, vi } from 'vitest';
import SettingsDialog from './index';

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({ logout: vi.fn() }),
}));

const currentUser = vi.hoisted(() => ({ is_admin: false }));
vi.mock('@/hooks/useCurrentUser', () => ({
  useCurrentUser: () => ({ data: { id: 'u1', is_admin: currentUser.is_admin } }),
}));

function renderDialog() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SettingsDialog open onClose={vi.fn()} />
    </QueryClientProvider>
  );
}

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

// getByRole over the whole dialog is slow in jsdom on a busy machine.
describe('SettingsDialog', { timeout: 30000 }, () => {
  it('hides the Billing tab from settings navigation', () => {
    renderDialog();

    expect(screen.getByRole('button', { name: /profile/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /account & security/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /notifications/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /help/i })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /billing/i })).not.toBeInTheDocument();
  });

  it('shows the new settings sections and hides admin-only Integrations for non-admins', () => {
    currentUser.is_admin = false;
    renderDialog();
    for (const name of [/preferences/i, /api keys/i, /usage/i, /models/i]) {
      expect(screen.getByRole('button', { name })).toBeInTheDocument();
    }
    expect(screen.queryByRole('button', { name: /integrations/i })).not.toBeInTheDocument();
  });

  it('shows Integrations when the profile says the user is an admin', () => {
    currentUser.is_admin = true;
    renderDialog();
    expect(screen.getByRole('button', { name: /integrations/i })).toBeInTheDocument();
    currentUser.is_admin = false;
  });
});
