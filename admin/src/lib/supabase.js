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

async function currentUserId() {
  const client = requireSupabase();
  const { data, error } = await client.auth.getUser();
  if (error) throw error;
  return data.user?.id || null;
}

export async function fetchRemoteDashboard() {
  const client = requireSupabase();
  const [{ data: authData, error: authError }, profiles, questions, exams, attempts, notifications, progress] = await Promise.all([
    client.auth.getUser(),
    readAllTable("profiles", {
      select: "id,email,full_name,role,status,examination,created_at",
      orderBy: "created_at",
      secondaryOrderBy: "id",
    }),
    readAllTable("questions", {
      select: "id,legacy_id,examination,subject,topic,question_text,option_a,option_b,option_c,option_d,correct_answer,explanation,difficulty,year,marks,is_active,updated_at,deleted_at",
      orderBy: "updated_at",
      secondaryOrderBy: "id",
    }),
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
    questions.error,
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
    questions: questions.data || [],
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
