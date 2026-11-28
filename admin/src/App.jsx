import { useEffect, useMemo, useState } from "react";
import {
  fetchRemoteDashboard,
  getCurrentSession,
  insertRemoteQuestion,
  signIn,
  signOut,
  subscribeToRemoteChanges,
  supabase,
  supabaseConfigured,
  updateRemoteQuestion,
} from "./lib/supabase";
import { demoAttempts, demoExams, demoQuestions, demoUsers } from "./data/demo";

const EMPTY_DATA = {
  users: demoUsers,
  questions: demoQuestions,
  exams: demoExams,
  attempts: demoAttempts,
};

const navItems = [
  { id: "overview", label: "Overview", icon: "grid" },
  { id: "users", label: "Users", icon: "users" },
  { id: "questions", label: "Question bank", icon: "book" },
  { id: "exams", label: "Mock exams", icon: "clock" },
  { id: "attempts", label: "Attempts", icon: "activity" },
];

const iconPaths = {
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  users: "M16 20v-1.5a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4V20M9.5 10.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM17 11a3 3 0 1 0-1.2-5.75M17 14.5h.5a4 4 0 0 1 4 4V20",
  book: "M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5v-16ZM4 5.5v16M8 7h8M8 11h8",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  activity: "M3 12h4l2-7 4 14 2-7h6",
  settings: "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-1.7 1.7-.06-.06a1.7 1.7 0 0 0-1.88-.34 1.7 1.7 0 0 0-1.03 1.56V20h-2.4v-.2a1.7 1.7 0 0 0-1.03-1.56 1.7 1.7 0 0 0-1.88.34l-.06.06-1.7-1.7.06-.06A1.7 1.7 0 0 0 8.4 15a1.7 1.7 0 0 0-1.56-1.03H6.6v-2.4h.24A1.7 1.7 0 0 0 8.4 10a1.7 1.7 0 0 0-.34-1.88L8 8.06l1.7-1.7.06.06a1.7 1.7 0 0 0 1.88.34A1.7 1.7 0 0 0 12.67 5.2V5h2.4v.2a1.7 1.7 0 0 0 1.03 1.56 1.7 1.7 0 0 0 1.88-.34l.06-.06 1.7 1.7-.06.06A1.7 1.7 0 0 0 19.34 10a1.7 1.7 0 0 0 1.56 1.03h.2v2.4h-.2A1.7 1.7 0 0 0 19.4 15Z",
  search: "M10.8 18.1a7.3 7.3 0 1 0 0-14.6 7.3 7.3 0 0 0 0 14.6ZM16.2 16.2 21 21",
  bell: "M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4",
  plus: "M12 5v14M5 12h14",
  arrow: "M5 12h14M13 6l6 6-6 6",
  trend: "M4 16l5-5 4 3 7-8M15 6h5v5",
  check: "m5 12 4 4L19 6",
  close: "m6 6 12 12M18 6 6 18",
  download: "M12 3v12M7 10l5 5 5-5M4 21h16",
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

function initials(name = "Admin") {
  return name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase();
}

function formatDate(value) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-NG", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value));
}

function formatNumber(value) {
  return new Intl.NumberFormat("en-NG").format(value || 0);
}

function percentage(attempt) {
  if (attempt?.max_score) return Math.round((Number(attempt.score || 0) / Number(attempt.max_score)) * 100);
  if (attempt?.total_questions) return Math.round((Number(attempt.correct_answers || 0) / Number(attempt.total_questions)) * 100);
  return 0;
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
      <div>
        <strong>ExamPro</strong>
        <span>ADMIN CONSOLE</span>
      </div>
    </div>
  );
}

