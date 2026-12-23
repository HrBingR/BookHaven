// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Sidebar from '../src/components/Sidebar';
import { useConfig } from '../src/context/ConfigProvider';
import KindleProvider from '../src/context/KindleProvider';
import apiClient from '../src/utilities/apiClient';

vi.mock('../src/context/ConfigProvider', () => ({ useConfig: vi.fn() }));
vi.mock('../src/utilities/apiClient', () => ({
    default: { get: vi.fn(), put: vi.fn() },
}));

afterEach(() => {
    cleanup();
    vi.clearAllMocks();
});

function renderSidebar(role: 'user' | 'editor' | 'admin', cloudflare: boolean, loggedIn = true) {
    vi.mocked(useConfig).mockReturnValue({
        CF_ACCESS_AUTH: cloudflare, OIDC_ENABLED: true, REQUESTS_ENABLED: false,
        UI_BASE_COLOR: 'primary', UPLOADS_ENABLED: false,
    });
    vi.mocked(apiClient.get).mockResolvedValue({ data: { settings: null, message: 'false' } });
    render(
        <MemoryRouter>
            <KindleProvider isLoggedIn={loggedIn}>
                <Sidebar isLoggedIn={loggedIn} userRole={role} onLogout={vi.fn()} />
            </KindleProvider>
        </MemoryRouter>
    );
}

it.each(['user', 'editor', 'admin'] as const)('opens only Kindle settings for a Cloudflare %s', async role => {
    renderSidebar(role, true);
    expect(Boolean(screen.queryByRole('button', { name: 'Admin' }))).toBe(role === 'admin');
    fireEvent.click(screen.getByRole('button', { name: 'Account' }));
    expect(await screen.findByLabelText('SMTP host')).toBeTruthy();
    expect(screen.getByLabelText('Send-to-Kindle address')).toBeTruthy();
    expect(screen.queryByRole('button', { name: /password|mfa|oidc/i })).toBeNull();
    expect(vi.mocked(apiClient.get).mock.calls.map(([url]) => url)).toEqual(['/api/user/kindle']);
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
});

it('preserves local account controls and the Kindle menu entry', async () => {
    renderSidebar('user', false);
    fireEvent.click(screen.getByRole('button', { name: 'Account' }));
    for (const name of ['Change Password', 'Enable MFA', 'Link OIDC', 'Send to Kindle']) {
        expect(await screen.findByRole('button', { name })).toBeTruthy();
    }
});

it('keeps Account hidden when signed out', () => {
    renderSidebar('user', true, false);
    expect(screen.queryByRole('button', { name: 'Account' })).toBeNull();
    expect(apiClient.get).not.toHaveBeenCalled();
});

it('saves Kindle settings and reopens without exposing the password', async () => {
    renderSidebar('user', true);
    const settings = {
        host: 'smtp.example.org', username: 'reader', port: 587, starttls: true,
        from_address: 'reader@example.org', kindle_address: 'reader@kindle.com',
    };
    vi.mocked(apiClient.put).mockResolvedValue({ data: { settings } });
    fireEvent.click(screen.getByRole('button', { name: 'Account' }));
    const dialog = await screen.findByRole('dialog');
    for (const [name, value] of Object.entries({ ...settings, password: 'example-password' })) {
        if (typeof value === 'string') {
            fireEvent.change(dialog.querySelector(`input[name="${name}"]`)!, { target: { value } });
        }
    }
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(apiClient.put).toHaveBeenCalledWith('/api/user/kindle', { ...settings, password: 'example-password' });
    fireEvent.click(screen.getByRole('button', { name: 'Account' }));
    expect(await screen.findByDisplayValue(settings.kindle_address)).toBeTruthy();
    expect((screen.getByLabelText('Password') as HTMLInputElement).value).toBe('');
});
