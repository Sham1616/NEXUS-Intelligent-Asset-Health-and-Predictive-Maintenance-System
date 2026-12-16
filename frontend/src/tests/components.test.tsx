import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { HealthBadge, SeverityBadge } from '../components/ui/StatusBadge';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { LoginPage } from '../pages/LoginPage';
import { ToastProvider } from '../contexts/ToastContext';
import { AuthProvider } from '../contexts/AuthContext';

describe('StatusBadge & HealthBadge', () => {
  it('renders health categories accurately across thresholds', () => {
    const { rerender } = render(<HealthBadge score={91.5} status="ready" />);
    expect(screen.getByText(/92\/100 · Good/i)).toBeInTheDocument();

    rerender(<HealthBadge score={64.0} status="ready" />);
    expect(screen.getByText(/64\/100 · Watch/i)).toBeInTheDocument();

    rerender(<HealthBadge score={32.0} status="ready" />);
    expect(screen.getByText(/32\/100 · Critical/i)).toBeInTheDocument();

    rerender(<HealthBadge score={null} status="insufficient_data" />);
    expect(screen.getByText(/Insufficient Data/i)).toBeInTheDocument();
  });

  it('renders severity badge', () => {
    render(<SeverityBadge severity="Critical" />);
    expect(screen.getByText('Critical')).toBeInTheDocument();
  });
});

describe('ConfirmDialog', () => {
  it('invokes confirm and cancel callbacks', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    render(
      <ConfirmDialog
        open={true}
        title="Delete Asset"
        description="Confirm removal"
        confirmLabel="Delete"
        destructive
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );

    await user.click(screen.getByRole('button', { name: 'Delete' }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });
});

describe('LoginPage', () => {
  it('populates demo credentials when quick-fill button is clicked', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <LoginPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    await user.click(screen.getByRole('button', { name: 'Admin' }));
    expect(screen.getByPlaceholderText('name@nexus.io')).toHaveValue('admin@nexus.io');
    expect(screen.getByPlaceholderText('••••••••')).toHaveValue('Admin@123!');
  });
});
