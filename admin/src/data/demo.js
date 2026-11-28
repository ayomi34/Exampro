export const demoUsers = [
  { id: "u-001", full_name: "Adaeze Okonkwo", email: "adaeze@example.com", examination: "UTME", status: "active", role: "student", created_at: "2026-11-27T09:12:00Z" },
  { id: "u-002", full_name: "Daniel Mensah", email: "daniel@example.com", examination: "WAEC", status: "active", role: "student", created_at: "2026-11-26T14:40:00Z" },
  { id: "u-003", full_name: "Fatima Bello", email: "fatima@example.com", examination: "NECO", status: "pending", role: "student", created_at: "2026-11-25T10:05:00Z" },
  { id: "u-004", full_name: "Chinonso Eze", email: "chinonso@example.com", examination: "UTME", status: "suspended", role: "student", created_at: "2026-11-23T16:20:00Z" },
  { id: "u-005", full_name: "Mariam Yusuf", email: "mariam@example.com", examination: "WAEC", status: "active", role: "student", created_at: "2026-11-22T08:34:00Z" },
  { id: "u-006", full_name: "Samuel Adeyemi", email: "samuel@example.com", examination: "UTME", status: "active", role: "student", created_at: "2026-11-20T11:56:00Z" },
];

export const demoQuestions = [
  { id: "q-001", examination: "UTME", subject: "Mathematics", topic: "Algebra", question_text: "If 3x + 5 = 20, what is the value of x?", option_a: "5", option_b: "10", option_c: "15", option_d: "25", correct_answer: "A", difficulty: "Easy", marks: 1, is_active: true, updated_at: "2026-11-28T08:32:00Z" },
  { id: "q-002", examination: "WAEC", subject: "English Language", topic: "Grammar", question_text: "Choose the word that best completes the sentence.", option_a: "Was", option_b: "Were", option_c: "Are", option_d: "Be", correct_answer: "C", difficulty: "Medium", marks: 1, is_active: true, updated_at: "2026-11-27T13:10:00Z" },
  { id: "q-003", examination: "NECO", subject: "Biology", topic: "Cell Biology", question_text: "Which organelle is responsible for energy production?", option_a: "Nucleus", option_b: "Mitochondrion", option_c: "Ribosome", option_d: "Cell wall", correct_answer: "B", difficulty: "Medium", marks: 1, is_active: true, updated_at: "2026-11-27T10:48:00Z" },
  { id: "q-004", examination: "UTME", subject: "Physics", topic: "Mechanics", question_text: "A body at rest remains at rest unless acted upon by an external force.", option_a: "Newton's first law", option_b: "Newton's second law", option_c: "Newton's third law", option_d: "Law of gravitation", correct_answer: "D", difficulty: "Hard", marks: 2, is_active: false, updated_at: "2026-11-26T16:25:00Z" },
  { id: "q-005", examination: "WAEC", subject: "Chemistry", topic: "Acids and Bases", question_text: "What is the pH of a neutral solution at room temperature?", option_a: "1", option_b: "7", option_c: "10", option_d: "14", correct_answer: "B", difficulty: "Easy", marks: 1, is_active: true, updated_at: "2026-11-26T09:44:00Z" },
  { id: "q-006", examination: "UTME", subject: "Government", topic: "Civic Rights", question_text: "Which arm of government interprets the constitution?", option_a: "Executive", option_b: "Legislature", option_c: "Judiciary", option_d: "Electoral commission", correct_answer: "C", difficulty: "Medium", marks: 1, is_active: true, updated_at: "2026-11-25T15:02:00Z" },
];

export const demoExams = [
  { id: "e-001", code: "UTME", name: "UTME Mock Examination", duration_minutes: 120, question_count: 180, negative_marking: true, negative_mark_ratio: 0.25, is_active: true },
  { id: "e-002", code: "WAEC", name: "WAEC Mock Examination", duration_minutes: 150, question_count: 100, negative_marking: false, negative_mark_ratio: 0, is_active: true },
  { id: "e-003", code: "NECO", name: "NECO Mock Examination", duration_minutes: 150, question_count: 100, negative_marking: false, negative_mark_ratio: 0, is_active: true },
];

export const demoAttempts = [
  { id: "a-001", user_id: "u-001", user_name: "Adaeze Okonkwo", examination: "UTME", total_questions: 40, correct_answers: 32, score: 30, max_score: 40, status: "completed", timed_out: false, created_at: "2026-11-28T10:11:00Z" },
  { id: "a-002", user_id: "u-002", user_name: "Daniel Mensah", examination: "WAEC", total_questions: 30, correct_answers: 25, score: 25, max_score: 30, status: "completed", timed_out: false, created_at: "2026-11-28T09:30:00Z" },
  { id: "a-003", user_id: "u-005", user_name: "Mariam Yusuf", examination: "WAEC", total_questions: 30, correct_answers: 21, score: 21, max_score: 30, status: "completed", timed_out: true, created_at: "2026-11-27T17:42:00Z" },
  { id: "a-004", user_id: "u-006", user_name: "Samuel Adeyemi", examination: "UTME", total_questions: 40, correct_answers: 29, score: 27, max_score: 40, status: "in_progress", timed_out: false, created_at: "2026-11-27T15:20:00Z" },
  { id: "a-005", user_id: "u-003", user_name: "Fatima Bello", examination: "NECO", total_questions: 25, correct_answers: 20, score: 20, max_score: 25, status: "completed", timed_out: false, created_at: "2026-11-26T12:03:00Z" },
];
