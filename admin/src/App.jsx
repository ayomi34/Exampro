import { useEffect, useMemo, useRef, useState } from "react";
import {
  fetchRemoteDashboard,
  getCurrentSession,
  insertRemoteExam,
  insertRemoteQuestion,
  insertRemoteQuestions,
  signIn,
  signOut,
  sendRemoteNotifications,
  sendRemotePasswordReset,
  subscribeToRemoteChanges,
  supabase,
  supabaseConfigured,
  updateRemoteExam,
  updateRemoteProfile,
  updateRemoteQuestion,
  updateCurrentPassword,
} from "./lib/supabase";

const EMPTY_DATA = {
  users: [],
  questions: [],
  exams: [],
  attempts: [],
  notifications: [],
  currentProfile: null,
};

const navItems = [
  { id: "overview", label: "Overview", icon: "grid" },
  { id: "users", label: "Users", icon: "users" },
  { id: "questions", label: "Question bank", icon: "book" },
  { id: "exams", label: "Mock exams", icon: "clock" },
  { id: "attempts", label: "Attempts", icon: "activity" },
  { id: "notifications", label: "Notifications", icon: "bell" },
];

// Mobile bottom bar: the four day-to-day sections stay one tap away; the
// rest live behind a "More" sheet so every target stays comfortably large.
const bottomNavItems = [
  { id: "overview", label: "Overview", icon: "grid" },
  { id: "users", label: "Users", icon: "users" },
  { id: "questions", label: "Questions", icon: "book" },
  { id: "exams", label: "Exams", icon: "clock" },
];

const moreNavItems = [
  { id: "attempts", label: "Attempts", icon: "activity", detail: "Student exam activity" },
  { id: "notifications", label: "Notifications", icon: "bell", detail: "Message students" },
  { id: "settings", label: "Settings", icon: "settings", detail: "Account and connection" },
];

const iconPaths = {
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  users: "M16 20v-1.5a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4V20M9.5 10.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM17 11a3 3 0 1 0-1.2-5.75M17 14.5h.5a4 4 0 0 1 4 4V20",
  book: "M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5v-16ZM4 5.5v16M8 7h8M8 11h8",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  activity: "M3 12h4l2-7 4 14 2-7h6",
  bell: "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4",
  send: "M22 2 11 13M22 2l-7 20-4-9-9-4 20-7Z",
  mail: "M4 5h16v14H4zM4 7l8 6 8-6",
  settings: "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-1.7 1.7-.06-.06a1.7 1.7 0 0 0-1.88-.34 1.7 1.7 0 0 0-1.03 1.56V20h-2.4v-.2a1.7 1.7 0 0 0-1.03-1.56 1.7 1.7 0 0 0-1.88.34l-.06.06-1.7-1.7.06-.06A1.7 1.7 0 0 0 8.4 15a1.7 1.7 0 0 0-1.56-1.03H6.6v-2.4h.24A1.7 1.7 0 0 0 8.4 10a1.7 1.7 0 0 0-.34-1.88L8 8.06l1.7-1.7.06.06a1.7 1.7 0 0 0 1.88.34A1.7 1.7 0 0 0 12.67 5.2V5h2.4v.2a1.7 1.7 0 0 0 1.03 1.56 1.7 1.7 0 0 0 1.88-.34l.06-.06 1.7 1.7-.06.06A1.7 1.7 0 0 0 19.34 10a1.7 1.7 0 0 0 1.56 1.03h.2v2.4h-.2A1.7 1.7 0 0 0 19.4 15Z",
  search: "M10.8 18.1a7.3 7.3 0 1 0 0-14.6 7.3 7.3 0 0 0 0 14.6ZM16.2 16.2 21 21",
  plus: "M12 5v14M5 12h14",
  arrow: "M5 12h14M13 6l6 6-6 6",
  trend: "M4 16l5-5 4 3 7-8M15 6h5v5",
  check: "m5 12 4 4L19 6",
  close: "m6 6 12 12M18 6 6 18",
  more: "M6 12h.01M12 12h.01M18 12h.01",
  download: "M12 3v12M7 10l5 5 5-5M4 21h16",
  upload: "M12 15V3M7 8l5-5 5 5M4 21h16",
  shield: "M12 3 20 7v5c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V7l8-4Z",
  refresh: "M20 11a8 8 0 0 0-14.7-4L3 10M3 5v5h5M4 13a8 8 0 0 0 14.7 4L21 14M21 19v-5h-5",
};

function Icon({ name, size = 18, strokeWidth = 1.8 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={iconPaths[name] || iconPaths.grid} />
    </svg>
  );
}

function initials(name = "Student") {
  return String(name).split(" ").map((part) => part[0]).filter(Boolean).slice(0, 2).join("").toUpperCase();
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-NG", { day: "2-digit", month: "short", year: "numeric" }).format(date);
}

function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-NG", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }).format(date);
}

function formatNumber(value) {
  return new Intl.NumberFormat("en-NG").format(Number(value) || 0);
}

function percentage(attempt) {
  if (attempt?.max_score) return Math.round((Number(attempt.score || 0) / Number(attempt.max_score)) * 100);
  if (attempt?.total_questions) return Math.round((Number(attempt.correct_answers || 0) / Number(attempt.total_questions)) * 100);
  return 0;
}

function formatDuration(seconds) {
  const value = Math.max(0, Number(seconds || 0));
  if (!Number.isFinite(value)) return "—";
  const hours = Math.floor(value / 3600);
  const minutes = Math.floor((value % 3600) / 60);
  if (hours) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

function attemptProgress(attempt) {
  const total = Number(attempt?.total_questions || 0);
  const completed = attempt?.status === "completed";
  const answered = completed ? total : Number(attempt?.answered_questions || 0);
  const storedPercent = Number(attempt?.progress_percent);
  const percent = completed
    ? 100
    : Number.isFinite(storedPercent)
      ? Math.round(storedPercent)
      : total
        ? Math.round((answered / total) * 100)
        : 0;
  const elapsed = Number(attempt?.time_used_seconds || 0);
  const remaining = Number(attempt?.remaining_seconds || 0);
  return { answered, total, percent, elapsed, remaining };
}

function statusLabel(value) {
  return String(value || "unknown").replaceAll("_", " ");
}

function Pill({ children, tone = "neutral" }) {
  return <span className={`pill pill-${tone}`}>{children}</span>;
}

function StatusPill({ status }) {
  const tone = status === "active" || status === "completed" ? "success" : status === "suspended" || status === "timed_out" ? "danger" : status === "in_progress" ? "warning" : "neutral";
  return <Pill tone={tone}>{statusLabel(status)}</Pill>;
}

function Logo() {
  return (
    <div className="brand-lockup">
      <div className="brand-mark"><span>EP</span></div>
      <div><strong>ExamPro</strong><span>ADMIN CONSOLE</span></div>
    </div>
  );
}

function ConfigurationScreen() {
  return (
    <main className="login-page">
      <section className="login-card">
        <Logo />
        <div className="login-copy">
          <p className="eyebrow">CONFIGURATION REQUIRED</p>
          <h1>Connect this dashboard to Supabase.</h1>
          <p>No records are loaded until Supabase is configured. Add the public Supabase URL and publishable key to <code>admin/.env.local</code> locally or to the deployment environment, then restart the dashboard.</p>
        </div>
        <div className="setup-callout"><strong>Required variables</strong><p><code>VITE_SUPABASE_URL</code><br /><code>VITE_SUPABASE_ANON_KEY</code></p></div>
      </section>
    </main>
  );
}

function LoginScreen({ onLogin }) {
  const [email, setEmail] = useState(() => window.localStorage.getItem("exampro-admin-email") || "");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(() => Boolean(window.localStorage.getItem("exampro-admin-email")));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    if (rememberMe) window.localStorage.setItem("exampro-admin-email", email.trim());
    else window.localStorage.removeItem("exampro-admin-email");
    setBusy(true);
    const result = await onLogin(email.trim(), password);
    if (result?.error) setError(result.error.message || "Unable to sign in.");
    setBusy(false);
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <Logo />
        <div className="login-copy"><h1>Welcome back</h1></div>
        <form className="login-form" onSubmit={submit}>
          <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" autoComplete="username" /></label>
          <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" autoComplete="current-password" /></label>
          <label className="remember-row"><span className="remember-label"><input type="checkbox" checked={rememberMe} onChange={(event) => setRememberMe(event.target.checked)} /> Remember me</span></label>
          {error && <div className="form-error">{error}</div>}
          <button className="primary-button login-button" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
      </section>
    </main>
  );
}