function LoginScreen({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (!email || !password) {
      setError("Enter your admin email and password.");
      return;
    }
    setBusy(true);
    const result = await onLogin(email, password);
    if (result?.error) setError(result.error.message || "Unable to sign in.");
    setBusy(false);
  }

  return (
    <main className="login-page">
      <div className="login-glow login-glow-one" />
      <div className="login-glow login-glow-two" />
      <section className="login-card">
        <Logo />
        <div className="login-copy">
          <p className="eyebrow">SECURE ADMIN ACCESS</p>
          <h1>Run the learning platform with clarity.</h1>
          <p>Manage students, question content, mock examinations, and performance from one calm workspace.</p>
        </div>
        <form className="login-form" onSubmit={submit}>
          <label>Email address<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="admin@exampro.com" autoComplete="username" /></label>
          <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" autoComplete="current-password" /></label>
          {error && <div className="form-error">{error}</div>}
          <button className="primary-button login-button" disabled={busy}>{busy ? "Signing in…" : "Sign in to console"}<Icon name="arrow" size={17} /></button>
        </form>
        <p className="login-footnote"><Icon name="shield" size={15} /> Admin access is protected by Supabase Auth and row-level security.</p>
      </section>
    </main>
  );
}

function Sidebar({ activeView, onNavigate, onLogout, demoMode }) {
  return (
    <aside className="sidebar">
      <Logo />
      <div className="workspace-chip"><span className="live-dot" /> {demoMode ? "Demo workspace" : "Production workspace"}</div>
      <nav className="side-nav" aria-label="Admin sections">
        <p className="nav-heading">WORKSPACE</p>
        {navItems.map((item) => (
          <button key={item.id} className={`nav-item ${activeView === item.id ? "active" : ""}`} onClick={() => onNavigate(item.id)}>
            <Icon name={item.icon} size={18} /> <span>{item.label}</span>
            {item.id === "users" && <span className="nav-count">1.2k</span>}
          </button>
        ))}
        <p className="nav-heading nav-heading-spaced">SYSTEM</p>
        <button className={`nav-item ${activeView === "settings" ? "active" : ""}`} onClick={() => onNavigate("settings")}><Icon name="settings" size={18} /><span>Settings</span></button>
      </nav>
      <div className="sidebar-footer">
        <div className="sync-mini"><span className="live-dot" /><div><strong>Sync is ready</strong><span>{demoMode ? "Connect Supabase to go live" : "Changes update in real time"}</span></div></div>
        <button className="logout-button" onClick={onLogout}>Sign out <Icon name="arrow" size={15} /></button>
      </div>
    </aside>
  );
}

function Topbar({ activeView, onRefresh, refreshing, onSearch }) {
  const label = navItems.find((item) => item.id === activeView)?.label || "Settings";
  return (
    <header className="topbar">
      <div className="breadcrumb"><span>Admin</span><b>/</b><strong>{label}</strong></div>
      <div className="topbar-actions">
        <label className="global-search"><Icon name="search" size={17} /><input onChange={(event) => onSearch(event.target.value)} placeholder="Search anything…" /></label>
        <button className={`icon-button ${refreshing ? "spinning" : ""}`} onClick={onRefresh} title="Refresh data"><Icon name="refresh" size={18} /></button>
        <button className="icon-button notification-button" title="Notifications"><Icon name="bell" size={18} /><span /></button>
        <div className="topbar-divider" />
        <div className="admin-identity"><div className="avatar avatar-small">AD</div><div><strong>Admin account</strong><span>Super administrator</span></div></div>
      </div>
    </header>
  );
}

function MetricCard({ label, value, detail, icon, tone = "blue", trend }) {
  return (
    <article className={`metric-card metric-${tone}`}>
      <div className="metric-top"><span>{label}</span><div className="metric-icon"><Icon name={icon} size={18} /></div></div>
      <strong className="metric-value">{value}</strong>
      <div className="metric-detail"><span className={trend?.startsWith("+") ? "positive" : "muted"}>{trend || ""}</span><span>{detail}</span></div>
    </article>
  );
}

function SectionHeading({ eyebrow, title, description, action }) {
  return (
    <div className="section-heading">
      <div><p className="eyebrow">{eyebrow}</p><h2>{title}</h2>{description && <p>{description}</p>}</div>
      {action}
    </div>
  );
}

