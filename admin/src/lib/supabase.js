import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
// Supabase now labels browser-safe keys as publishable keys. Keep the legacy
// env name supported so existing deployments do not need a coordinated rename.
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY || import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

export const supabaseConfigured = Boolean(
  url && anonKey && !url.includes("your-project") && !anonKey.includes("your-anon")
);
export const supabase = supabaseConfigured ? createClient(url, anonKey) : null;

export async function getCurrentSession() {
  if (!supabase) return { data: { session: null }, error: null };
  return supabase.auth.getSession();
}

export async function signIn(email, password) {
  if (!supabase) {
    return { data: { session: null }, error: new Error("Supabase is not configured.") };
  }
  return supabase.auth.signInWithPassword({ email, password });
}

export async function signOut() {
  if (supabase) await supabase.auth.signOut();
}

async function readAllTable(table, options = {}) {
  if (!supabase) return { data: [], error: new Error("Supabase is not configured.") };

  const pageSize = 1000;
  const rows = [];
  for (let offset = 0; ; offset += pageSize) {
    let query = supabase.from(table).select(options.select || "*");
    if (options.orderBy) query = query.order(options.orderBy, { ascending: false });
    if (options.secondaryOrderBy) query = query.order(options.secondaryOrderBy, { ascending: false });
    const { data, error } = await query.range(offset, offset + pageSize - 1);
    if (error) return { data: null, error };
    rows.push(...(data || []));
    if (!data || data.length < pageSize) return { data: rows, error: null };
  }
}

function requireSupabase() {
  if (!supabase) throw new Error("Supabase is not configured for this deployment.");
  return supabase;
}

// Lightweight aggregate for the dashboard and question-bank metrics. Runs as a
// single SQL function instead of downloading the whole question table (the
// bank now holds ~25k rows, which made the admin panel load slowly).
export async function fetchQuestionStats() {
  const client = requireSupabase();
  const { data, error } = await client.rpc("admin_question_stats");
  if (error) {
    // Fallback for environments where the helper function is missing.
    const { count, error: countError } = await client
      .from("questions")
      .select("id", { count: "exact", head: true });
    if (countError) return { data: null, error: countError };
    return {
      data: { total: count || 0, published: count || 0, unpublished: 0, subjects: 0, examinations: [] },
      error: null,
    };
  }
  const row = Array.isArray(data) ? data[0] : data;
  return {
    data: {
      total: Number(row?.total || 0),
      published: Number(row?.published || 0),
      unpublished: Number(row?.unpublished || 0),
      subjects: Number(row?.subjects || 0),
      examinations: row?.examinations || [],
    },
    error: null,
  };
}

