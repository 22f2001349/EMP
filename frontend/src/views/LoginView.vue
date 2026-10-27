<template>
  <div class="row justify-content-center">
    <div class="col-md-5">
      <h2 class="mb-3">Login</h2>
      <p class="text-muted">Students register themselves. Admin and examiners log in with accounts created by admin.</p>
      <AlertBox :text="error" />
      <form @submit.prevent="submit">
        <div class="mb-3">
          <label class="form-label">Email</label>
          <input v-model="email" type="email" class="form-control" required />
        </div>
        <div class="mb-3">
          <label class="form-label">Password</label>
          <input v-model="password" type="password" class="form-control" required minlength="6" />
        </div>
        <button class="btn btn-primary w-100" :disabled="loading">{{ loading ? "Please wait..." : "Login" }}</button>
      </form>
      <p class="mt-3">New student? <router-link to="/register">Register</router-link></p>
      <div class="small text-muted mt-3">
        Demo: admin@emp.local / Admin@123 · examiner1@emp.local / Examiner@123 · student1@emp.local / Student@123
      </div>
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
