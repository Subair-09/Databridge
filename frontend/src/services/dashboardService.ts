import { apiRequest } from './api';
import type { DashboardActivity, DashboardOverview, SettingsPayload } from '../types';

export const dashboardService = {
  async overview(): Promise<DashboardOverview> {
    return apiRequest<DashboardOverview>('/dashboard/overview');
  },

  async activity(days = 30): Promise<DashboardActivity> {
    return apiRequest<DashboardActivity>(`/dashboard/activity?days=${days}`);
  },
};

export const settingsService = {
  async get(): Promise<SettingsPayload> {
    return apiRequest<SettingsPayload>('/settings');
  },

  async update(payload: Record<string, unknown>): Promise<SettingsPayload> {
    return apiRequest<SettingsPayload>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },
};

export interface NotificationItem {
  id: string;
  level: 'info' | 'success' | 'warning' | 'error';
  title: string;
  message: string;
  resource_type?: string | null;
  resource_id?: string | null;
  is_read: boolean;
  created_at: string;
}

export const notificationService = {
  async list(): Promise<{ unread_count: number; items: NotificationItem[] }> {
    return apiRequest<{ unread_count: number; items: NotificationItem[] }>('/notifications');
  },

  async markAllRead(): Promise<void> {
    await apiRequest('/notifications/mark-read', { method: 'POST' });
  },
};