// Server-side paginated question search. Only one page of rows ever reaches
// the browser, so the panel stays fast regardless of bank size.
export async function fetchQuestionPage({ page = 0, pageSize = 25, search = "", exam = "all" } = {}) {
  const client = requireSupabase();
  let query = client
    .from("questions")
    .select(
      "id,legacy_id,examination,subject,topic,question_text,option_a,option_b,option_c,option_d,correct_answer,explanation,difficulty,year,marks,is_active,updated_at,deleted_at",
      { count: "exact" },
    )
    .order("updated_at", { ascending: false })
    .order("id", { ascending: false })
    .range(page * pageSize, page * pageSize + pageSize - 1);
  if (exam && exam !== "all") query = query.eq("examination", exam);
  const term = String(search || "").trim().replace(/[%_,()"'\\]/g, " ").trim();
  if (term) {
    query = query.or(
      `question_text.ilike.%${term}%,subject.ilike.%${term}%,topic.ilike.%${term}%`,
    );
  }
  const { data, error, count } = await query;
  if (error) return { data: null, count: 0, error };
  return { data: data || [], count: count || 0, error: null };
}

async function currentUserId() {
  const client = requireSupabase();
  const { data, error } = await client.auth.getUser();
  if (error) throw error;
  return data.user?.id || null;
}

export async function fetchRemoteDashboard() {
  const client = requireSupabase();
  const [{ data: authData, error: authError }, profiles, questionStats, exams, attempts, notifications, progress] = await Promise.all([
    client.auth.getUser(),
    readAllTable("profiles", {
      select: "id,email,full_name,role,status,examination,created_at",
      orderBy: "created_at",
      secondaryOrderBy: "id",
    }),
    fetchQuestionStats(),
    readAllTable("mock_exams", {
      select: "id,code,name,duration_minutes,question_count,negative_marking,negative_mark_ratio,is_active,updated_at",
      orderBy: "updated_at",
      secondaryOrderBy: "id",
    }),
    readAllTable("exam_attempts", {
      select: "id,user_id,examination,total_questions,answered_questions,current_question_index,progress_percent,duration_minutes,time_used_seconds,remaining_seconds,correct_answers,score,max_score,status,timed_out,started_at,submitted_at,created_at,updated_at",
      orderBy: "updated_at",
      secondaryOrderBy: "id",
    }),
    readAllTable("notifications", {
      select: "id,user_id,title,message,icon,created_by,created_at,updated_at",
      orderBy: "created_at",
      secondaryOrderBy: "id",
    }),
    readAllTable("student_progress", {
      select: "user_id,profile,updated_at",
      orderBy: "updated_at",
      secondaryOrderBy: "user_id",
    }),
  ]);

  const firstError = [
    authError,
    profiles.error,
    questionStats.error,
    exams.error,
    attempts.error,
    notifications.error,
    progress.error,
  ].find(Boolean);
  if (firstError) throw firstError;

  const currentProfile = (profiles.data || []).find((profile) => profile.id === authData.user?.id);
  if (!currentProfile || !["admin", "editor"].includes(currentProfile.role) || currentProfile.status !== "active") {
    throw new Error("This Auth account is not an active admin or editor.");
  }

  const namesById = new Map((profiles.data || []).map((profile) => [
    profile.id,
    profile.full_name?.trim() || profile.email || "Unknown student",
  ]));
  // The desktop app syncs each student's chosen examination and progress
  // into student_progress (the student role cannot edit profiles directly).
  // Merge that snapshot into the directory so the admin sees what students
  // selected during onboarding; an admin-edited profiles.examination always
  // stays authoritative and mirrors back down to the desktop app.
  const progressById = new Map((progress.data || []).map((row) => [
    row.user_id,
    row.profile && typeof row.profile === "object" ? row.profile : {},
  ]));
  const users = (profiles.data || []).map((profile) => {
    const synced = progressById.get(profile.id) || {};
    return {
      ...profile,
      examination: profile.examination || synced.examination || null,
    };
  });
  return {
    users,
    questionStats: questionStats.data,
    exams: exams.data || [],
    attempts: (attempts.data || []).map((attempt) => ({
      ...attempt,
      user_name: namesById.get(attempt.user_id) || "Unknown student",
    })),
    notifications: (notifications.data || []).map((notification) => ({
      ...notification,
      user_name: namesById.get(notification.user_id) || "Unknown student",
      sender_name: namesById.get(notification.created_by) || "Admin",
    })),
    currentProfile,
  };
}

export async function sendRemoteNotifications({ recipientIds, title, message, icon = "bell" }) {
  const client = requireSupabase();
  const senderId = await currentUserId();
  const rows = recipientIds.map((userId) => ({
    user_id: userId,
    title: title.trim(),
    message: message.trim(),
    icon,
    created_by: senderId,
  }));
  if (!rows.length) return { data: [], error: new Error("Select at least one active student.") };
  return client.from("notifications").insert(rows).select();
}

export async function insertRemoteQuestion(question) {
  const client = requireSupabase();
  const userId = await currentUserId();
  return client.from("questions").insert({ ...question, created_by: userId }).select().single();
}

export async function insertRemoteQuestions(questions) {
  const client = requireSupabase();
  const userId = await currentUserId();
  if (!questions.length) return { data: [], error: null };
  return client
    .from("questions")
    .insert(questions.map((question) => ({ ...question, created_by: userId })))
    .select();
}

export async function updateRemoteQuestion(id, changes) {
  const client = requireSupabase();
  return client.from("questions").update(changes).eq("id", id).select().single();
}

export async function insertRemoteExam(exam) {
  const client = requireSupabase();
  return client.from("mock_exams").insert(exam).select().single();
}

export async function updateRemoteExam(id, changes) {
  const client = requireSupabase();
  return client.from("mock_exams").update(changes).eq("id", id).select().single();
}

export async function updateRemoteProfile(id, changes) {
  const client = requireSupabase();
  return client.from("profiles").update(changes).eq("id", id).select().single();
}

export async function sendRemotePasswordReset(email) {
  const client = requireSupabase();
  return client.auth.resetPasswordForEmail(email.trim(), {
    redirectTo: `${window.location.origin}/?reset=1`,
  });
}

export async function updateCurrentPassword(password) {
  const client = requireSupabase();
  return client.auth.updateUser({ password });
}

export function subscribeToRemoteChanges(onChange) {
  if (!supabase) return () => {};
  const channel = supabase
    .channel("admin-dashboard-changes")
    .on("postgres_changes", { event: "*", schema: "public", table: "questions" }, onChange)
    .on("postgres_changes", { event: "*", schema: "public", table: "profiles" }, onChange)
    .on("postgres_changes", { event: "*", schema: "public", table: "mock_exams" }, onChange)
    .on("postgres_changes", { event: "*", schema: "public", table: "exam_attempts" }, onChange)
    .on("postgres_changes", { event: "*", schema: "public", table: "notifications" }, onChange)
    .subscribe();
  return () => supabase.removeChannel(channel);
}
