import React, { useState } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect } from 'vitest';
import { SchemaMapping } from '../components/migration/SchemaMapping';
import type { RelationshipMapping, TableMapping } from '../types';

const INIT_TABLES: TableMapping[] = [
  {
    table_name: 'customers',
    source_database: 'shop',
    source_collection: 'customers',
    is_child_table: false,
    estimated_rows: 10,
    columns: [
      {
        name: 'id',
        source_path: '_id',
        bson_types: ['ObjectId'],
        mysql_type: 'CHAR(24)',
        nullable: false,
        is_primary_key: true,
        is_unique: true,
        is_indexed: true,
        is_source_id: true,
        sample_values: ['65f0a1b2c3d4e5f6a7b8c901'],
        include: true,
      },
      {
        name: 'name',
        source_path: 'name',
        bson_types: ['String'],
        mysql_type: 'VARCHAR(255)',
        nullable: true,
        is_primary_key: false,
        is_unique: false,
        is_indexed: false,
        is_source_id: false,
        sample_values: ['John'],
        include: true,
      },
    ],
  },
];

const INIT_RELS: RelationshipMapping[] = [
  {
    id: 'rel_inf_1',
    from_table: 'invoices',
    from_column: 'customer_id',
    to_table: 'customers',
    to_column: 'id',
    confidence: 'inferred',
    reason: 'Sampled ObjectId overlap detected.',
    enabled: false,
  },
];

const Harness: React.FC = () => {
  const [tables, setTables] = useState(INIT_TABLES);
  const [rels, setRels] = useState(INIT_RELS);
  return (
    <SchemaMapping
      tables={tables}
      relationships={rels}
      warnings={[]}
      onTablesChange={setTables}
      onRelationshipsChange={setRels}
    />
  );
};

describe('SchemaMapping', () => {
  it('allows changing MySQL column types and confirming inferred relationships', async () => {
    const user = userEvent.setup();
    render(<Harness />);

    const typeSelect = screen.getByLabelText(/mysql type for name/i) as HTMLSelectElement;
    expect(typeSelect.value).toBe('VARCHAR(255)');
    await user.selectOptions(typeSelect, 'TEXT');
    expect(typeSelect.value).toBe('TEXT');

    expect(screen.getByText(/inferred \(needs review\)/i)).toBeInTheDocument();
    await user.click(screen.getByLabelText(/confirm & enable/i));
    expect(screen.getByText(/user confirmed/i)).toBeInTheDocument();
  });
});
