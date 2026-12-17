import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import { MongoConnectionForm } from '../components/migration/MongoConnectionForm';

describe('MongoConnectionForm', () => {
  it('masks MongoDB URI by default and triggers Test Connection', async () => {
    const user = userEvent.setup();
    const onTest = vi.fn().mockResolvedValue(undefined);
    const onChange = vi.fn();

    render(
      <MongoConnectionForm
        uri="mongodb+srv://ro:secret@cluster0.mongodb.net/app"
        onUriChange={onChange}
        onTestConnection={onTest}
        isTesting={false}
        connectionResult={{
          connected: true,
          read_only_verified: true,
          server_version: '7.0.5',
          deployment_type: 'replica_set (atlas-1)',
          snapshot_supported: true,
          masked_host: 'cluster0.mongodb.net',
          database_count: 2,
          databases: [],
          warnings: [],
          message: 'Read-only connection verified.',
        }}
        connectionError={null}
      />
    );

    const input = screen.getByLabelText(/mongodb connection uri/i) as HTMLInputElement;
    expect(input.type).toBe('password');
    await user.click(screen.getByRole('button', { name: /show mongodb uri/i }));
    expect(input.type).toBe('text');

    expect(screen.getByText(/connection successful/i)).toBeInTheDocument();
    expect(screen.getByText('cluster0.mongodb.net')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /test connection/i }));
    expect(onTest).toHaveBeenCalledTimes(1);
  });

  it('displays connection error alert when connection fails', () => {
    render(
      <MongoConnectionForm
        uri="mongodb://bad:uri@localhost:27017"
        onUriChange={vi.fn()}
        onTestConnection={vi.fn()}
        isTesting={false}
        connectionResult={null}
        connectionError="Authentication failed against source MongoDB."
      />
    );

    expect(screen.getByRole('alert')).toHaveTextContent(/authentication failed/i);
  });
});