function PasswordRecoveryScreen({ onComplete }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event) {
    event.preventDefault();
    if (password.length < 8 || !/[A-Z]/.test(password) || !/[0-9]/.test(password)) {
      setError("Password must be at least 8 characters and include an uppercase letter and a number.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    setError("");
    const result = await updateCurrentPassword(password);
    if (result.error) setError(result.error.message || "Unable to update the password.");
    else onComplete();
    setBusy(false);
  }
  return <main className="login-page"><section className="login-card"><Logo /><div className="login-copy"><p className="eyebrow">ACCOUNT SECURITY</p><h1>Choose a new password</h1></div><form className="login-form" onSubmit={submit}><label>New password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" /></label><label>Confirm password<input type="password" value={confirm} onChange={(event) => setConfirm(event.target.value)} autoComplete="new-password" /></label>{error && <div className="form-error">{error}</div>}<button className="primary-button login-button" disabled={busy}>{busy ? "Updating…" : "Update password"}</button></form></section></main>;
}

function Sidebar({ activeView, onNavigate, onLogout, userCount }) {
  return (
    <aside className="sidebar">
      <Logo />
      <div className="workspace-chip"><span className="live-dot" /> Production workspace</div>
      <nav className="side-nav" aria-label="Admin sections">
        <p className="nav-heading">WORKSPACE</p>
        {navItems.map((item) => <button key={item.id} className={`nav-item ${activeView === item.id ? "active" : ""}`} onClick={() => onNavigate(item.id)}><Icon name={item.icon} size={18} /><span>{item.label}</span>{item.id === "users" && <span className="nav-count">{formatNumber(userCount)}</span>}</button>)}
        <p className="nav-heading nav-heading-spaced">SYSTEM</p>
        <button className={`nav-item ${activeView === "settings" ? "active" : ""}`} onClick={() => onNavigate("settings")}><Icon name="settings" size={18} /><span>Settings</span></button>
      </nav>
      <div className="sidebar-footer"><div className="sync-mini"><span className="live-dot" /><div><strong>Live workspace</strong><span>Reading from Supabase</span></div></div><button className="logout-button" onClick={onLogout}>Sign out <Icon name="arrow" size={15} /></button></div>
    </aside>
  );
}

function Topbar({ activeView, onRefresh, refreshing, profile }) {
  const label = navItems.find((item) => item.id === activeView)?.label || "Settings";
  const displayName = profile?.full_name?.trim() || profile?.email || "Admin account";
  return <header className="topbar"><div className="breadcrumb"><span>Admin</span><b>/</b><strong>{label}</strong></div><strong className="topbar-title">{label}</strong><div className="topbar-actions"><button className={`icon-button ${refreshing ? "spinning" : ""}`} onClick={onRefresh} title="Refresh live data"><Icon name="refresh" size={18} /></button><div className="topbar-divider" /><div className="admin-identity"><div className="avatar avatar-small">{initials(displayName)}</div><div><strong>{displayName}</strong><span>{profile?.email || "Supabase workspace"}</span></div></div></div></header>;
}

function BottomNav({ activeView, onNavigate, onOpenMore }) {
  const moreActive = moreNavItems.some((item) => item.id === activeView);
  return (
    <nav className="bottom-nav" aria-label="Admin sections">
      {bottomNavItems.map((item) => (
        <button
          key={item.id}
          className={`bottom-nav-item ${activeView === item.id ? "active" : ""}`}
          onClick={() => onNavigate(item.id)}
          aria-current={activeView === item.id ? "page" : undefined}
        >
          <Icon name={item.icon} size={19} />
          <span>{item.label}</span>
        </button>
      ))}
      <button
        className={`bottom-nav-item ${moreActive ? "active" : ""}`}
        onClick={onOpenMore}
        aria-haspopup="dialog"
      >
        <Icon name="more" size={19} />
        <span>More</span>
      </button>
    </nav>
  );
}

function MoreSheet({ open, activeView, onNavigate, onClose, onLogout }) {
  if (!open) return null;
  return (
    <div className="more-sheet-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className="more-sheet" role="dialog" aria-label="More sections">
        <div className="more-sheet-handle" />
        <p className="more-sheet-heading">MORE SECTIONS</p>
        {moreNavItems.map((item) => (
          <button
            key={item.id}
            className={`more-sheet-item ${activeView === item.id ? "active" : ""}`}
            onClick={() => onNavigate(item.id)}
          >
            <span className="more-sheet-icon"><Icon name={item.icon} size={17} /></span>
            <span className="more-sheet-copy"><strong>{item.label}</strong><small>{item.detail}</small></span>
            <Icon name="arrow" size={15} />
          </button>
        ))}
        <button className="more-sheet-item more-sheet-signout" onClick={onLogout}>
          <span className="more-sheet-icon"><Icon name="close" size={16} /></span>
          <span className="more-sheet-copy"><strong>Sign out</strong><small>End this admin session</small></span>
        </button>
      </section>
    </div>
  );
}

function MetricCard({ label, value, detail, icon, tone = "blue" }) {
  return <article className={`metric-card metric-${tone}`}><div className="metric-top"><span>{label}</span><div className="metric-icon"><Icon name={icon} size={18} /></div></div><strong className="metric-value">{value}</strong><div className="metric-detail"><span>{detail}</span></div></article>;
}

function SectionHeading({ eyebrow, title, action }) {
  return <div className="section-heading"><div><p className="eyebrow">{eyebrow}</p><h2>{title}</h2></div>{action}</div>;
}

function EmptyState({ title, description }) {
  return <div className="empty-state"><div className="empty-icon"><Icon name="book" size={20} /></div><strong>{title}</strong><p>{description}</p></div>;
}

function activityBuckets(attempts) {
  const now = new Date();
  const start = new Date(now);
  start.setHours(0, 0, 0, 0);
  start.setDate(start.getDate() - 29);
  const buckets = Array.from({ length: 12 }, (_, index) => {
    const date = new Date(start.getTime() + index * 2.5 * 86400000);
    return {
      label: new Intl.DateTimeFormat("en-NG", { day: "2-digit", month: "short" }).format(date),
      day: new Intl.DateTimeFormat("en-NG", { day: "2-digit" }).format(date),
      month: new Intl.DateTimeFormat("en-NG", { month: "short" }).format(date),
      attempts: 0,
      completed: 0,
    };
  });
  attempts.forEach((attempt) => {
    const value = new Date(attempt.submitted_at || attempt.created_at || attempt.started_at);
    if (Number.isNaN(value.getTime()) || value < start) return;
    const index = Math.min(11, Math.floor(((value - start) / 86400000) / 2.5));
    buckets[index].attempts += 1;
    if (attempt.status === "completed") buckets[index].completed += 1;
  });
  const maximum = Math.max(...buckets.map((bucket) => bucket.attempts), 0);
  return buckets.map((bucket) => ({ ...bucket, attemptHeight: maximum ? (bucket.attempts / maximum) * 100 : 0, completedHeight: maximum ? (bucket.completed / maximum) * 100 : 0 }));
}

function Overview({ data, onNavigate }) {
  const completed = data.attempts.filter((attempt) => attempt.status === "completed");
  const average = completed.length ? Math.round(completed.reduce((total, attempt) => total + percentage(attempt), 0) / completed.length) : 0;
  const activeQuestions = data.questions.filter((question) => question.is_active !== false && !question.deleted_at).length;
  const unpublishedQuestions = data.questions.filter((question) => question.is_active === false || question.deleted_at).length;
  const pendingUsers = data.users.filter((user) => user.status === "pending").length;
  const inactiveExams = data.exams.filter((exam) => exam.is_active === false).length;
  const attentionCount = [unpublishedQuestions, pendingUsers, inactiveExams].filter((count) => count > 0).length;
  const buckets = activityBuckets(data.attempts);
  const completionRate = data.attempts.length ? Math.round((completed.length / data.attempts.length) * 100) : 0;
  return <>
    <div className="welcome-row"><div><p className="eyebrow">OVERVIEW · {formatDate(new Date())}</p><h1>Good morning, admin.</h1></div><div className="welcome-actions"><button className="secondary-button" onClick={() => onNavigate("questions")}><Icon name="book" size={16} /> Questions</button><button className="primary-button" onClick={() => onNavigate("users")}><Icon name="users" size={16} /> Users</button></div></div>
    <div className="metric-grid"><MetricCard label="Total users" value={formatNumber(data.users.length)} detail="all accounts" icon="users" tone="blue" /><MetricCard label="Published questions" value={formatNumber(activeQuestions)} detail="active" icon="book" tone="orange" /><MetricCard label="Exam attempts" value={formatNumber(data.attempts.length)} detail="all attempts" icon="activity" tone="green" /><MetricCard label="Average score" value={`${average}%`} detail="completed" icon="trend" tone="purple" /></div>
    <div className="dashboard-grid"><section className="panel performance-panel"><div className="panel-heading"><div><p className="eyebrow">ACTIVITY OVERVIEW</p><h3>Exam activity · last 30 days</h3></div></div><div className="chart-legend"><span><i className="legend-dot legend-primary" /> Attempts</span><span><i className="legend-dot legend-soft" /> Completed</span></div>{data.attempts.length ? <div className="bar-chart" aria-label="Live exam activity chart">{buckets.map((bucket) => <div className="bar-column" key={bucket.label}><div className="bar-track"><i style={{ height: `${bucket.attemptHeight}%` }} /><b style={{ height: `${bucket.completedHeight}%` }} /></div><span>{bucket.day}<em> {bucket.month}</em></span></div>)}</div> : <EmptyState title="No exam activity yet" description="Attempts appear here after sync." />}</section><section className="panel exam-health"><div className="panel-heading"><div><p className="eyebrow">EXAM HEALTH</p><h3>Completion snapshot</h3></div><button className="text-button" onClick={() => onNavigate("attempts")}>View attempts <Icon name="arrow" size={14} /></button></div><div className="ring-wrap"><div className="progress-ring" style={{ "--completion-rate": `${completionRate}%` }}><div><strong>{completionRate}%</strong><span>completed</span></div></div><div className="ring-stats"><div><span className="stat-bullet green" /><div><strong>{formatNumber(completed.length)}</strong><span>Completed</span></div></div><div><span className="stat-bullet orange" /><div><strong>{formatNumber(data.attempts.filter((a) => a.status === "in_progress").length)}</strong><span>In progress</span></div></div><div><span className="stat-bullet grey" /><div><strong>{formatNumber(data.attempts.filter((a) => a.timed_out).length)}</strong><span>Timed out</span></div></div></div></div></section></div>
    <div className="dashboard-grid lower-grid"><section className="panel table-panel"><div className="panel-heading"><div><p className="eyebrow">LATEST ACTIVITY</p><h3>Recent exam attempts</h3></div><button className="text-button" onClick={() => onNavigate("attempts")}>See all <Icon name="arrow" size={14} /></button></div><AttemptsTable attempts={data.attempts.slice(0, 5)} compact /></section><section className="panel attention-panel"><div className="panel-heading"><div><p className="eyebrow">NEEDS ATTENTION</p><h3>Workspace checklist</h3></div><span className="checklist-count">{attentionCount} open</span></div><div className="checklist"><ChecklistItem icon="book" title="Unpublished questions" detail={`${formatNumber(unpublishedQuestions)} need publishing or review`} tone="orange" onClick={() => onNavigate("questions")} /><ChecklistItem icon="users" title="Pending accounts" detail={`${formatNumber(pendingUsers)} pending profiles`} tone="blue" onClick={() => onNavigate("users")} /><ChecklistItem icon="clock" title="Exam configuration" detail={`${formatNumber(inactiveExams)} inactive mock exams`} tone="purple" onClick={() => onNavigate("exams")} /></div></section></div>
  </>;
}

function ChecklistItem({ icon, title, detail, tone, onClick }) { return <button className="checklist-item" onClick={onClick}><span className={`checklist-icon ${tone}`}><Icon name={icon} size={17} /></span><span><strong>{title}</strong><small>{detail}</small></span><Icon name="arrow" size={15} /></button>; }

function AttemptsTable({ attempts, compact = false }) {
  if (!attempts.length) return <EmptyState title="No attempts yet" description="No attempts have been recorded." />;
  return <div className="responsive-table"><table><thead><tr><th>Student</th><th>Exam</th><th>Progress</th><th>Score</th><th>Status</th><th>{compact ? "Date" : "Started"}</th></tr></thead><tbody>{attempts.map((attempt) => {
    const progress = attemptProgress(attempt);
    const isCompleted = attempt.status === "completed";
    return <tr key={attempt.id}><td><div className="table-person"><div className="avatar avatar-tiny">{initials(attempt.user_name || "Unknown student")}</div><strong>{attempt.user_name || "Unknown student"}</strong></div></td><td><Pill tone="neutral">{attempt.examination || "—"}</Pill></td><td><div className="attempt-progress"><strong>{progress.percent}%</strong><small>{progress.answered}/{progress.total}</small><small>{isCompleted ? `${formatDuration(progress.elapsed)} elapsed` : `${formatDuration(progress.remaining)} left · ${formatDuration(progress.elapsed)} elapsed`}</small></div></td><td>{isCompleted ? <><strong className={percentage(attempt) >= 70 ? "score-good" : "score-low"}>{percentage(attempt)}%</strong><small className="cell-muted"> {attempt.correct_answers || 0}/{attempt.total_questions || 0}</small></> : <span className="cell-muted">—</span>}</td><td><StatusPill status={attempt.timed_out ? "timed_out" : attempt.status} /></td><td className="date-cell">{formatDate(attempt.submitted_at || attempt.started_at || attempt.created_at)}</td></tr>;
  })}</tbody></table></div>;
}

function exportCsv(rows, filename) {
  if (!rows.length) return;
  const columns = Object.keys(rows[0]);
  const escape = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = [columns.join(","), ...rows.map((row) => columns.map((column) => escape(row[column])).join(","))].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

const QUESTION_IMPORT_ALIASES = {
  exam: "examination",
  exam_name: "examination",
  examination_name: "examination",
  question: "question_text",
  prompt: "question_text",
  question_prompt: "question_text",
  text: "question_text",
  option_1: "option_a",
  option1: "option_a",
  answer_a: "option_a",
  choice_a: "option_a",
  a: "option_a",
  option_2: "option_b",
  option2: "option_b",
  answer_b: "option_b",
  choice_b: "option_b",
  b: "option_b",
  option_3: "option_c",
  option3: "option_c",
  answer_c: "option_c",
  choice_c: "option_c",
  c: "option_c",
  option_4: "option_d",
  option4: "option_d",
  answer_d: "option_d",
  choice_d: "option_d",
  d: "option_d",
  correct: "correct_answer",
  answer: "correct_answer",
  correct_option: "correct_answer",
  level: "difficulty",
  mark: "marks",
  active: "is_active",
  published: "is_active",
  id_legacy: "legacy_id",
};

function normalizeImportHeader(value) {
  return String(value ?? "")
    .replace(/^\uFEFF/, "")
    .trim()
    .replace(/([a-z0-9])([A-Z])/g, "$1_$2")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    const next = text[index + 1];
    if (character === '"' && quoted && next === '"') {
      field += '"';
      index += 1;
    } else if (character === '"') {
      quoted = !quoted;
    } else if (character === "," && !quoted) {
      row.push(field);
      field = "";
    } else if ((character === "\n" || character === "\r") && !quoted) {
      if (character === "\r" && next === "\n") index += 1;
      row.push(field);
      field = "";
      if (row.some((value) => value.trim() !== "")) rows.push(row);
      row = [];
    } else {
      field += character;
    }
  }
  if (quoted) throw new Error("CSV contains an unclosed quoted field.");
  if (field.length || row.length) {
    row.push(field);
    if (row.some((value) => value.trim() !== "")) rows.push(row);
  }
  return rows;
}

function canonicalizeQuestionRow(row) {
  return Object.entries(row).reduce((result, [key, value]) => {
    const normalized = normalizeImportHeader(key);
    const target = QUESTION_IMPORT_ALIASES[normalized] || normalized;
    result[target] = value;
    return result;
  }, {});
}

function normalizeQuestionImportRow(row, rowNumber, seenLegacyIds) {
  const value = (field) => String(row[field] ?? "").trim();
  const required = ["examination", "subject", "question_text", "option_a", "option_b", "option_c", "option_d"];
  const missing = required.filter((field) => !value(field));
  const errors = missing.length ? [`missing ${missing.join(", ")}`] : [];

  const answerValue = value("correct_answer").toUpperCase().replace(/^(OPTION|CHOICE)[\s_-]*/, "");
  const correctAnswer = answerValue.length === 1 ? answerValue : answerValue[0];
  if (!["A", "B", "C", "D"].includes(correctAnswer)) errors.push("correct_answer must be A, B, C, or D");

  const difficultyValue = value("difficulty");
  const difficulty = difficultyValue ? `${difficultyValue[0].toUpperCase()}${difficultyValue.slice(1).toLowerCase()}` : "Medium";
  if (!["Easy", "Medium", "Hard"].includes(difficulty)) errors.push("difficulty must be Easy, Medium, or Hard");

  const marksValue = value("marks");
  const marks = marksValue ? Number(marksValue) : 1;
  if (!Number.isFinite(marks) || marks <= 0) errors.push("marks must be a positive number");

  const yearValue = value("year");
  const year = yearValue ? Number(yearValue) : null;
  if (yearValue && (!Number.isInteger(year) || year < 1900 || year > 2200)) errors.push("year must be a valid four-digit year");

  const legacyValue = value("legacy_id");
  const legacyId = legacyValue ? Number(legacyValue) : null;
  if (legacyValue && (!Number.isInteger(legacyId) || legacyId < 0)) errors.push("legacy_id must be a whole number");
  if (legacyValue && Number.isInteger(legacyId)) {
    if (seenLegacyIds.has(legacyId)) errors.push(`duplicate legacy_id ${legacyId} in this file`);
    seenLegacyIds.add(legacyId);
  }

  if (errors.length) return { error: `Row ${rowNumber}: ${errors.join("; ")}` };
  const activeValue = value("is_active").toLowerCase();
  return {
    question: {
      ...(legacyId === null ? {} : { legacy_id: legacyId }),
      examination: value("examination"),
      subject: value("subject"),
      topic: value("topic") || null,
      question_text: value("question_text"),
      option_a: value("option_a"),
      option_b: value("option_b"),
      option_c: value("option_c"),
      option_d: value("option_d"),
      correct_answer: correctAnswer,
      explanation: value("explanation") || null,
      difficulty,
      year,
      marks,
      is_active: !["false", "0", "no", "n", "draft", "unpublished"].includes(activeValue),
      deleted_at: null,
    },
  };
}

async function readQuestionImport(file) {
  const text = await file.text();
  const isJson = file.name.toLowerCase().endsWith(".json");
  let rows;
  if (isJson) {
    let parsed;
    try {
      parsed = JSON.parse(text);
    } catch {
      throw new Error("The JSON file could not be parsed.");
    }
    rows = Array.isArray(parsed) ? parsed : parsed?.questions;
    if (!Array.isArray(rows)) throw new Error("JSON must contain an array of questions or a questions array property.");
  } else {
    const parsed = parseCsv(text);
    if (parsed.length < 2) throw new Error("The CSV file must contain a header row and at least one question.");
    const headers = parsed[0].map(normalizeImportHeader);
    rows = parsed.slice(1).map((values) => headers.reduce((result, header, index) => {
      result[header] = values[index] ?? "";
      return result;
    }, {}));
  }
  if (!rows.length) throw new Error("The import file does not contain any questions.");

  const seenLegacyIds = new Set();
  const questions = [];
  const errors = [];
  rows.forEach((row, index) => {
    const result = normalizeQuestionImportRow(canonicalizeQuestionRow(row), index + 2, seenLegacyIds);
    if (result.error) errors.push(result.error);
    else questions.push(result.question);
  });
  if (errors.length) {
    const preview = errors.slice(0, 8).join("\n");
    const suffix = errors.length > 8 ? `\n…and ${errors.length - 8} more row errors.` : "";
    throw new Error(`${errors.length} question${errors.length === 1 ? "" : "s"} could not be imported:\n${preview}${suffix}`);
  }
  return questions;
}

function downloadQuestionTemplate() {
  exportCsv([{
    legacy_id: "",
    examination: "UTME",
    subject: "Mathematics",
    topic: "Algebra",
    question_text: "If 2x + 3 = 7, what is x?",
    option_a: "1",
    option_b: "2",
    option_c: "3",
    option_d: "4",
    correct_answer: "B",
    explanation: "Subtract 3 and divide by 2.",
    difficulty: "Easy",
    year: "2025",
    marks: "1",
    is_active: "true",
  }], "exampro-question-import-template.csv");
}

function UsersView({ users, onNavigate, onUserChange, currentProfile, onPasswordReset }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [editing, setEditing] = useState(null);
  const filtered = useMemo(() => users.filter((user) => `${user.full_name} ${user.email} ${user.examination}`.toLowerCase().includes(query.toLowerCase()) && (status === "all" || user.status === status)), [users, query, status]);
  const active = users.filter((user) => user.status === "active").length;
  const pending = users.filter((user) => user.status === "pending").length;
  const suspended = users.filter((user) => user.status === "suspended").length;
  async function saveUser(payload) {
    const result = await updateRemoteProfile(editing.id, payload);
    if (result.error) throw result.error;
    const saved = result.data;
    onUserChange(users.map((user) => user.id === editing.id ? { ...user, ...saved } : user));
    setEditing(null);
  }
  return <><SectionHeading eyebrow="DIRECTORY" title="Users" action={<button className="primary-button" onClick={() => onNavigate("notifications")}><Icon name="bell" size={16} /> Send notification</button>} /><div className="sub-metrics"><div><span>All users</span><strong>{formatNumber(users.length)}</strong></div><div><span>Active accounts</span><strong>{formatNumber(active)}</strong></div><div><span>Pending review</span><strong>{formatNumber(pending)}</strong></div><div><span>Suspended</span><strong>{formatNumber(suspended)}</strong></div></div><section className="panel list-panel"><div className="list-toolbar"><label className="table-search"><Icon name="search" size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search by name, email, or exam" /></label><select value={status} onChange={(event) => setStatus(event.target.value)}><option value="all">All statuses</option><option value="active">Active</option><option value="pending">Pending</option><option value="suspended">Suspended</option></select><button className="secondary-button" onClick={() => exportCsv(filtered, "exampro-users.csv")} disabled={!filtered.length}><Icon name="download" size={15} /> Export</button></div><div className="responsive-table"><table><thead><tr><th>Student</th><th>Examination</th><th>Role</th><th>Status</th><th>Joined</th><th /></tr></thead><tbody>{filtered.map((user) => <tr key={user.id}><td><div className="table-person"><div className="avatar avatar-tiny avatar-color">{initials(user.full_name || user.email)}</div><div><strong>{user.full_name || "—"}</strong><small>{user.email}</small></div></div></td><td>{user.examination || "—"}</td><td><Pill>{user.role || "—"}</Pill></td><td><StatusPill status={user.status} /></td><td className="date-cell">{formatDate(user.created_at)}</td><td><button className="row-menu" onClick={() => setEditing(user)}>Manage</button></td></tr>)}</tbody></table>{!filtered.length && <EmptyState title="No matching users" description="Try another search or status." />}</div></section>{editing && <UserManagementModal user={editing} currentProfile={currentProfile} onClose={() => setEditing(null)} onSave={saveUser} onPasswordReset={onPasswordReset} />}</>;
}

function UserManagementModal({ user, currentProfile, onClose, onSave, onPasswordReset }) {
  const [form, setForm] = useState({
    full_name: user.full_name || "",
    examination: user.examination || "",
    role: user.role || "student",
    status: user.status || "active",
  });
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState("");
  const isSelf = currentProfile?.id === user.id;
  function update(field, value) { setForm((current) => ({ ...current, [field]: value })); }
  async function save(event) {
    event.preventDefault();
    if (!form.full_name.trim()) {
      setError("Full name is required.");
      return;
    }
    if (form.status === "suspended" && user.status !== "suspended" && !window.confirm("Suspend this user? Their desktop session will be locked after the next sync.")) return;
    setSaving(true);
    setError("");
    try {
      await onSave({ ...form, full_name: form.full_name.trim(), examination: form.examination.trim() || null });
    } catch (saveError) {
      setError(saveError.message || "Unable to update this user.");
    } finally {
      setSaving(false);
    }
  }
  async function resetPassword() {
    if (!window.confirm(`Send a password reset email to ${user.email}?`)) return;
    setResetting(true);
    setError("");
    try {
      await onPasswordReset(user.email);
    } catch (resetError) {
      setError(resetError.message || "Unable to send the password reset email.");
    } finally {
      setResetting(false);
    }
  }
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="modal-card user-management-modal"><div className="modal-heading"><div><p className="eyebrow">USER MANAGEMENT</p><h2>{user.full_name || user.email}</h2></div><button type="button" className="icon-button" onClick={onClose}><Icon name="close" size={18} /></button></div><div className="user-management-meta"><span>{user.email}</span><span>Joined {formatDate(user.created_at)}</span></div><form onSubmit={save} className="question-form"><label>Full name<input value={form.full_name} onChange={(event) => update("full_name", event.target.value)} /></label><div className="form-grid two"><label>Examination<input value={form.examination} onChange={(event) => update("examination", event.target.value)} placeholder="UTME" /></label><label>Role<select value={form.role} onChange={(event) => update("role", event.target.value)} disabled={isSelf}><option value="student">Student</option><option value="editor">Editor</option><option value="admin">Admin</option></select></label></div><label>Status<select value={form.status} onChange={(event) => update("status", event.target.value)} disabled={isSelf}><option value="active">Active — can use ExamPro</option><option value="pending">Pending — access not approved</option><option value="suspended">Suspended — desktop access locked</option></select></label>{isSelf && <p className="notification-form-hint">Your own role and status cannot be changed from this screen.</p>}{error && <div className="form-error">{error}</div>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={resetPassword} disabled={resetting}><Icon name="mail" size={15} /> {resetting ? "Sending…" : "Send password reset"}</button><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : "Save user"}</button></div></form><p className="user-management-note">User history is preserved. Suspend an account instead of deleting it.</p></section></div>;
}

function QuestionsView({ questions, onQuestionChange }) {
  const [query, setQuery] = useState("");
  const [exam, setExam] = useState("all");
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState("");
  const importInputRef = useRef(null);
  const examinations = useMemo(() => Array.from(new Set(questions.map((question) => question.examination).filter(Boolean))).sort(), [questions]);
  const filtered = useMemo(() => questions.filter((question) => `${question.question_text} ${question.subject} ${question.topic}`.toLowerCase().includes(query.toLowerCase()) && (exam === "all" || question.examination === exam)), [questions, query, exam]);
  async function importQuestions(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setImporting(true);
    setImportError("");
    try {
      const imported = await readQuestionImport(file);
      const result = await insertRemoteQuestions(imported);
      if (result.error) throw result.error;
      onQuestionChange([...(result.data || []), ...questions], `${imported.length} question${imported.length === 1 ? "" : "s"} imported to Supabase`);
    } catch (error) {
      setImportError(error.message || "Unable to import questions.");
    } finally {
      setImporting(false);
    }
  }
  async function saveQuestion(payload) {
    const result = editing ? await updateRemoteQuestion(editing.id, payload) : await insertRemoteQuestion(payload);
    if (result.error) throw result.error;
    const saved = result.data;
    onQuestionChange(editing ? questions.map((item) => item.id === editing.id ? { ...item, ...saved } : item) : [saved, ...questions]);
    setShowModal(false);
    setEditing(null);
  }
  const unpublished = questions.filter((question) => question.is_active === false || question.deleted_at).length;
  return <><SectionHeading eyebrow="CONTENT MANAGEMENT" title="Question bank" action={<div className="section-actions"><button className="secondary-button" onClick={downloadQuestionTemplate}><Icon name="download" size={15} /> CSV template</button><button className="secondary-button" onClick={() => importInputRef.current?.click()} disabled={importing}><Icon name="upload" size={15} /> {importing ? "Importing…" : "Import questions"}</button><input ref={importInputRef} type="file" accept=".csv,.json,text/csv,application/json" onChange={importQuestions} style={{ display: "none" }} /><button className="primary-button" onClick={() => { setEditing(null); setShowModal(true); }}><Icon name="plus" size={16} /> Add question</button></div>} />{importError && <div className="form-error import-error">Import failed: {importError}</div>}<div className="sub-metrics question-metrics"><div><span>Total questions</span><strong>{formatNumber(questions.length)}</strong></div><div><span>Published</span><strong>{formatNumber(questions.length - unpublished)}</strong></div><div><span>Unpublished</span><strong>{formatNumber(unpublished)}</strong></div><div><span>Subjects</span><strong>{formatNumber(new Set(questions.map((q) => q.subject).filter(Boolean)).size)}</strong></div></div><section className="panel list-panel"><div className="list-toolbar"><label className="table-search wide"><Icon name="search" size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search questions, subjects, or topics" /></label><select value={exam} onChange={(event) => setExam(event.target.value)}><option value="all">All exams</option>{examinations.map((value) => <option key={value} value={value}>{value}</option>)}</select><button className="secondary-button" onClick={() => exportCsv(filtered, "exampro-questions.csv")} disabled={!filtered.length}><Icon name="download" size={15} /> Export</button></div><div className="responsive-table"><table><thead><tr><th>Question</th><th>Exam</th><th>Subject</th><th>Difficulty</th><th>Marks</th><th>Status</th><th /></tr></thead><tbody>{filtered.map((question) => <tr key={question.id}><td><div className="question-cell"><strong>{question.question_text}</strong><small>{question.topic || "—"} · Correct answer {question.correct_answer}</small></div></td><td><Pill tone="neutral">{question.examination}</Pill></td><td>{question.subject}</td><td><Pill tone={question.difficulty === "Hard" ? "danger" : question.difficulty === "Easy" ? "success" : "warning"}>{question.difficulty}</Pill></td><td>{question.marks}</td><td><StatusPill status={question.is_active === false || question.deleted_at ? "suspended" : "active"} /></td><td><button className="row-menu" onClick={() => { setEditing(question); setShowModal(true); }}>Edit</button></td></tr>)}</tbody></table>{!filtered.length && <EmptyState title="No matching questions" description="Try another search or exam." />}</div></section>{showModal && <QuestionModal question={editing} onClose={() => { setShowModal(false); setEditing(null); }} onSave={saveQuestion} />}</>;
}

function QuestionModal({ question, onClose, onSave }) {
  const [form, setForm] = useState({ examination: question?.examination || "", subject: question?.subject || "", topic: question?.topic || "", question_text: question?.question_text || "", option_a: question?.option_a || "", option_b: question?.option_b || "", option_c: question?.option_c || "", option_d: question?.option_d || "", correct_answer: question?.correct_answer || "A", difficulty: question?.difficulty || "Medium", marks: question?.marks ?? 1, is_active: question?.is_active !== false && !question?.deleted_at });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  function update(field, value) { setForm((current) => ({ ...current, [field]: value })); }
  async function submit(event) { event.preventDefault(); const required = ["examination", "subject", "question_text", "option_a", "option_b", "option_c", "option_d"]; const missing = required.find((field) => !String(form[field] || "").trim()); if (missing) { setError("Examination, subject, question text, and all four answer options are required."); return; } setSaving(true); setError(""); try { await onSave({ ...form, marks: Number(form.marks), is_active: Boolean(form.is_active), deleted_at: question?.deleted_at || null }); } catch (err) { setError(err.message || "Unable to save question."); } finally { setSaving(false); } }
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="modal-card"><div className="modal-heading"><div><p className="eyebrow">QUESTION EDITOR</p><h2>{question ? "Edit question" : "Add question"}</h2></div><button type="button" className="icon-button" onClick={onClose}><Icon name="close" size={18} /></button></div><form onSubmit={submit} className="question-form"><div className="form-grid three"><label>Examination<input value={form.examination} onChange={(e) => update("examination", e.target.value)} placeholder="UTME" /></label><label>Subject<input value={form.subject} onChange={(e) => update("subject", e.target.value)} /></label><label>Topic<input value={form.topic} onChange={(e) => update("topic", e.target.value)} /></label></div><label>Question text<textarea value={form.question_text} onChange={(e) => update("question_text", e.target.value)} rows="3" placeholder="Write the question prompt…" /></label><div className="form-grid two"><label>Option A<input value={form.option_a} onChange={(e) => update("option_a", e.target.value)} /></label><label>Option B<input value={form.option_b} onChange={(e) => update("option_b", e.target.value)} /></label><label>Option C<input value={form.option_c} onChange={(e) => update("option_c", e.target.value)} /></label><label>Option D<input value={form.option_d} onChange={(e) => update("option_d", e.target.value)} /></label></div><div className="form-grid three"><label>Correct answer<select value={form.correct_answer} onChange={(e) => update("correct_answer", e.target.value)}><option>A</option><option>B</option><option>C</option><option>D</option></select></label><label>Difficulty<select value={form.difficulty} onChange={(e) => update("difficulty", e.target.value)}><option>Easy</option><option>Medium</option><option>Hard</option></select></label><label>Marks<input type="number" min="0.25" step="0.25" value={form.marks} onChange={(e) => update("marks", e.target.value)} /></label></div><label className="checkbox-row"><input type="checkbox" checked={form.is_active} onChange={(e) => update("is_active", e.target.checked)} /> Published and available to students</label>{error && <div className="form-error">{error}</div>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : question ? "Save changes" : "Create question"}</button></div></form></section></div>;
}

function ExamsView({ exams, onExamChange }) {
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState(null);
  async function saveExam(payload) {
    const result = editing ? await updateRemoteExam(editing.id, payload) : await insertRemoteExam(payload);
    if (result.error) throw result.error;
    const saved = result.data;
    onExamChange(editing ? exams.map((item) => item.id === editing.id ? { ...item, ...saved } : item) : [saved, ...exams]);
    setShowModal(false);
    setEditing(null);
  }
  return <><SectionHeading eyebrow="ASSESSMENT DESIGN" title="Mock examinations" action={<button className="primary-button" onClick={() => { setEditing(null); setShowModal(true); }}><Icon name="plus" size={16} /> Add exam</button>} />{exams.length ? <div className="exam-card-grid">{exams.map((exam) => <article className="exam-admin-card" key={exam.id}><div className="exam-card-top"><div className={`exam-code exam-${String(exam.code).toLowerCase()}`}>{String(exam.code).slice(0, 1)}</div><StatusPill status={exam.is_active ? "active" : "suspended"} /></div><h3>{exam.name}</h3><p>Updated {formatDate(exam.updated_at)}</p><div className="exam-card-stats"><div><strong>{exam.duration_minutes}</strong><span>minutes</span></div><div><strong>{formatNumber(exam.question_count)}</strong><span>questions</span></div><div><strong>{exam.negative_marking ? `−${exam.negative_mark_ratio}` : "No"}</strong><span>negative mark</span></div></div><button className="card-link" onClick={() => { setEditing(exam); setShowModal(true); }}>Edit <Icon name="arrow" size={15} /></button></article>)}</div> : <EmptyState title="No mock exams configured" description="Add an exam to publish its rules." />}{showModal && <ExamModal exam={editing} onClose={() => { setShowModal(false); setEditing(null); }} onSave={saveExam} />}</>;
}

function ExamModal({ exam, onClose, onSave }) {
  const [form, setForm] = useState({ code: exam?.code || "UTME", name: exam?.name || "", duration_minutes: exam?.duration_minutes ?? 60, question_count: exam?.question_count ?? 0, negative_marking: exam?.negative_marking ?? false, negative_mark_ratio: exam?.negative_mark_ratio ?? 0, is_active: exam?.is_active !== false });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  function update(field, value) { setForm((current) => ({ ...current, [field]: value })); }
  async function submit(event) { event.preventDefault(); if (!form.name.trim() || !form.code.trim()) { setError("Exam code and name are required."); return; } setSaving(true); setError(""); try { await onSave({ ...form, code: form.code.trim().toUpperCase(), duration_minutes: Number(form.duration_minutes), question_count: Number(form.question_count), negative_marking: Boolean(form.negative_marking), negative_mark_ratio: Number(form.negative_mark_ratio), is_active: Boolean(form.is_active) }); } catch (err) { setError(err.message || "Unable to save exam configuration."); } finally { setSaving(false); } }
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="modal-card"><div className="modal-heading"><div><p className="eyebrow">EXAM CONFIGURATION</p><h2>{exam ? "Edit mock exam" : "Add mock exam"}</h2></div><button type="button" className="icon-button" onClick={onClose}><Icon name="close" size={18} /></button></div><form onSubmit={submit} className="question-form"><div className="form-grid two"><label>Code<input value={form.code} onChange={(e) => update("code", e.target.value)} placeholder="UTME" /></label><label>Name<input value={form.name} onChange={(e) => update("name", e.target.value)} placeholder="UTME Mock Examination" /></label></div><div className="form-grid two"><label>Duration in minutes<input type="number" min="1" value={form.duration_minutes} onChange={(e) => update("duration_minutes", e.target.value)} /></label><label>Question count<input type="number" min="0" value={form.question_count} onChange={(e) => update("question_count", e.target.value)} /></label></div><div className="form-grid two"><label>Negative mark ratio<input type="number" min="0" step="0.01" value={form.negative_mark_ratio} onChange={(e) => update("negative_mark_ratio", e.target.value)} /></label><label className="checkbox-row"><input type="checkbox" checked={form.negative_marking} onChange={(e) => update("negative_marking", e.target.checked)} /> Enable negative marking</label></div><label className="checkbox-row"><input type="checkbox" checked={form.is_active} onChange={(e) => update("is_active", e.target.checked)} /> Published and available to students</label>{error && <div className="form-error">{error}</div>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : exam ? "Save configuration" : "Create exam"}</button></div></form></section></div>;
}

function NotificationsView({ users, notifications, onSent }) {
  const [recipient, setRecipient] = useState("all");
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [icon, setIcon] = useState("bell");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const recipients = useMemo(
    () => users.filter((user) => user.status === "active" && user.role === "student"),
    [users],
  );

  useEffect(() => {
    if (recipient !== "all" && !recipients.some((user) => user.id === recipient)) {
      setRecipient("all");
    }
  }, [recipient, recipients]);

  async function submit(event) {
    event.preventDefault();
    const cleanTitle = title.trim();
    const cleanMessage = message.trim();
    if (!cleanTitle || !cleanMessage) {
      setError("A title and message are required.");
      return;
    }
    const targetIds = recipient === "all"
      ? recipients.map((user) => user.id)
      : [recipient];
    if (!targetIds.length) {
      setError("There are no active student accounts to notify.");
      return;
    }
    setSending(true);
    setError("");
    try {
      const result = await sendRemoteNotifications({
        recipientIds: targetIds,
        title: cleanTitle,
        message: cleanMessage,
        icon,
      });
      if (result.error) throw result.error;
      await onSent(targetIds.length);
      setTitle("");
      setMessage("");
      setRecipient("all");
    } catch (sendError) {
      setError(sendError.message || "Unable to send notification.");
    } finally {
      setSending(false);
    }
  }

  return <>
    <SectionHeading eyebrow="COMMUNICATION" title="Notifications" />
    <div className="notification-admin-grid">
      <section className="panel notification-compose">
        <div className="panel-heading"><div><p className="eyebrow">SEND A MESSAGE</p><h3>Notify students</h3></div><div className="notification-compose-icon"><Icon name="send" size={18} /></div></div>
        <form className="notification-form" onSubmit={submit}>
          <label>Recipients<select value={recipient} onChange={(event) => setRecipient(event.target.value)}><option value="all">All active students ({recipients.length})</option>{recipients.map((user) => <option key={user.id} value={user.id}>{user.full_name || user.email} · {user.email}</option>)}</select></label>
          <label>Title<input value={title} maxLength={160} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Mock exam schedule update" /></label>
          <label>Message<textarea value={message} maxLength={1000} onChange={(event) => setMessage(event.target.value)} rows="6" placeholder="Write the message students should see in their ExamPro notification inbox…" /></label>
          <label>Notification icon<select value={icon} onChange={(event) => setIcon(event.target.value)}><option value="bell">Bell</option><option value="info">Information</option><option value="award">Achievement</option><option value="clock">Schedule</option><option value="warning">Important</option></select></label>
          <p className="notification-form-hint">The message will appear in the desktop app after the student's next background sync. Offline students receive it when they reconnect.</p>
          {error && <div className="form-error">{error}</div>}
          <div className="modal-actions"><button className="primary-button" disabled={sending}><Icon name="send" size={15} /> {sending ? "Sending…" : "Send notification"}</button></div>
        </form>
      </section>
      <section className="panel notification-history">
        <div className="panel-heading"><div><p className="eyebrow">SENT MESSAGES</p><h3>Notification history</h3></div><Pill tone="neutral">{formatNumber(notifications.length)} total</Pill></div>
        {notifications.length ? <div className="notification-history-list">{notifications.slice(0, 30).map((notification) => <article className="notification-history-item" key={notification.id}><div className="notification-history-icon"><Icon name={notification.icon || "bell"} size={16} /></div><div className="notification-history-copy"><div className="notification-history-title"><strong>{notification.title}</strong><Pill tone="neutral">{notification.user_name}</Pill></div><p>{notification.message}</p><small>Sent {formatDateTime(notification.created_at)} by {notification.sender_name || "Admin"}</small></div></article>)}</div> : <EmptyState title="No messages sent" description="Messages you send to students will appear here." />}
      </section>
    </div>
  </>;
}

function AttemptsView({ attempts }) {
  const [query, setQuery] = useState("");
  const filtered = attempts.filter((attempt) => `${attempt.user_name || ""} ${attempt.examination || ""}`.toLowerCase().includes(query.toLowerCase()));
  const completed = attempts.filter((attempt) => attempt.status === "completed").length;
  const inProgress = attempts.filter((attempt) => attempt.status === "in_progress").length;
  const timedOut = attempts.filter((attempt) => attempt.timed_out).length;
  return <><SectionHeading eyebrow="STUDENT ACTIVITY" title="Exam attempts" action={<button className="secondary-button" onClick={() => exportCsv(filtered, "exampro-attempts.csv")} disabled={!filtered.length}><Icon name="download" size={15} /> Export</button>} /><div className="sub-metrics"><div><span>Total attempts</span><strong>{formatNumber(attempts.length)}</strong></div><div><span>Completed</span><strong>{formatNumber(completed)}</strong></div><div><span>In progress</span><strong>{formatNumber(inProgress)}</strong></div><div><span>Timed out</span><strong>{formatNumber(timedOut)}</strong></div></div><section className="panel list-panel"><div className="list-toolbar"><label className="table-search wide"><Icon name="search" size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search students or exams" /></label></div><AttemptsTable attempts={filtered} /></section></>;
}

function SettingsView({ onRefresh, onLogout, refreshing, profile, dataError, lastSyncedAt }) {
  return <><SectionHeading eyebrow="SYSTEM" title="Settings" /><section className="panel settings-card settings-card-single"><div className="settings-card-heading"><div className="settings-symbol"><Icon name="settings" size={19} /></div><div><h3>Account settings</h3><span className="settings-meta">{profile?.email || "Admin account"}</span></div><Pill tone={dataError ? "danger" : "success"}>{dataError ? "Needs attention" : "Connected"}</Pill></div><div className="connection-row"><span>Status</span><strong>{dataError ? "Unable to load data" : "Online"}</strong></div><div className="connection-row"><span>Role</span><strong>{profile?.role || "Unknown"}</strong></div><div className="connection-row"><span>Last sync</span><strong>{dataError ? "Failed" : lastSyncedAt ? formatDateTime(lastSyncedAt) : "Not yet"}</strong></div>{dataError && <div className="form-error">{dataError}</div>}<div className="settings-actions"><button className="secondary-button" onClick={onRefresh}><Icon name="refresh" size={15} /> {refreshing ? "Refreshing…" : "Refresh"}</button><button className="logout-primary" onClick={onLogout}>Log out <Icon name="arrow" size={15} /></button></div></section></>;
}

function Toast({ message, onClose }) { if (!message) return null; return <div className="toast"><span><Icon name="check" size={15} /></span><strong>{message}</strong><button onClick={onClose}><Icon name="close" size={14} /></button></div>; }

export default function App() {
  const [authenticated, setAuthenticated] = useState(false);
  const [passwordRecovery, setPasswordRecovery] = useState(false);
  const [authChecked, setAuthChecked] = useState(false);
  const [data, setData] = useState(EMPTY_DATA);
  const [activeView, setActiveView] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [dataError, setDataError] = useState("");
  const [lastSyncedAt, setLastSyncedAt] = useState(null);
  const [toast, setToast] = useState("");
  const [moreOpen, setMoreOpen] = useState(false);

  function navigate(view) {
    setMoreOpen(false);
    setActiveView(view);
    window.scrollTo({ top: 0 });
  }

  useEffect(() => {
    if (!moreOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") setMoreOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = "";
    };
  }, [moreOpen]);

  function showToast(message) {
    setToast(message);
    window.setTimeout(() => setToast(""), 2400);
  }

  async function loadData(showSuccess = false) {
    if (!supabaseConfigured) return;
    setRefreshing(true);
    try {
      const remote = await fetchRemoteDashboard();
      setData(remote || EMPTY_DATA);
      setDataError("");
      setLastSyncedAt(new Date());
      if (showSuccess) showToast("Live workspace synchronized");
    } catch (error) {
      setData(EMPTY_DATA);
      setDataError(error.message || "Could not load live Supabase data.");
      showToast(error.message || "Could not load live data");
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!supabaseConfigured) {
      setAuthChecked(true);
      setLoading(false);
      return undefined;
    }
    let mounted = true;
    getCurrentSession().then(({ data: result, error }) => {
      if (!mounted) return;
      if (error) setDataError(error.message);
      const session = result?.session;
      setAuthenticated(Boolean(session));
      setAuthChecked(true);
      if (session) loadData(); else setLoading(false);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((event, session) => {
      if (!mounted) return;
      if (event === "PASSWORD_RECOVERY") {
        setPasswordRecovery(true);
        setAuthenticated(Boolean(session));
        setLoading(false);
        return;
      }
      setPasswordRecovery(false);
      setAuthenticated(Boolean(session));
      if (session) { setLoading(true); loadData(); } else { setData(EMPTY_DATA); setLoading(false); }
    });
    return () => { mounted = false; listener.subscription.unsubscribe(); };
  }, []);

  useEffect(() => {
    if (!authenticated || !supabaseConfigured) return undefined;
    return subscribeToRemoteChanges(() => loadData());
  }, [authenticated]);

  async function handleLogin(email, password) { return signIn(email, password); }

  async function handleLogout() {
    await signOut();
    setAuthenticated(false);
    setPasswordRecovery(false);
    setData(EMPTY_DATA);
    setDataError("");
    setLastSyncedAt(null);
    showToast("Signed out");
  }

  function updateQuestions(nextQuestions, message = "Question saved to Supabase") { setData((current) => ({ ...current, questions: nextQuestions })); showToast(message); }
  function updateExams(nextExams) { setData((current) => ({ ...current, exams: nextExams })); showToast("Exam configuration saved to Supabase"); }
  function updateUsers(nextUsers) { setData((current) => ({ ...current, users: nextUsers })); showToast("User account updated"); }
  async function handlePasswordReset(email) {
    const result = await sendRemotePasswordReset(email);
    if (result.error) throw result.error;
    showToast("Password reset email sent");
  }
  async function handleNotificationsSent(count) {
    await loadData();
    showToast(`${count} notification${count === 1 ? "" : "s"} sent`);
  }
  async function completePasswordRecovery() {
    await signOut();
    setPasswordRecovery(false);
    setAuthenticated(false);
    setData(EMPTY_DATA);
    showToast("Password updated; sign in again");
  }

  if (!supabaseConfigured) return <ConfigurationScreen />;
  if (passwordRecovery) return <PasswordRecoveryScreen onComplete={completePasswordRecovery} />;
  if (!authChecked || loading) return <div className="app-loading"><Logo /><span>Loading live workspace…</span></div>;
  if (!authenticated) return <LoginScreen onLogin={handleLogin} />;

  return <div className="admin-app"><Sidebar activeView={activeView} onNavigate={navigate} onLogout={handleLogout} userCount={data.users.length} /><div className="main-column"><Topbar activeView={activeView} onRefresh={() => loadData(true)} refreshing={refreshing} profile={data.currentProfile} /><main className="content-area">{dataError && <div className="form-error">Live data error: {dataError}</div>}{activeView === "overview" && <Overview data={data} onNavigate={navigate} />}{activeView === "users" && <UsersView users={data.users} onNavigate={navigate} onUserChange={updateUsers} currentProfile={data.currentProfile} onPasswordReset={handlePasswordReset} />}{activeView === "questions" && <QuestionsView questions={data.questions} onQuestionChange={updateQuestions} />}{activeView === "exams" && <ExamsView exams={data.exams} onExamChange={updateExams} />}{activeView === "attempts" && <AttemptsView attempts={data.attempts} />}{activeView === "notifications" && <NotificationsView users={data.users} notifications={data.notifications} onSent={handleNotificationsSent} />}{activeView === "settings" && <SettingsView profile={data.currentProfile} dataError={dataError} lastSyncedAt={lastSyncedAt} onRefresh={() => loadData(true)} onLogout={handleLogout} refreshing={refreshing} />}</main></div><BottomNav activeView={activeView} onNavigate={navigate} onOpenMore={() => setMoreOpen(true)} /><MoreSheet open={moreOpen} activeView={activeView} onNavigate={navigate} onClose={() => setMoreOpen(false)} onLogout={async () => { setMoreOpen(false); await handleLogout(); }} /><Toast message={toast} onClose={() => setToast("")} /></div>;
}
