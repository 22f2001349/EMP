<template>
  <nav class="navbar navbar-expand-xl navbar-dark bg-dark shadow-sm" aria-label="Main navigation">
    <div class="container">
      <router-link class="navbar-brand fw-semibold" :to="homePath">EMP</router-link>
      <button
        class="navbar-toggler"
        type="button"
        data-bs-toggle="collapse"
        data-bs-target="#mainNav"
        aria-controls="mainNav"
        aria-expanded="false"
        aria-label="Toggle navigation"
      >
        <span class="navbar-toggler-icon"></span>
      </button>
      <div class="collapse navbar-collapse" id="mainNav">
        <ul class="navbar-nav me-auto" v-if="user && user.role === 'student'">
          <li class="nav-item"><router-link class="nav-link" to="/student">Dashboard</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/student/exams">Examinations</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/student/history">History</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/student/results">Results</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/student/profile">Profile</router-link></li>
        </ul>
        <ul class="navbar-nav me-auto" v-if="user && user.role === 'examiner'">
          <li class="nav-item"><router-link class="nav-link" to="/examiner">Dashboard</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/examiner/slots">My Slots</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/examiner/profile">Profile</router-link></li>
        </ul>
        <ul class="navbar-nav me-auto" v-if="user && user.role === 'admin'">
          <li class="nav-item"><router-link class="nav-link" to="/admin">Dashboard</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/admin/courses">Courses</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/admin/exams">Examinations</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/admin/people">People</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/admin/bookings">Bookings</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/admin/search">Search</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/admin/jobs">Jobs</router-link></li>
        </ul>
        <ul class="navbar-nav ms-auto align-items-xl-center gap-2">
          <li class="nav-item" v-if="!user">
            <router-link class="nav-link" to="/login">Login</router-link>
          </li>
          <li class="nav-item" v-if="!user">
            <router-link class="nav-link" to="/register">Register</router-link>
          </li>
          <li class="nav-item" v-if="user">
            <span class="navbar-text text-white small">{{ user.full_name }} ({{ user.role }})</span>
          </li>
          <li class="nav-item" v-if="user">
            <button class="btn btn-outline-light btn-sm" @click="logout">Logout</button>
          </li>
        </ul>
      </div>
    </div>
  </nav>
</template>

<script>
import { api, clearSession, getUser } from "../api";

export default {
  data() {
    return { user: getUser() };
  },
  watch: {
    $route() {
      this.user = getUser();
    },
  },
  computed: {
    homePath() {
      if (!this.user) return "/login";
      if (this.user.role === "admin") return "/admin";
      if (this.user.role === "examiner") return "/examiner";
      return "/student";
    },
  },
  methods: {
    async logout() {
      try {
        await api("/api/auth/logout", { method: "POST" });
      } catch (error) {
        // Client still clears the session even if the network call fails.
      }
      clearSession();
      this.user = null;
      this.$router.push("/login");
    },
  },
};
</script>

<style scoped>
.nav-link {
  color: #dee2e6;
}

.nav-link:hover,
.nav-link:focus,
.nav-link.router-link-exact-active {
  color: #fff;
}

.nav-link.router-link-exact-active {
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 0.3em;
}

.navbar :focus-visible {
  outline: 2px solid #93c5fd;
  outline-offset: 2px;
}
</style>