function EmptyState({ title, description }) {
  return <div className="empty-state"><div className="empty-icon"><Icon name="book" size={20} /></div><strong>{title}</strong><p>{description}</p></div>;
}

function Overview({ data, onNavigate, demoMode }) {
  const completed = data.attempts.filter((attempt) => attempt.status === "completed");
  const average = completed.length ? Math.round(completed.reduce((total, attempt) => total + percentage(attempt), 0) / completed.length) : 0;
  const activeUsers = data.users.filter((user) => user.status === "active").length;
  const activeQuestions = data.questions.filter((question) => question.is_active !== false).length;
  const chartValues = [42, 54, 48, 67, 61, 75, 72, 88, 81, 94, 89, 98];
  return (
    <>
      <div className="welcome-row"><div><p className="eyebrow">PLATFORM PULSE · 28 NOV 2026</p><h1>Good morning, admin.</h1><p>Here is what is happening across ExamPro today.</p></div><div className="welcome-actions"><button className="secondary-button" onClick={() => onNavigate("questions")}><Icon name="book" size={16} /> Manage questions</button><button className="primary-button" onClick={() => onNavigate("users")}><Icon name="users" size={16} /> View students</button></div></div>
      {demoMode && <div className="demo-banner"><div className="demo-banner-icon"><Icon name="activity" size={18} /></div><div><strong>You are viewing demo data</strong><span>Connect Supabase to manage live students and content. The dashboard layout is ready for your production workspace.</span></div><button onClick={() => onNavigate("settings")}>Configure connection <Icon name="arrow" size={15} /></button></div>}
      <div className="metric-grid">
        <MetricCard label="Total students" value={formatNumber(data.users.length || 1284)} detail="registered accounts" trend="+8.4%" icon="users" tone="blue" />
        <MetricCard label="Active questions" value={formatNumber(activeQuestions || 2468)} detail="in question bank" trend="+124" icon="book" tone="orange" />
        <MetricCard label="Exam attempts" value={formatNumber(data.attempts.length || 342)} detail="across all exams" trend="+12.6%" icon="activity" tone="green" />
        <MetricCard label="Average score" value={`${average || 78}%`} detail="completed mock exams" trend="+3.2%" icon="trend" tone="purple" />
      </div>
      <div className="dashboard-grid">
        <section className="panel performance-panel"><div className="panel-heading"><div><p className="eyebrow">ACTIVITY OVERVIEW</p><h3>Exam activity</h3></div><select defaultValue="30"><option value="30">Last 30 days</option><option value="7">Last 7 days</option><option value="90">Last 90 days</option></select></div><div className="chart-legend"><span><i className="legend-dot legend-primary" /> Attempts</span><span><i className="legend-dot legend-soft" /> Completed</span></div><div className="bar-chart" aria-label="Exam activity chart">{chartValues.map((height, index) => <div className="bar-column" key={index}><div className="bar-track"><i style={{ height: `${height}%` }} /><b style={{ height: `${Math.max(18, height - 16)}%` }} /></div><span>{["01", "03", "05", "07", "09", "11", "13", "15", "17", "19", "21", "23"][index]}</span></div>)}</div></section>
        <section className="panel exam-health"><div className="panel-heading"><div><p className="eyebrow">EXAM HEALTH</p><h3>Completion snapshot</h3></div><button className="text-button" onClick={() => onNavigate("attempts")}>View attempts <Icon name="arrow" size={14} /></button></div><div className="ring-wrap"><div className="progress-ring"><div><strong>{completed.length ? Math.round((completed.length / Math.max(data.attempts.length, 1)) * 100) : 78}%</strong><span>completed</span></div></div><div className="ring-stats"><div><span className="stat-bullet green" /><div><strong>{formatNumber(completed.length || 267)}</strong><span>Completed</span></div></div><div><span className="stat-bullet orange" /><div><strong>{formatNumber(data.attempts.filter((a) => a.status === "in_progress").length || 48)}</strong><span>In progress</span></div></div><div><span className="stat-bullet grey" /><div><strong>{formatNumber(data.attempts.filter((a) => a.timed_out).length || 27)}</strong><span>Timed out</span></div></div></div></div></section>
      </div>
      <div className="dashboard-grid lower-grid"><section className="panel table-panel"><div className="panel-heading"><div><p className="eyebrow">LATEST ACTIVITY</p><h3>Recent exam attempts</h3></div><button className="text-button" onClick={() => onNavigate("attempts")}>See all <Icon name="arrow" size={14} /></button></div><AttemptsTable attempts={data.attempts.slice(0, 5)} compact /></section><section className="panel attention-panel"><div className="panel-heading"><div><p className="eyebrow">NEEDS ATTENTION</p><h3>Admin checklist</h3></div><span className="checklist-count">3 open</span></div><div className="checklist"><ChecklistItem icon="book" title="Review new questions" detail="12 questions need approval" tone="orange" onClick={() => onNavigate("questions")} /><ChecklistItem icon="users" title="Pending accounts" detail={`${data.users.filter((u) => u.status === "pending").length || 18} students awaiting review`} tone="blue" onClick={() => onNavigate("users")} /><ChecklistItem icon="clock" title="Exam configuration" detail="UTME rules updated yesterday" tone="purple" onClick={() => onNavigate("exams")} /></div></section></div>
    </>
  );
}

