import { logout } from "../utils/auth";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5000";

function getToken() {
  return localStorage.getItem("authToken");
}

async function request(path, { method = "GET", body, auth = true } = {}) {
  const isUpload = body instanceof FormData; // the browser sets the multipart Content-Type itself
  const headers = isUpload ? {} : { "Content-Type": "application/json" };

  if (auth) {
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body ? (isUpload ? body : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw new Error(`Cannot reach the server at ${API_URL}. Is the backend running?`);
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // No JSON body (e.g. some error responses) - leave data as null
  }

  if (!response.ok) {
    // An expired or revoked session: drop it and go back to the login page.
    if (response.status === 401 && auth) {
      logout();
      window.location.assign("/");
    }
    throw new Error(data?.error || "Something went wrong. Please try again.");
  }

  return data;
}

async function download(path, filename, body) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: body ? "POST" : "GET",
      headers: { Authorization: `Bearer ${getToken()}`, ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error(`Cannot reach the server at ${API_URL}. Is the backend running?`);
  }
  if (!response.ok) {
    if (response.status === 404 || response.status === 405) {
      throw new Error("The running server does not have this feature yet. Restart the backend (start-app.bat) and try again.");
    }
    const data = await response.json().catch(() => null);
    throw new Error(data?.error || "Could not download the file.");
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const healthApi = { check: () => request("/api/health", { auth: false }) };

// ---------- Auth ----------
export const authApi = {
  login: (email, password) =>
    request("/api/auth/login", { method: "POST", body: { email, password }, auth: false }),

  forgotPassword: (email) =>
    request("/api/auth/forgot-password", { method: "POST", body: { email }, auth: false }),

  resetPassword: (token, password) =>
    request("/api/auth/reset-password", { method: "POST", body: { token, password }, auth: false }),

  me: () => request("/api/auth/me"),

  changePassword: (currentPassword, newPassword) =>
    request("/api/auth/change-password", { method: "POST", body: { currentPassword, newPassword } }),
};

// ---------- Generic CRUD resource helper ----------
function resource(path) {
  return {
    list: (query = "") => request(`${path}${query}`),
    get: (id) => request(`${path}/${id}`),
    create: (body) => request(path, { method: "POST", body }),
    update: (id, body) => request(`${path}/${id}`, { method: "PUT", body }),
    remove: (id) => request(`${path}/${id}`, { method: "DELETE" }),
  };
}

export const studentsApi = {
  ...resource("/api/students"),
  // `query` e.g. "?includeRisk=true" adds the model's riskStatus / riskProbability
  me: (query = "") => request(`/api/students/me${query}`),
  // Model inputs for a student in one course, plus the courses the caller may pick
  features: (id, courseId) =>
    request(`/api/students/${id}/features${courseId ? `?courseId=${courseId}` : ""}`),
  // A teacher's own roster (enrolled students only), with risk and shared courses
  roster: () => request("/api/teacher/students"),
  // The signed-in student's own behavioural survey (study / sleep / social media / ...)
  saveSurvey: (answers) => request("/api/students/me/survey", { method: "PUT", body: answers }),
};
export const teachersApi = { ...resource("/api/teachers"), me: () => request("/api/teachers/me") };
export const coursesApi = resource("/api/courses");
export const enrollmentsApi = {
  ...resource("/api/enrollments"),
  // Enroll many students in one course: { courseId, studentIds: [...] }
  bulk: (body) => request("/api/enrollments/bulk", { method: "POST", body }),
};
export const attendanceApi = {
  ...resource("/api/attendance"),
  history: (courseId) => request(`/api/attendance/history?courseId=${courseId}`),
  sheet: (courseId, date) => request(`/api/attendance/sheet?courseId=${courseId}&date=${date}`),
  submitSession: (body) => request("/api/attendance/session", { method: "POST", body }),
  // Reads the file without saving anything: -> { records, problems, notInFile }
  parseSheet: (courseId, file) => {
    const form = new FormData();
    form.append("courseId", courseId);
    form.append("file", file);
    return request("/api/attendance/sheet/parse", { method: "POST", body: form });
  },
  downloadTemplate: (courseId, filename) => download(`/api/attendance/template?courseId=${courseId}`, filename),
};
export const marksApi = {
  ...resource("/api/marks"),
  // { courseId, assessment: "quiz"|"assignment"|"labAssignment"|"midterm"|"labMid", number?, entries: [{ studentId, mark }] }
  bulk: (body) => request("/api/marks/bulk", { method: "POST", body }),
};

// ---------- Predictions (scored by whichever model the admin made active) ----------
export const predictApi = {
  // { studentId?, courseId?, save?, ...featureOverrides } -> { model, status, risk_probability, top_contributing_factors, ... }
  run: (body = {}) => request("/api/predict", { method: "POST", body }),
  history: (query = "") => request(`/api/predictions${query}`),
  // Student only: { courseId, ...changedValues } -> { baseline, scenario, delta, effects }. Nothing is saved.
  whatIf: (body) => request("/api/what-if", { method: "POST", body }),
  // Teacher or admin: score many students, optionally { semester, courseId }. A teacher is limited to their own courses.
  many: (body = {}) => request("/api/predict/batch", { method: "POST", body }),
};

// ---------- Admin: model evaluation and selection ----------
export const modelsApi = {
  // { activeModel, evaluationDataset, models: [{ key, label, available, isActive, metrics }] }
  list: () => request("/api/models"),
  // The backend stores the choice; every later prediction uses it.
  select: (model) => request("/api/models/active", { method: "PUT", body: { model } }),
  // Runs the real evaluation on the hold-out set (one model, or all when omitted)
  evaluate: (model) => request("/api/models/evaluate", { method: "POST", body: model ? { model } : {} }),
};

// ---------- Prediction feedback (teachers submit, admin reviews) ----------
export const feedbackApi = {
  submit: (body) => request("/api/feedback", { method: "POST", body }),
  list: (query = "") => request(`/api/feedback${query}`),
  summary: () => request("/api/feedback/summary"),
  mine: (predictionId) => request(`/api/feedback/mine/${predictionId}`),
};

// ---------- Placement (internships) ----------
export const placementsApi = {
  // Admin: every opportunity with application counts. Student: open ones (with eligibility) + ones applied to.
  opportunities: () => request("/api/placements/opportunities"),

  // Admin only
  departments: () => request("/api/placements/departments"),
  create: (body) => request("/api/placements/opportunities", { method: "POST", body }),
  update: (id, body) => request(`/api/placements/opportunities/${id}`, { method: "PUT", body }),
  remove: (id) => request(`/api/placements/opportunities/${id}`, { method: "DELETE" }),
  received: () => request("/api/placements/applications"),
  // { status: "pending"|"shortlisted"|"accepted"|"rejected", remarks }
  review: (id, body) => request(`/api/placements/applications/${id}`, { method: "PUT", body }),

  // Student only: { coverNote, resumeUrl }
  apply: (id, body) => request(`/api/placements/opportunities/${id}/apply`, { method: "POST", body }),
  myApplications: () => request("/api/placements/my-applications"),
  withdraw: (id) => request(`/api/placements/my-applications/${id}`, { method: "DELETE" }),
};

// ---------- Bulk upload (Excel / CSV). `commit` false only checks the file ----------
function upload(path, file, commit) {
  const form = new FormData();
  form.append("file", file);
  form.append("commit", String(commit));
  return request(path, { method: "POST", body: form });
}

export const importsApi = {
  // Admin: students and the courses they take
  studentsTemplate: () => download("/api/imports/students/template", "students_template.xlsx"),
  students: (file, commit) => upload("/api/imports/students", file, commit),
  // Teacher: marks and attendance of one of their courses
  courseTemplate: (courseId, filename) => download(`/api/imports/courses/${courseId}/template`, filename),
  course: (courseId, file, commit) => upload(`/api/imports/courses/${courseId}`, file, commit),
};

// ---------- Alerts ----------
export const alertsApi = {
  // Teacher: every At Risk student in their courses. Student: their own At Risk courses. Computed live.
  current: () => request("/api/alerts/current"),
};

export const reportsApi = {
  exportStudents: (studentIds, filename) =>
    download("/api/reports/students/export", filename, { studentIds }),
};
