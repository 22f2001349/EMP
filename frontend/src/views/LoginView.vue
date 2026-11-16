<template>
  <div class="login-panel row g-0 mx-auto mt-lg-5 bg-white border rounded-4 overflow-hidden shadow-sm">
    <header class="login-intro col-lg-6 d-flex flex-column justify-content-center p-4 p-md-5">
      <h1 class="display-6 fw-semibold mb-3">Examination Management Portal</h1>
      <p class="mb-0">Schedule exams, manage bookings, and view published results.</p>
    </header>
    <div class="col-lg-6 p-4 p-md-5">
      <h2 class="h3 fw-semibold mb-2">Sign in</h2>
      <p class="text-body-secondary mb-4">Students can register below. Admins and examiners use their assigned accounts.</p>
      <AlertBox :text="error" />
      <form @submit.prevent="submit">
        <div class="mb-3">
          <label class="form-label" for="login-email">Email</label>
          <input id="login-email" v-model="email" type="email" class="form-control" autocomplete="username" required />
        </div>
        <div class="mb-3">
          <label class="form-label" for="login-password">Password</label>
          <input id="login-password" v-model="password" type="password" class="form-control" autocomplete="current-password" required minlength="6" />
        </div>
        <button class="btn btn-primary w-100" :disabled="loading">{{ loading ? "Please wait..." : "Login" }}</button>
      </form>
      <p class="small mt-4 mb-0">New student? <router-link to="/register">Register</router-link></p>
    </div>
  </div>
</template>

<script>
import AlertBox from "../components/AlertBox.vue";
import { api, setSession } from "../api";

export default {
  components: { AlertBox },
  data() {
    return { email: "", password: "", error: "", loading: false };
  },
  methods: {
    async submit() {
      this.error = "";
      this.loading = true;
      try {
        const data = await api("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ email: this.email, password: this.password }),
        });
        setSession(data.token, data.user);
        if (data.user.role === "admin") this.$router.push("/admin");
        else if (data.user.role === "examiner") this.$router.push("/examiner");
        else this.$router.push("/student");
      } catch (error) {
        this.error = error.message;
      } finally {
        this.loading = false;
      }
    },
  },
};
</script>

<style scoped>
.login-panel {
  max-width: 58rem;
}

.login-intro {
  background: linear-gradient(145deg, #14283f, #1d4667);
  color: #fff;
}

.login-intro p {
  color: #e1ebf5;
  max-width: 26rem;
}
</style>
