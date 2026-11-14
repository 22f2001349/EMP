import { createRouter, createWebHistory } from "vue-router";
import { getUser } from "./api";
import LoginView from "./views/LoginView.vue";
import RegisterView from "./views/RegisterView.vue";
import StudentDashboard from "./views/student/StudentDashboard.vue";
import StudentExams from "./views/student/StudentExams.vue";
import StudentExamDetail from "./views/student/StudentExamDetail.vue";
import StudentHistory from "./views/student/StudentHistory.vue";
import StudentResults from "./views/student/StudentResults.vue";
import ProfileView from "./views/ProfileView.vue";
import ExaminerSetup from "./views/examiner/ExaminerSetup.vue";
import ExaminerDashboard from "./views/examiner/ExaminerDashboard.vue";
import ExaminerSlots from "./views/examiner/ExaminerSlots.vue";
import ExaminerEvaluate from "./views/examiner/ExaminerEvaluate.vue";
import AdminDashboard from "./views/admin/AdminDashboard.vue";
import AdminCourses from "./views/admin/AdminCourses.vue";
import AdminExams from "./views/admin/AdminExams.vue";
import AdminExamDetail from "./views/admin/AdminExamDetail.vue";
import AdminPeople from "./views/admin/AdminPeople.vue";
import AdminBookings from "./views/admin/AdminBookings.vue";
import AdminSearch from "./views/admin/AdminSearch.vue";
import AdminJobs from "./views/admin/AdminJobs.vue";

const routes = [
  { path: "/", redirect: "/login" },
  { path: "/login", component: LoginView, meta: { guest: true } },
  { path: "/register", component: RegisterView, meta: { guest: true } },
  { path: "/examiner/setup", component: ExaminerSetup },
  { path: "/student", component: StudentDashboard, meta: { role: "student" } },
  { path: "/student/exams", component: StudentExams, meta: { role: "student" } },
  { path: "/student/exams/:id", component: StudentExamDetail, meta: { role: "student" } },
  { path: "/student/history", component: StudentHistory, meta: { role: "student" } },
  { path: "/student/results", component: StudentResults, meta: { role: "student" } },
  { path: "/student/profile", component: ProfileView, meta: { role: "student" } },
  { path: "/examiner", component: ExaminerDashboard, meta: { role: "examiner" } },
  { path: "/examiner/slots", component: ExaminerSlots, meta: { role: "examiner" } },
  { path: "/examiner/slots/:id", component: ExaminerEvaluate, meta: { role: "examiner" } },
  { path: "/examiner/profile", component: ProfileView, meta: { role: "examiner" } },
  { path: "/admin", component: AdminDashboard, meta: { role: "admin" } },
  { path: "/admin/courses", component: AdminCourses, meta: { role: "admin" } },
  { path: "/admin/exams", component: AdminExams, meta: { role: "admin" } },
  { path: "/admin/exams/:id", component: AdminExamDetail, meta: { role: "admin" } },
  { path: "/admin/people", component: AdminPeople, meta: { role: "admin" } },
  { path: "/admin/bookings", component: AdminBookings, meta: { role: "admin" } },
  { path: "/admin/search", component: AdminSearch, meta: { role: "admin" } },
  { path: "/admin/jobs", component: AdminJobs, meta: { role: "admin" } },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to) => {
  const user = getUser();
  if (to.meta.guest) {
    if (user) {
      if (user.role === "admin") return "/admin";
      if (user.role === "examiner") return "/examiner";
      return "/student";
    }
    return true;
  }
  if (to.meta.role) {
    if (!user) return "/login";
    if (user.role !== to.meta.role) return "/login";
  }
  return true;
});

export default router;