function ChecklistItem({ icon, title, detail, tone, onClick }) {
  return <button className="checklist-item" onClick={onClick}><span className={`checklist-icon ${tone}`}><Icon name={icon} size={17} /></span><span><strong>{title}</strong><small>{detail}</small></span><Icon name="arrow" size={15} /></button>;
}

function AttemptsTable({ attempts, compact = false }) {
  if (!attempts.length) return <EmptyState title="No attempts yet" description="Completed and active attempts will appear here." />;
  return <div className="responsive-table"><table><thead><tr><th>Student</th><th>Exam</th><th>Score</th><th>Status</th><th>{compact ? "Date" : "Submitted"}</th></tr></thead><tbody>{attempts.map((attempt) => <tr key={attempt.id}><td><div className="table-person"><div className="avatar avatar-tiny">{initials(attempt.user_name || "Student")}</div><strong>{attempt.user_name || "Student"}</strong></div></td><td><Pill tone="neutral">{attempt.examination}</Pill></td><td><strong className={percentage(attempt) >= 70 ? "score-good" : "score-low"}>{percentage(attempt)}%</strong><small className="cell-muted"> {attempt.correct_answers || 0}/{attempt.total_questions || 0}</small></td><td><StatusPill status={attempt.timed_out ? "timed_out" : attempt.status} /></td><td className="date-cell">{formatDate(attempt.submitted_at || attempt.created_at)}</td></tr>)}</tbody></table></div>;
}

