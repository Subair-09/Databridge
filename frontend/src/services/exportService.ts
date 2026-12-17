import { apiRequest, buildApiUrl, getAccessToken } from './api';
import type { ExportListResponse, ExportPackage } from '../types';

export const exportService = {
  async list(params: { status?: string; search?: string } = {}): Promise<ExportListResponse> {
    const qs = new URLSearchParams();
    if (params.status && params.status !== 'all') qs.set('status', params.status);
    if (params.search) qs.set('search', params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<ExportListResponse>(`/exports${suffix}`);
  },

  async get(exportId: string): Promise<ExportPackage> {
    return apiRequest<ExportPackage>(`/exports/${encodeURIComponent(exportId)}`);
  },

  async download(exportId: string, fallbackFilename = 'DataBridge_Export.zip'): Promise<void> {
    const token = getAccessToken();
    const res = await fetch(buildApiUrl(`/exports/${encodeURIComponent(exportId)}/download`), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      let msg = `Download failed (${res.status})`;
      try {
        const body = await res.json();
        if (body?.detail) msg = body.detail;
      } catch {
        // ignore
      }
      throw new Error(msg);
    }

    const blob = await res.blob();
    const disposition = res.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] || fallbackFilename;

    const url = window.URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.URL.revokeObjectURL(url);
  },

  async remove(exportId: string): Promise<ExportPackage> {
    return apiRequest<ExportPackage>(`/exports/${encodeURIComponent(exportId)}`, {
      method: 'DELETE',
    });
  },
};
