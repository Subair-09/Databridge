import { apiRequest, clearTokens, getRefreshToken, storeTokens } from './api';
import type { SessionInfo, TokenResponse, User } from '../types';

export const authService = {
  async login(email: string, password: string, rememberMe: boolean): Promise<TokenResponse> {
    const res = await apiRequest<TokenResponse>('/auth/login', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify({ email, password, remember_me: rememberMe }),
    });
    storeTokens(res.access_token, res.refresh_token, rememberMe);
    return res;
  },

  async logout(): Promise<void> {
    const refreshToken = getRefreshToken();
    try {
      await apiRequest('/auth/logout', {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } finally {
      clearTokens();
    }
  },

  async forgotPassword(email: string): Promise<{ message: string }> {
    return apiRequest<{ message: string }>('/auth/forgot-password', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify({ email }),
    });
  },

  async me(): Promise<User> {
    return apiRequest<User>('/auth/me');
  },

  async updateProfile(fullName: string, email?: string): Promise<User> {
    return apiRequest<User>('/auth/profile', {
      method: 'PATCH',
      body: JSON.stringify({ full_name: fullName, email }),
    });
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<{ message: string }> {
    return apiRequest<{ message: string }>('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    });
  },

  async listSessions(): Promise<SessionInfo[]> {
    return apiRequest<SessionInfo[]>('/auth/sessions');
  },

  async revokeSession(sessionId: string): Promise<void> {
    await apiRequest(`/auth/sessions/${sessionId}`, { method: 'DELETE' });
  },
};