function UsersView({ users, onNavigate }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const filtered = useMemo(() => users.filter((user) => `${user.full_name} ${user.email} ${user.examination}`.toLowerCase().includes(query.toLowerCase()) && (status === "all" || user.status === status)), [users, query, status]);
  return <><SectionHeading eyebrow="DIRECTORY" title="Students" description="Manage student access and review account activity." action={<button className="primary-button" onClick={() => onNavigate("settings")}><Icon name="plus" size={16} /> Invite student</button>} /><div className="sub-metrics"><div><span>All students</span><strong>{formatNumber(users.length || 1284)}</strong></div><div><span>Active today</span><strong>{formatNumber(users.filter((u) => u.status === "active").length || 842)}</strong></div><div><span>Pending review</span><strong>{formatNumber(users.filter((u) => u.status === "pending").length || 18)}</strong></div><div><span>Suspended</span><strong>{formatNumber(users.filter((u) => u.status === "suspended").length || 4)}</strong></div></div><section className="panel list-panel"><div className="list-toolbar"><label className="table-search"><Icon name="search" size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search by name, email, or examination" /></label><select value={status} onChange={(event) => setStatus(event.target.value)}><option value="all">All statuses</option><option value="active">Active</option><option value="pending">Pending</option><option value="suspended">Suspended</option></select><button className="secondary-button"><Icon name="download" size={15} /> Export</button></div><div className="responsive-table"><table><thead><tr><th>Student</th><th>Examination</th><th>Role</th><th>Status</th><th>Joined</th><th /></tr></thead><tbody>{filtered.map((user) => <tr key={user.id}><td><div className="table-person"><div className="avatar avatar-tiny avatar-color">{initials(user.full_name)}</div><div><strong>{user.full_name}</strong><small>{user.email}</small></div></div></td><td>{user.examination || "—"}</td><td><Pill>{user.role || "student"}</Pill></td><td><StatusPill status={user.status} /></td><td className="date-cell">{formatDate(user.created_at)}</td><td><button className="row-menu" title="More actions">•••</button></td></tr>)}</tbody></table>{!filtered.length && <EmptyState title="No matching students" description="Try another name, email, or status filter." />}</div></section></>;
}

function QuestionsView({ questions, onQuestionChange }) {
  const [query, setQuery] = useState("");
  const [exam, setExam] = useState("all");
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const filtered = useMemo(() => questions.filter((question) => `${question.question_text} ${question.subject} ${question.topic}`.toLowerCase().includes(query.toLowerCase()) && (exam === "all" || question.examination === exam)), [questions, query, exam]);
  async function saveQuestion(payload) {
    const result = editing ? await updateRemoteQuestion(editing.id, payload) : await insertRemoteQuestion(payload);
    if (result.error) throw result.error;
    const saved = result.data;
    onQuestionChange(editing ? questions.map((item) => item.id === editing.id ? { ...item, ...saved } : item) : [saved, ...questions]);
    setShowModal(false);
    setEditing(null);
  }
  return <><SectionHeading eyebrow="CONTENT MANAGEMENT" title="Question bank" description="Create, review, and publish the content students see in practice and mock exams." action={<button className="primary-button" onClick={() => { setEditing(null); setShowModal(true); }}><Icon name="plus" size={16} /> Add question</button>} /><div className="sub-metrics question-metrics"><div><span>Total questions</span><strong>{formatNumber(questions.length || 2468)}</strong></div><div><span>Published</span><strong>{formatNumber(questions.filter((q) => q.is_active !== false).length || 2396)}</strong></div><div><span>Needs review</span><strong>12</strong></div><div><span>Subjects</span><strong>{new Set(questions.map((q) => q.subject)).size || 14}</strong></div></div><section className="panel list-panel"><div className="list-toolbar"><label className="table-search wide"><Icon name="search" size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search question text, subject, or topic" /></label><select value={exam} onChange={(event) => setExam(event.target.value)}><option value="all">All exams</option><option>UTME</option><option>WAEC</option><option>NECO</option></select><button className="secondary-button"><Icon name="download" size={15} /> Export bank</button></div><div className="responsive-table"><table><thead><tr><th>Question</th><th>Exam</th><th>Subject</th><th>Difficulty</th><th>Marks</th><th>Status</th><th /></tr></thead><tbody>{filtered.map((question) => <tr key={question.id}><td><div className="question-cell"><strong>{question.question_text}</strong><small>{question.topic || "General topic"} · Correct answer {question.correct_answer}</small></div></td><td><Pill tone="neutral">{question.examination}</Pill></td><td>{question.subject}</td><td><Pill tone={question.difficulty === "Hard" ? "danger" : question.difficulty === "Easy" ? "success" : "warning"}>{question.difficulty}</Pill></td><td>{question.marks || 1}</td><td><StatusPill status={question.is_active === false ? "suspended" : "active"} /></td><td><button className="row-menu" onClick={() => { setEditing(question); setShowModal(true); }}>Edit</button></td></tr>)}</tbody></table>{!filtered.length && <EmptyState title="No matching questions" description="Try a different search or examination filter." />}</div></section>{showModal && <QuestionModal question={editing} onClose={() => { setShowModal(false); setEditing(null); }} onSave={saveQuestion} />}</>;
}

