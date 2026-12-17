import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Download,
  HelpCircle,
  History,
  Home,
  LogOut,
  PlusCircle,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react';
import { Logo } from '../common/Logo';
import { useAuth } from '../../contexts/AuthContext';
import { getInitials } from '../../utils/format';

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: Home, end: true },
  { to: '/migrations/new', label: 'New Migration', icon: PlusCircle },
  { to: '/migrations/history', label: 'Migration History', icon: History },
  { to: '/downloads', label: 'Download Centre', icon: Download },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/help', label: 'Help & Support', icon: HelpCircle },
];

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen, onCloseMobile }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-gradient-to-b from-[#082B60] via-[#072554] to-[#051B3E] text-white w-64 shrink-0">
      <div className="flex items-center justify-between px-5 py-6">
        <Logo variant="light" size="sm" />
        <button
          type="button"
          onClick={onCloseMobile}
          className="lg:hidden p-1.5 rounded-lg text-blue-200 hover:bg-white/10"
          aria-label="Close navigation menu"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3.5 space-y-1.5 overflow-y-auto" aria-label="Main navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onCloseMobile}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition-all duration-150 ${
                isActive
                  ? 'bg-gradient-to-r from-[#1677F2] to-[#2B8BFF] text-white shadow-lg shadow-blue-950/40'
                  : 'text-blue-100/80 hover:text-white hover:bg-white/8'
              }`
            }
          >
            <Icon className="w-4.5 h-4.5 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Read-only Safety & cPanel Guide card */}
      <div className="px-4 py-4">
        <div className="rounded-2xl bg-gradient-to-br from-[#0D3B80] to-[#082654] border border-blue-400/20 p-4 text-center">
          <div className="w-10 h-10 rounded-xl bg-emerald-400/15 text-emerald-300 flex items-center justify-center mx-auto mb-2.5">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div className="text-sm font-bold text-white">Read-Only Engine</div>
          <p className="text-[11px] text-blue-200/80 mt-1 leading-relaxed">
            Your MongoDB data is never modified. Export MySQL ZIPs ready for cPanel phpMyAdmin.
          </p>
          <button
            type="button"
            onClick={() => {
              onCloseMobile();
              navigate('/help');
            }}
            className="mt-3 w-full py-2 px-3 rounded-xl bg-[#1677F2] hover:bg-[#1263CC] text-white text-xs font-semibold transition-colors"
          >
            cPanel Import Guide
          </button>
        </div>
      </div>

      {/* User profile footer */}
      <div className="px-4 py-3.5 border-t border-white/10 flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => {
            onCloseMobile();
            navigate('/settings');
          }}
          className="flex items-center gap-2.5 min-w-0 text-left hover:opacity-90"
        >
          <div className="w-9 h-9 rounded-full bg-[#1677F2] text-white font-bold text-xs flex items-center justify-center shrink-0">
            {getInitials(user?.full_name || 'Admin')}
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-white truncate">{user?.full_name || 'Administrator'}</div>
            <div className="text-[11px] text-blue-200/75 capitalize truncate">{user?.role || 'admin'}</div>
          </div>
        </button>
        <button
          type="button"
          onClick={handleLogout}
          title="Sign out"
          aria-label="Sign out"
          className="p-2 rounded-lg text-blue-200/80 hover:text-white hover:bg-white/10 transition-colors"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:flex lg:shrink-0">{sidebarContent}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#082B60]/50 backdrop-blur-xs"
            onClick={onCloseMobile}
          />
          <div className="relative z-50 flex">{sidebarContent}</div>
        </div>
      )}
    </>
  );
};
