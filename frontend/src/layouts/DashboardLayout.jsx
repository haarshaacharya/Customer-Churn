import { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  CheckSquare,
  ChevronRight,
  Columns,
  Database,
  FileBarChart,
  FileText,
  GitCompare,
  LayoutDashboard,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  ShieldAlert,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import { useWorkflow } from '../context/WorkflowContext';
import { useAuth } from '../context/AuthContext';
import { MOCK_DASHBOARD_SUMMARY } from '../data/mockData';
import { WorkflowStepper } from '../components/workflow/WorkflowStepper';
import { Badge } from '../components/ui';
import { cn } from '../utils/cn';

const NAV_GROUPS = [
  {
    title: 'Overview',
    items: [
      { label: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
    ],
  },
  {
    title: 'Data Management',
    items: [
      { label: 'Data Import', path: '/data-import', icon: Database },
      { label: 'Column Mapping', path: '/column-mapping', icon: Columns },
      { label: 'Data Validation', path: '/data-validation', icon: CheckSquare },
      { label: 'Data Health', path: '/data-health', icon: Activity },
    ],
  },
  {
    title: 'Model Analytics',
    items: [
      { label: 'Model Comparison', path: '/model-comparison', icon: GitCompare },
      { label: 'Model Evaluation', path: '/model-evaluation', icon: BarChart3 },
    ],
  },
  {
    title: 'Customer Intelligence',
    items: [
      { label: 'Customer Risk', path: '/customer-risk', icon: Users },
      { label: 'Customer Details', path: '/customer-details', icon: UserCheck },
      { label: 'Retention Actions', path: '/retention-actions', icon: FileBarChart },
    ],
  },
  {
    title: 'Reports',
    items: [
      { label: 'Executive Brief', path: '/executive-brief', icon: FileText },
    ],
  },
];

const ROUTE_TITLES = {
  '/dashboard': {
    group: 'Overview',
    title: 'Dashboard',
    subtitle: 'Executive churn KPIs, distribution, and workflow shortcuts.',
  },
  '/data-import': {
    group: 'Data Management',
    title: 'Data Import',
    subtitle: 'Upload customer records or select a preloaded dataset.',
  },
  '/column-mapping': {
    group: 'Data Management',
    title: 'Column Mapping',
    subtitle: 'Map source columns to model features and target label.',
  },
  '/data-validation': {
    group: 'Data Management',
    title: 'Data Validation',
    subtitle: 'Pre-flight schema and data quality rule verification.',
  },
  '/data-health': {
    group: 'Data Management',
    title: 'Data Health Report',
    subtitle: 'Inspect missing values, distributions, and churn balance.',
  },
  '/model-comparison': {
    group: 'Model Analytics',
    title: 'Model Comparison',
    subtitle: 'Benchmark candidate models side-by-side.',
  },
  '/model-evaluation': {
    group: 'Model Analytics',
    title: 'Model Evaluation',
    subtitle: 'Inspect detailed metrics, confusion matrix, and global drivers.',
  },
  '/customer-risk': {
    group: 'Customer Intelligence',
    title: 'Customer Risk',
    subtitle: 'Prioritize at-risk accounts and assign retention actions.',
  },
  '/customer-details': {
    group: 'Customer Intelligence',
    title: 'Customer Details',
    subtitle: 'Inspect individual customer risk drivers and SHAP explanations.',
  },
  '/retention-actions': {
    group: 'Customer Intelligence',
    title: 'Retention Actions',
    subtitle: 'Manage customer statuses, follow-ups, and saved revenue.',
  },
  '/executive-brief': {
    group: 'Reports',
    title: 'Executive Brief',
    subtitle: 'Monday morning executive summary and report exports.',
  },
  '/unauthorized': {
    group: 'System',
    title: 'Unauthorized',
    subtitle: 'Authentication or permission required.',
  },
};

export function DashboardLayout({ children }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState('');

  const { activeDataset, activeModel } = useWorkflow();
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const matchedKey = Object.keys(ROUTE_TITLES).find((key) =>
    location.pathname.startsWith(key)
  );
  const headerMeta =
    ROUTE_TITLES[matchedKey] ||
    (location.pathname.startsWith('/customers/')
      ? ROUTE_TITLES['/customer-details']
      : ROUTE_TITLES['/dashboard']);

  const handleLogout = async () => {
    setProfileOpen(false);
    await logout();
    navigate('/login', { replace: true });
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const q = globalSearch.trim();
    if (!q) return;
    navigate(`/customer-risk?q=${encodeURIComponent(q)}`);
  };

  const renderNavLinks = (onNavigate, collapsed = false) => (
    <nav className="space-y-5 px-3 py-4" aria-label="Primary navigation">
      {NAV_GROUPS.map((group) => (
        <div key={group.title}>
          {!collapsed && (
            <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              {group.title}
            </p>
          )}
          <div className="space-y-1">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  onClick={onNavigate}
                  title={collapsed ? item.label : undefined}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors',
                      collapsed && 'justify-center px-2',
                      isActive
                        ? 'bg-[#3B82F6] text-white'
                        : 'text-[#94A3B8] hover:bg-[#192337] hover:text-[#F1F5F9]'
                    )
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </NavLink>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );

  const renderSidebarFooter = (collapsed = false) => (
    <div className="border-t border-[#263247] p-3 text-xs text-[#94A3B8]">
      {!collapsed ? (
        <>
          <div className="rounded-xl border border-[#263247] bg-[#141B2B] p-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              Active Pipeline
            </p>
            <p className="mt-1.5 truncate text-[#F1F5F9]">
              {activeDataset?.name}
            </p>
            <p className="mt-0.5 truncate text-[11px] text-[#22C1C3]">
              {activeModel?.name}
            </p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="mt-2.5 flex w-full items-center justify-center gap-2 rounded-xl border border-[#263247] bg-[#192337] px-3 py-2 text-xs font-medium text-[#F1F5F9] transition-colors hover:bg-[#22304A]"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </>
      ) : (
        <button
          type="button"
          onClick={handleLogout}
          title="Sign Out"
          className="flex w-full items-center justify-center rounded-xl border border-[#263247] bg-[#192337] p-2 text-[#F1F5F9] hover:bg-[#22304A]"
          aria-label="Sign Out"
        >
          <LogOut className="h-4 w-4" />
        </button>
      )}
    </div>
  );

  const initials = (user?.name || 'AM')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="flex min-h-screen bg-[#0B0F19] text-[#F1F5F9]">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={cn(
          'hidden shrink-0 flex-col border-r border-[#263247] bg-[#0D1522] transition-all duration-200 lg:flex',
          sidebarCollapsed ? 'w-20' : 'w-64'
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#263247] px-4">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#3B82F6] text-white">
              <ShieldAlert className="h-4 w-4" />
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <span className="text-sm font-semibold tracking-tight text-[#F1F5F9]">
                  ChurnGuard
                </span>
                <p className="truncate text-[11px] text-[#64748B]">
                  Retention Analytics
                </p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setSidebarCollapsed((c) => !c)}
            className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-[#192337] hover:text-[#F1F5F9]"
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {sidebarCollapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {renderNavLinks(undefined, sidebarCollapsed)}
        </div>
        {renderSidebarFooter(sidebarCollapsed)}
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-[#263247] bg-[#0D1522] shadow-2xl">
            <div className="flex h-16 items-center justify-between border-b border-[#263247] px-5">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#3B82F6] text-white">
                  <ShieldAlert className="h-4 w-4" />
                </div>
                <span className="text-sm font-semibold text-[#F1F5F9]">
                  ChurnGuard
                </span>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-[#192337] hover:text-[#F1F5F9]"
                aria-label="Close navigation menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto">
              {renderNavLinks(() => setMobileMenuOpen(false), false)}
            </div>
            {renderSidebarFooter(false)}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[#263247] bg-[#0D1522]/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-xl border border-[#263247] bg-[#141B2B] p-2 text-[#94A3B8] hover:text-[#F1F5F9] lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <div className="hidden items-center gap-1 text-[11px] text-[#64748B] sm:flex">
                <span>ChurnGuard</span>
                <ChevronRight className="h-3 w-3" />
                <span>{headerMeta.group}</span>
                <ChevronRight className="h-3 w-3" />
                <span className="text-[#94A3B8]">{headerMeta.title}</span>
              </div>
              <h1 className="truncate text-base font-semibold text-[#F1F5F9] sm:text-lg">
                {headerMeta.title}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Global Customer Search */}
            <form
              onSubmit={handleSearchSubmit}
              className="relative hidden md:block"
            >
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#64748B]" />
              <input
                type="search"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search customer ID or name..."
                aria-label="Global customer search"
                className="w-56 rounded-xl border border-[#263247] bg-[#141B2B] py-1.5 pl-8 pr-3 text-xs text-[#F1F5F9] placeholder-[#64748B] focus:border-[#3B82F6] focus:outline-none lg:w-64"
              />
            </form>

            <Badge tone="teal" className="hidden xl:inline-flex">
              Mock Mode
            </Badge>

            {/* Notifications Dropdown */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotificationsOpen((o) => !o);
                  setProfileOpen(false);
                }}
                className="relative rounded-xl border border-[#263247] bg-[#141B2B] p-2 text-[#94A3B8] hover:bg-[#192337] hover:text-[#F1F5F9]"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[#22C1C3]" />
              </button>

              {notificationsOpen && (
                <div className="absolute right-0 mt-2 w-72 rounded-2xl border border-[#263247] bg-[#141B2B] p-3 shadow-2xl">
                  <p className="text-xs font-semibold text-[#F1F5F9]">
                    Recent Pipeline Alerts
                  </p>
                  <ul className="mt-2 divide-y divide-[#263247]">
                    {MOCK_DASHBOARD_SUMMARY.recentActivities.slice(0, 3).map((act) => (
                      <li key={act.id} className="py-2 text-xs">
                        <p className="text-[#E2E8F0]">{act.title}</p>
                        <p className="mt-0.5 text-[11px] text-[#64748B]">
                          {act.timestamp}
                        </p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* User Profile Menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((o) => !o);
                  setNotificationsOpen(false);
                }}
                className="flex items-center gap-2 rounded-xl border border-[#263247] bg-[#141B2B] px-2.5 py-1.5 text-xs hover:bg-[#192337]"
                aria-label="User menu"
              >
                <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-[#3B82F6]/20 text-[11px] font-semibold text-[#60A5FA]">
                  {initials}
                </span>
                <span className="hidden font-medium text-[#F1F5F9] sm:inline">
                  {user?.name || 'Analyst'}
                </span>
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-2xl border border-[#263247] bg-[#141B2B] p-3 shadow-2xl">
                  <p className="text-xs font-semibold text-[#F1F5F9]">
                    {user?.name || 'Analyst'}
                  </p>
                  <p className="truncate text-[11px] text-[#94A3B8]">
                    {user?.email}
                  </p>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="mt-3 flex w-full items-center gap-2 rounded-xl border border-[#263247] bg-[#192337] px-3 py-2 text-xs font-medium text-[#F1F5F9] hover:bg-[#22304A]"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 space-y-6 p-4 sm:p-6">
          <WorkflowStepper />
          {children}
        </main>
      </div>
    </div>
  );
}