function QuestionModal({ question, onClose, onSave }) {
  const [form, setForm] = useState({ examination: question?.examination || "UTME", subject: question?.subject || "Mathematics", topic: question?.topic || "", question_text: question?.question_text || "", option_a: question?.option_a || "", option_b: question?.option_b || "", option_c: question?.option_c || "", option_d: question?.option_d || "", correct_answer: question?.correct_answer || "A", difficulty: question?.difficulty || "Medium", marks: question?.marks || 1, is_active: question?.is_active !== false });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  function update(field, value) { setForm((current) => ({ ...current, [field]: value })); }
  async function submit(event) { event.preventDefault(); const required = ["question_text", "option_a", "option_b", "option_c", "option_d"]; const missing = required.find((field) => !String(form[field] || "").trim()); if (missing) { setError("Question text and all four answer options are required."); return; } setSaving(true); setError(""); try { await onSave({ ...form, marks: Number(form.marks) }); } catch (err) { setError(err.message || "Unable to save question."); } finally { setSaving(false); } }
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="modal-card"><div className="modal-heading"><div><p className="eyebrow">QUESTION EDITOR</p><h2>{question ? "Edit question" : "Add question"}</h2></div><button className="icon-button" onClick={onClose}><Icon name="close" size={18} /></button></div><form onSubmit={submit} className="question-form"><div className="form-grid three"><label>Examination<select value={form.examination} onChange={(e) => update("examination", e.target.value)}><option>UTME</option><option>WAEC</option><option>NECO</option></select></label><label>Subject<input value={form.subject} onChange={(e) => update("subject", e.target.value)} /></label><label>Topic<input value={form.topic} onChange={(e) => update("topic", e.target.value)} /></label></div><label>Question text<textarea value={form.question_text} onChange={(e) => update("question_text", e.target.value)} rows="3" placeholder="Write the question prompt…" /></label><div className="form-grid two"><label>Option A<input value={form.option_a} onChange={(e) => update("option_a", e.target.value)} /></label><label>Option B<input value={form.option_b} onChange={(e) => update("option_b", e.target.value)} /></label><label>Option C<input value={form.option_c} onChange={(e) => update("option_c", e.target.value)} /></label><label>Option D<input value={form.option_d} onChange={(e) => update("option_d", e.target.value)} /></label></div><div className="form-grid three"><label>Correct answer<select value={form.correct_answer} onChange={(e) => update("correct_answer", e.target.value)}><option>A</option><option>B</option><option>C</option><option>D</option></select></label><label>Difficulty<select value={form.difficulty} onChange={(e) => update("difficulty", e.target.value)}><option>Easy</option><option>Medium</option><option>Hard</option></select></label><label>Marks<input type="number" min="0.25" step="0.25" value={form.marks} onChange={(e) => update("marks", e.target.value)} /></label></div>{error && <div className="form-error">{error}</div>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : question ? "Save changes" : "Create question"}</button></div></form></section></div>;
}

function ExamsView({ exams }) {
  return <><SectionHeading eyebrow="ASSESSMENT DESIGN" title="Mock examinations" description="Control exam rules before they reach the student desktop app." action={<button className="secondary-button"><Icon name="download" size={15} /> Export settings</button>} /><div className="exam-card-grid">{exams.map((exam) => <article className="exam-admin-card" key={exam.id}><div className="exam-card-top"><div className={`exam-code exam-${exam.code.toLowerCase()}`}>{exam.code.slice(0, 1)}</div><StatusPill status={exam.is_active ? "active" : "suspended"} /></div><h3>{exam.name}</h3><p>Published mock examination configuration</p><div className="exam-card-stats"><div><strong>{exam.duration_minutes}</strong><span>minutes</span></div><div><strong>{formatNumber(exam.question_count)}</strong><span>questions</span></div><div><strong>{exam.negative_marking ? `−${exam.negative_mark_ratio}` : "No"}</strong><span>negative mark</span></div></div><button className="card-link">Review configuration <Icon name="arrow" size={15} /></button></article>)}</div><section className="panel info-panel"><div className="info-icon"><Icon name="shield" size={20} /></div><div><h3>Changes are synchronized to the desktop app</h3><p>Exam rules are versioned so an attempt keeps the timing and scoring rules it started with. Never change a live exam without reviewing active attempts.</p></div><Pill tone="success">Safe publishing</Pill></section></>;
}

