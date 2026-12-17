import { useEffect, useState } from 'react';
import { buildApiUrl, getAccessToken } from '../services/api';
import { migrationService } from '../services/migrationService';
import type { MigrationProgress } from '../types';

const TERMINAL_STATUSES = new Set(['completed', 'completed_with_errors', 'failed', 'cancelled']);

export function useMigrationProgress(migrationId: string | undefined) {
  const [progress, setProgress] = useState<MigrationProgress | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [connected, setConnected] = useState<boolean>(false);

  useEffect(() => {
    if (!migrationId) return;
    let active = true;
    let pollTimer: number | null = null;
    let es: EventSource | null = null;

    const loadOnce = async () => {
      try {
        const data = await migrationService.progress(migrationId);
        if (!active) return;
        setProgress(data);
        setError(null);
        if (TERMINAL_STATUSES.has(data.status) && pollTimer) {
          window.clearInterval(pollTimer);
          pollTimer = null;
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load migration progress.');
      }
    };

    void loadOnce();

    const token = getAccessToken();
    if (token && typeof EventSource !== 'undefined') {
      const streamUrl = buildApiUrl(
        `/migrations/${encodeURIComponent(migrationId)}/progress/stream?token=${encodeURIComponent(token)}`
      );
      es = new EventSource(streamUrl);
      es.onopen = () => {
        if (active) setConnected(true);
      };
      es.onmessage = (event) => {
        if (!active) return;
        try {
          const parsed = JSON.parse(event.data) as MigrationProgress;
          setProgress(parsed);
          setError(null);
          if (TERMINAL_STATUSES.has(parsed.status)) {
            es?.close();
            setConnected(false);
          }
        } catch {
          // ignore malformed keep-alive
        }
      };
      es.onerror = () => {
        if (!active) return;
        setConnected(false);
        es?.close();
        if (!pollTimer) {
          pollTimer = window.setInterval(loadOnce, 2000);
        }
      };
    } else {
      pollTimer = window.setInterval(loadOnce, 2000);
    }

    return () => {
      active = false;
      es?.close();
      if (pollTimer) window.clearInterval(pollTimer);
    };
  }, [migrationId]);

  return { progress, error, connected };
}
