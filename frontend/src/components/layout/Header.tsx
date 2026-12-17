import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck, LogOut, Menu, Search, Settings, User as UserIcon } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { notificationService } from '../../services/dashboardService';
import { formatDateTime, getInitials } from '../../utils/format';

interface HeaderProps {
  onOpenMobileMenu: () => void;
}

export const Header: React.FC<HeaderProps> = ({ onOpenMobileMenu }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchQuery, setSearchQuery] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const notifQuery = useQuery({
    queryKey: ['notifications'],
    queryFn: () => notificationService.list(),
    refetchInterval: 20000,
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (q) {
      navigate(`/migrations/history?search=${encodeURIComponent(q)}`);
    } else {
      navigate('/migrations/history');
    }
  };

  const handleMarkAllRead = async () => {
    await notificationService.markAllRead();
    await queryClient.invalidateQueries({ queryKey: ['notifications'] });
  };

  const unreadCount = notifQuery.data?.unread_count || 0;
  const notifItems = notifQuery.data?.items || [];

  return (
    <header className="sticky top-0 z-30 h-16 bg-white/95 backdrop-blur-md border-b border-slate-200/80 px-4 sm:px-6 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 flex-1 max-w-lg">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="lg:hidden p-2 rounded-xl text-[#10264D] hover:bg-slate-100"
          aria-label="Open menu"
        >
          <Menu className="w-5 h-5" />
        </button>
        <form onSubmit={handleSearch} className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search migrations, databases, IDs..."
            className="w-full pl-10 pr-4 py-2 text-sm bg-[#F5F8FE] border border-slate-200/80 rounded-xl text-[#10264D] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25 focus:border-[#1677F2] transition-all"
          />
        </form>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        {/* Notifications Bell Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setNotifOpen((prev) => !prev)}
            title="Notifications"
            aria-label="Notifications"
            className="p-2 rounded-xl text-slate-500 hover:text-[#10264D] hover:bg-[#F5F8FE] transition-colors relative"
          >
            <Bell className="w-5 h-5" />
            {unreadCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-[#EF4444] text-white text-[10px] font-bold flex items-center justify-center">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <>
              <div className="fixed inset-0 z-10" onClick={() => setNotifOpen(false)} />
              <div className="absolute right-0 mt-2 w-80 bg-white rounded-2xl shadow-xl border border-slate-200/80 overflow-hidden z-20">
                <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
                  <span className="text-xs font-extrabold text-[#10264D]">
                    Notifications ({unreadCount} unread)
                  </span>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={handleMarkAllRead}
                      className="inline-flex items-center gap-1 text-[11px] font-bold text-[#1677F2] hover:underline"
                    >
                      <CheckCheck className="w-3.5 h-3.5" /> Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                  {notifItems.length === 0 ? (
                    <div className="p-5 text-center text-xs text-slate-500">
                      No notifications yet.
                    </div>
                  ) : (
                    notifItems.map((n) => (
                      <button
                        key={n.id}
                        type="button"
                        onClick={() => {
                          setNotifOpen(false);
                          if (n.resource_type === 'migration' && n.resource_id) {
                            navigate(`/migrations/${n.resource_id}/monitor`);
                          }
                        }}
                        className={`w-full text-left px-4 py-3 hover:bg-[#F5F8FE] transition-colors ${
                          !n.is_read ? 'bg-[#EAF3FF]/40' : ''
                        }`}
                      >
                        <div className="text-xs font-bold text-[#10264D]">{n.title}</div>
                        <p className="text-[11px] text-slate-600 mt-0.5 line-clamp-2">{n.message}</p>
                        <div className="text-[10px] text-slate-400 mt-1">
                          {formatDateTime(n.created_at)}
                        </div>
                      </button>
                    ))
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        {/* User Profile Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            className="flex items-center gap-2.5 pl-1.5 pr-3 py-1 rounded-full hover:bg-[#F5F8FE] transition-colors"
          >
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-[#1677F2] to-[#082B60] text-white text-xs font-bold flex items-center justify-center">
              {getInitials(user?.full_name || 'Admin')}
            </div>
            <span className="hidden sm:inline text-sm font-semibold text-[#10264D]">
              {user?.full_name || 'Administrator'}
            </span>
          </button>

          {menuOpen && (
            <>
              <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(false)} />
              <div className="absolute right-0 mt-2 w-56 bg-white rounded-2xl shadow-xl border border-slate-200/80 py-2 z-20">
                <div className="px-4 py-2.5 border-b border-slate-100">
                  <div className="text-sm font-bold text-[#10264D] truncate">{user?.full_name}</div>
                  <div className="text-xs text-slate-500 truncate">{user?.email}</div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    navigate('/settings');
                  }}
                  className="w-full flex items-center gap-2.5 px-4 py-2 text-sm text-[#10264D] hover:bg-[#F5F8FE]"
                >
                  <UserIcon className="w-4 h-4 text-slate-400" />
                  Account Profile
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    navigate('/settings');
                  }}
                  className="w-full flex items-center gap-2.5 px-4 py-2 text-sm text-[#10264D] hover:bg-[#F5F8FE]"
                >
                  <Settings className="w-4 h-4 text-slate-400" />
                  System Settings
                </button>
                <div className="border-t border-slate-100 mt-1 pt-1">
                  <button
                    type="button"
                    onClick={async () => {
                      setMenuOpen(false);
                      await logout();
                      navigate('/login');
                    }}
                    className="w-full flex items-center gap-2.5 px-4 py-2 text-sm text-[#EF4444] hover:bg-red-50"
                  >
                    <LogOut className="w-4 h-4" />
                    Sign Out
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  );
};