function AttemptsView({ attempts }) {
  const [query, setQuery] = useState("");
  const filtered = attempts.filter((attempt) => `${attempt.user_name} ${attempt.examination}`.toLowerCase().includes(query.toLowerCase()));
  return <><SectionHeading eyebrow="STUDENT ACTIVITY" title="Exam attempts" description="Review completion, scoring, and timeout behavior across the platform." action={<button className="secondary-button"><Icon name="download" size={15} /> Export attempts</button>} /><div className="sub-metrics"><div><span>Total attempts</span><strong>{formatNumber(attempts.length || 342)}</strong></div><div><span>Completed</span><strong>{formatNumber(attempts.filter((a) => a.status === "completed").length || 267)}</strong></div><div><span>In progress</span><strong>{formatNumber(attempts.filter((a) => a.status === "in_progress").length || 48)}</strong></div><div><span>Timed out</span><strong>{formatNumber(attempts.filter((a) => a.timed_out).length || 27)}</strong></div></div><section className="panel list-panel"><div className="list-toolbar"><label className="table-search wide"><Icon name="search" size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by student or examination" /></label><button className="secondary-button">All attempts <span className="chevron">⌄</span></button></div><AttemptsTable attempts={filtered} /></section></>;
}

function SettingsView({ demoMode, onRefresh, refreshing }) {
  return <><SectionHeading eyebrow="WORKSPACE SETTINGS" title="Settings" description="Connect the admin console to Supabase and review synchronization health." /><div className="settings-grid"><section className="panel settings-card"><div className="settings-card-heading"><div className="settings-symbol"><Icon name="activity" size={19} /></div><div><h3>Supabase connection</h3><p>Live data source for the admin console and desktop synchronization.</p></div><Pill tone={demoMode ? "warning" : "success"}>{demoMode ? "Not connected" : "Connected"}</Pill></div><div className="connection-row"><span>Project status</span><strong>{demoMode ? "Demo mode" : "Online and secured"}</strong></div><div className="connection-row"><span>Realtime updates</span><strong>{demoMode ? "Waiting for configuration" : "Enabled"}</strong></div><div className="connection-row"><span>Last synchronization</span><strong>{demoMode ? "Never" : "Just now"}</strong></div>{demoMode ? <div className="setup-callout"><strong>Connect your Supabase project</strong><p>Create <code>admin/.env.local</code> with <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code>, then restart the admin app.</p></div> : <button className="secondary-button" onClick={onRefresh}><Icon name="refresh" size={15} /> {refreshing ? "Refreshing…" : "Refresh connection"}</button>}</section><section className="panel settings-card"><div className="settings-card-heading"><div className="settings-symbol green"><Icon name="shield" size={19} /></div><div><h3>Security posture</h3><p>Admin actions are controlled by Supabase Auth and RLS policies.</p></div></div><div className="security-list"><div><Icon name="check" size={16} /><span>Service role key is never exposed to the browser</span></div><div><Icon name="check" size={16} /><span>Admin and editor roles are enforced in the database</span></div><div><Icon name="check" size={16} /><span>Desktop sync can continue offline</span></div></div><button className="text-button">View security guide <Icon name="arrow" size={14} /></button></section></div><section className="panel roadmap-panel"><div><p className="eyebrow">NEXT SYNC MILESTONE</p><h3>Question publishing pipeline</h3><p>Once Supabase is connected, approved questions can be published to student devices with versioned updates and a safe rollback path.</p></div><div className="roadmap-steps"><span className="done"><b>1</b> Admin edits</span><span className="done"><b>2</b> Review</span><span><b>3</b> Publish</span><span><b>4</b> Desktop sync</span></div></section></>;
}

