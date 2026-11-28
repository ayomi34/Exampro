import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

export const supabaseConfigured = Boolean(url && anonKey);
export const supabase = supabaseConfigured ? createClient(url, anonKey) : null;

export async function getCurrentSession() {
  if (!supabase) return { session: null, error: null };
  return supabase.auth.getSession();
}

export async function signIn(email, password) {
  if (!supabase) return { data: { session: null }, error: null };
  return supabase.auth.signInWithPassword({ email, password });
}

export async function signOut() {
  if (supabase) await supabase.auth.signOut();
}

async function readTable(table, options = {}) {
  if (!supabase) return { data: null, error: null };
  let query = supabase.from(table).select(options.select || "*");
  if (options.orderBy) query = query.order(options.orderBy, { ascending: false });
  if (options.limit) query = query.limit(options.limit);
  return query;
}

export async function fetchRemoteDashboard() {
  if (!supabase) return null;
  const [profiles, questions, exams, attempts] = await Promise.all([
    readTable("profiles", { select: "id,email,full_name,role,status,examination,created_at", orderBy: "created_at", limit: 100 }),
    readTable("questions", { select: "id,examination,subject,topic,question_text,correct_answer,difficulty,marks,is_active,updated_at", orderBy: "updated_at", limit: 100 }),
    readTable("mock_exams", { select: "id,code,name,duration_minutes,question_count,negative_marking,negative_mark_ratio,is_active,updated_at", orderBy: "updated_at", limit: 50 }),
    readTable("exam_attempts", { select: "id,user_id,examination,total_questions,correct_answers,score,max_score,status,timed_out,submitted_at,created_at", orderBy: "created_at", limit: 100 }),
  ]);

  const firstError = [profiles, questions, exams, attempts].find((result) => result?.error)?.error;
  if (firstError) throw firstError;
  return {
    users: profiles.data || [],
    questions: questions.data || [],
    exams: exams.data || [],
    attempts: attempts.data || [],
  };
}

export async function insertRemoteQuestion(question) {
  if (!supabase) return { data: { ...question, id: `local-${Date.now()}` }, error: null };
  return supabase.from("questions").insert(question).select().single();
}

export async function updateRemoteQuestion(id, changes) {
  if (!supabase) return { data: { id, ...changes }, error: null };
  return supabase.from("questions").update(changes).eq("id", id).select().single();
}

export function subscribeToRemoteChanges(onChange) {
  if (!supabase) return () => {};
  const channel = supabase
    .channel("admin-dashboard-changes")
    .on("postgres_changes", { event: "*", schema: "public", table: "questions" }, onChange)
    .on("postgres_changes", { event: "*", schema: "public", table: "profiles" }, onChange)
    .subscribe();
  return () => supabase.removeChannel(channel);
}
