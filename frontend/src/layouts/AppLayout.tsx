import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Bell,
  BrainCircuit,
  ClipboardCheck,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  ServerCog,
  Settings,
  Users,
  Wrench,
  X,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { TOKEN_STORAGE_KEY } from '../services/api';
import { notificationService } from '../services/nexusApi';
import type { AppNotification } from '../types';
import { formatDateTime, formatRoleLabel } from '../utils/formatters';

interface NavItem {
  label: string;
  to: string;
  icon: React.ReactNode;
  roles: Array<'admin' | 'maintenance_manager' | 'technician'>;
}

const NAV_ITEMS: NavItem[] = [
  {
    label: 'Overview',
    to: '/dashboard',
    icon: <LayoutDashboard className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager'],
  },
  {
    label: 'Technician Portal',
    to: '/technician',
    icon: <Wrench className="h-4 w-4" />,
    roles: ['technician'],
  },
  {
    label: 'Assets',
    to: '/assets',
    icon: <ServerCog className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager'],
  },
  {
    label: 'Sensor Monitoring',
    to: '/sensors',
    icon: <Activity className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager'],
  },
  {
    label: 'Predictions',
    to: '/predictions',
    icon: <BrainCircuit className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager'],
  },
  {
    label: 'Alerts',
    to: '/alerts',
    icon: <AlertTriangle className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager'],
  },
  {
    label: 'Work Orders',
    to: '/work-orders',
    icon: <ClipboardCheck className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager', 'technician'],
  },
  {
    label: 'Maintenance History',
    to: '/maintenance-history',
    icon: <History className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager', 'technician'],
  },
  {
    label: 'Users',
    to: '/users',
    icon: <Users className="h-4 w-4" />,
    roles: ['admin'],
  },
  {
    label: 'Settings',
    to: '/settings',
    icon: <Settings className="h-4 w-4" />,
    roles: ['admin', 'maintenance_manager'],
  },
];

function getPageTitle(pathname: string): string {
  if (pathname.startsWith('/dashboard')) return 'System Overview';
  if (pathname.startsWith('/technician')) return 'Technician Portal';
  if (pathname.startsWith('/assets/')) return 'Asset Diagnostics';
  if (pathname.startsWith('/assets')) return 'Asset Registry';
  if (pathname.startsWith('/sensors')) return 'Sensor Telemetry & Ingestion';
  if (pathname.startsWith('/predictions')) return 'ML Predictions & RUL';
  if (pathname.startsWith('/alerts')) return 'Alert Center';
  if (pathname.startsWith('/work-orders')) return 'Work Orders';
  if (pathname.startsWith('/maintenance-history')) return 'Maintenance History';
  if (pathname.startsWith('/users')) return 'User & Role Management';
  if (pathname.startsWith('/settings')) return 'Simulator & Threshold Settings';
  return 'NEXUS Platform';
}

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<AppNotification[]>([]);

  const loadNotifications = () => {
    notificationService
      .list(false)
      .then((rows) => setNotifications(rows))
      .catch(() => setNotifications([]));
  };

  useEffect(() => {
    if (!user) return;
    loadNotifications();

    const token = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!token || typeof EventSource === 'undefined') return;
    const base = import.meta.env.VITE_API_URL || '/api';
    const es = new EventSource(`${base}/notifications/stream?token=${encodeURIComponent(token)}`);
    es.addEventListener('notification', () => {
      loadNotifications();
    });
    return () => {
      es.close();
    };
  }, [user, location.pathname]);

  if (!user) return null;

  const visibleNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    if (user.role === 'technician') {
      navigate('/work-orders');
    } else {
      navigate(`/assets?search=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] text-slate-900">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Dark Navy Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 flex flex-col bg-[#101827] text-slate-300 transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center justify-between px-5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#2563EB] text-white font-bold text-sm">
              NX
            </div>
            <div>
              <div className="text-sm font-semibold text-white tracking-wide">NEXUS</div>
              <div className="text-[11px] text-slate-400">Predictive Maintenance</div>
            </div>
          </div>
          <button
            className="text-slate-400 hover:text-white lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {visibleNav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-[#2563EB] text-white'
                    : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
                }`
              }
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-4">
          <div className="flex items-center justify-between">
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-white">{user.full_name}</p>
              <p className="truncate text-xs text-slate-400">{formatRoleLabel(user.role)}</p>
            </div>
            <button
              onClick={handleLogout}
              title="Log out"
              className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-lg font-semibold text-slate-900">{getPageTitle(location.pathname)}</h1>
          </div>

          <div className="flex items-center gap-3 sm:gap-4">
            {user.role !== 'technician' && (
              <form onSubmit={handleGlobalSearch} className="hidden md:flex items-center relative">
                <Search className="h-4 w-4 text-slate-400 absolute left-3" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search assets by code or building..."
                  className="w-64 rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 py-1.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-[#2563EB] focus:bg-white focus:outline-none"
                />
              </form>
            )}

            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                aria-label="Notifications"
                className="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
              >
                <Bell className="h-4 w-4" />
                {notifications.filter((n) => !n.is_read).length > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#DC2626] px-1 text-[10px] font-bold text-white">
                    {notifications.filter((n) => !n.is_read).length}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white shadow-lg z-30">
                  <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
                    <span className="text-xs font-semibold text-slate-700">Notifications</span>
                    <button
                      onClick={async () => {
                        await notificationService.markAllRead();
                        loadNotifications();
                      }}
                      className="text-xs font-medium text-[#2563EB] hover:underline"
                    >
                      Mark all read
                    </button>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                    {notifications.length === 0 ? (
                      <p className="p-4 text-xs text-slate-500">No notifications yet.</p>
                    ) : (
                      notifications.slice(0, 12).map((n) => (
                        <button
                          key={n.id}
                          onClick={async () => {
                            if (!n.is_read) {
                              await notificationService.markRead(n.id);
                              loadNotifications();
                            }
                            setNotifOpen(false);
                            if (n.entity_type === 'asset' && n.entity_id) {
                              navigate(`/assets/${n.entity_id}`);
                            } else if (n.entity_type === 'work_order') {
                              navigate(user.role === 'technician' ? '/technician' : '/work-orders');
                            }
                          }}
                          className={`w-full text-left px-4 py-2.5 hover:bg-slate-50 ${
                            !n.is_read ? 'bg-blue-50/40' : ''
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-semibold text-slate-900">{n.title}</span>
                            {!n.is_read && <span className="h-2 w-2 rounded-full bg-[#2563EB]" />}
                          </div>
                          <p className="mt-0.5 truncate text-xs text-slate-600">{n.message}</p>
                          <p className="mt-0.5 text-[11px] text-slate-400">
                            {formatDateTime(n.created_at)}
                          </p>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5">
              <div className="h-6 w-6 rounded-full bg-[#101827] text-white flex items-center justify-center text-xs font-semibold">
                {user.full_name.charAt(0).toUpperCase()}
              </div>
              <div className="hidden sm:block text-left">
                <div className="text-xs font-medium text-slate-900 leading-tight">
                  {user.full_name}
                </div>
                <div className="text-[11px] text-slate-500 leading-tight">
                  {formatRoleLabel(user.role)}
                </div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
