import { apiRequest } from './api';
import type {
  CollectionInfo,
  CollectionSelectionItem,
  DatabaseInfo,
  InspectSchemaResponse,
  TestConnectionResponse,
} from '../types';

export const mongodbService = {
  async testConnection(uri: string): Promise<TestConnectionResponse> {
    return apiRequest<TestConnectionResponse>('/mongodb/test-connection', {
      method: 'POST',
      body: JSON.stringify({ uri }),
    });
  },

  async discoverDatabases(uri: string): Promise<DatabaseInfo[]> {
    return apiRequest<DatabaseInfo[]>('/mongodb/discover-databases', {
      method: 'POST',
      body: JSON.stringify({ uri }),
    });
  },

  async discoverCollections(uri: string, databaseNames: string[]): Promise<CollectionInfo[]> {
    return apiRequest<CollectionInfo[]>('/mongodb/discover-collections', {
      method: 'POST',
      body: JSON.stringify({ uri, database_names: databaseNames }),
    });
  },

  async inspectSchema(params: {
    uri: string;
    collections: CollectionSelectionItem[];
    sample_size?: number;
    full_scan?: boolean;
    mapping_strategy?: 'relational' | 'flatten' | 'json';
    nested_object_strategy?: 'flatten' | 'separate_table' | 'json';
    preserve_object_ids?: boolean;
    convert_nested_documents?: boolean;
    handle_arrays?: 'child_table' | 'json';
    create_primary_keys?: boolean;
    create_relationships?: boolean;
  }): Promise<InspectSchemaResponse> {
    return apiRequest<InspectSchemaResponse>('/mongodb/inspect-schema', {
      method: 'POST',
      body: JSON.stringify(params),
    });
  },
};
