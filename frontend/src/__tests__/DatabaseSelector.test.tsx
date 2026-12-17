import React, { useState } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect } from 'vitest';
import { DatabaseSelector } from '../components/migration/DatabaseSelector';
import type { CollectionSelectionItem, DatabaseInfo } from '../types';

const SAMPLE_DBS: DatabaseInfo[] = [
  {
    name: 'ecommerce_db',
    empty: false,
    collection_count: 2,
    size_on_disk: 1024 * 500,
    collections: [
      { database_name: 'ecommerce_db', collection_name: 'customers', document_count: 150, size_bytes: 20480, capped: false },
      { database_name: 'ecommerce_db', collection_name: 'orders', document_count: 400, size_bytes: 40960, capped: false },
    ],
  },
];

const Wrapper: React.FC = () => {
  const [selected, setSelected] = useState<CollectionSelectionItem[]>([]);
  return <DatabaseSelector databases={SAMPLE_DBS} selected={selected} onChange={setSelected} />;
};

describe('DatabaseSelector', () => {
  it('supports Select All Databases and individual collection toggling', async () => {
    const user = userEvent.setup();
    render(<Wrapper />);

    expect(screen.getByText('ecommerce_db')).toBeInTheDocument();
    expect(screen.getByText('customers')).toBeInTheDocument();

    await user.click(screen.getByLabelText(/select all databases/i));
    expect(screen.getByText(/2 collections · 550 docs/i)).toBeInTheDocument();

    await user.click(screen.getByLabelText(/customers/i));
    expect(screen.getByText(/1 collection · 400 docs/i)).toBeInTheDocument();
  });
});