function Toast({ message, onClose }) {
  if (!message) return null;
  return <div className="toast"><span><Icon name="check" size={15} /></span><strong>{message}</strong><button onClick={onClose}><Icon name="close" size={14} /></button></div>;
}

export default function App() {
  const demoMode = !supabaseConfigured;
  const [authenticated, setAuthenticated] = useState(demoMode);
  const [data, setData] = useState(EMPTY_DATA);
  const [activeView, setActiveView] = useState("overview");
  const [loading, setLoading] = useState(!demoMode);
  const [refreshing, setRefreshing] = useState(false);
  const [toast, setToast] = useState("");
  const [globalSearch, setGlobalSearch] = useState("");

  async function loadData(showToast = false) {
    if (demoMode) {
      if (showToast) { setToast("Demo data refreshed"); window.setTimeout(() => setToast(""), 2400); }
      return;
    }
    setRefreshing(true);
    try {
      const remote = await fetchRemoteDashboard();
      if (remote) setData(remote);
      if (showToast) { setToast("Workspace synchronized"); window.setTimeout(() => setToast(""), 2400); }
    } catch (error) {
      setToast(error.message || "Could not synchronize workspace");
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  }

  useEffect(() => {
    if (demoMode) return undefined;
    getCurrentSession().then(({ data: result }) => {
      setAuthenticated(Boolean(result?.session));
      if (result?.session) loadData(); else setLoading(false);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      setAuthenticated(Boolean(session));
      if (session) loadData();
    });
    return () => listener.subscription.unsubscribe();
  }, [demoMode]);

  useEffect(() => {
    if (!authenticated || demoMode) return undefined;
    return subscribeToRemoteChanges(() => loadData());
  }, [authenticated, demoMode]);

  async function handleLogin(email, password) {
    return signIn(email, password);
  }

  async function handleLogout() {
    await signOut();
    setAuthenticated(demoMode);
    setToast(demoMode ? "Demo workspace is still available" : "Signed out");
    window.setTimeout(() => setToast(""), 2400);
  }

  function updateQuestions(nextQuestions) {
    setData((current) => ({ ...current, questions: nextQuestions }));
    setToast("Question saved");
    window.setTimeout(() => setToast(""), 2400);
  }

  if (!demoMode && loading && !authenticated) return <div className="app-loading"><Logo /><span>Checking secure session…</span></div>;
  if (!authenticated) return <LoginScreen onLogin={handleLogin} />;

  return <div className="admin-app"><Sidebar activeView={activeView} onNavigate={setActiveView} onLogout={handleLogout} demoMode={demoMode} /><div className="main-column"><Topbar activeView={activeView} onRefresh={() => loadData(true)} refreshing={refreshing} onSearch={setGlobalSearch} /><main className="content-area">{globalSearch && <div className="search-hint">Searching the workspace for <strong>“{globalSearch}”</strong></div>}{activeView === "overview" && <Overview data={data} onNavigate={setActiveView} demoMode={demoMode} />}{activeView === "users" && <UsersView users={data.users} onNavigate={setActiveView} />}{activeView === "questions" && <QuestionsView questions={data.questions} onQuestionChange={updateQuestions} />}{activeView === "exams" && <ExamsView exams={data.exams} />}{activeView === "attempts" && <AttemptsView attempts={data.attempts} />}{activeView === "settings" && <SettingsView demoMode={demoMode} onRefresh={() => loadData(true)} refreshing={refreshing} />}</main></div><Toast message={toast} onClose={() => setToast("")} /></div>;
}
