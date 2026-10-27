<template>
  <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
    <div class="container">
      <router-link class="navbar-brand" :to="homePath">EMP</router-link>
      <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav">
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
        <ul class="navbar-nav ms-auto">
          <li class="nav-item" v-if="!user">
            <router-link class="nav-link" to="/login">Login</router-link>
          </li>
          <li class="nav-item" v-if="!user">
            <router-link class="nav-link" to="/register">Register</router-link>
          </li>
          <li class="nav-item" v-if="user">
            <span class="navbar-text text-white me-2">{{ user.full_name }} ({{ user.role }})</span>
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
