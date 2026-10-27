<template>
  <div class="row justify-content-center">
    <div class="col-md-5">
      <h2 class="mb-3">Student Registration</h2>
      <AlertBox :text="error" />
      <form @submit.prevent="submit">
        <div class="mb-3">
          <label class="form-label">Full name</label>
          <input v-model="full_name" class="form-control" required />
        </div>
        <div class="mb-3">
          <label class="form-label">Email</label>
          <input v-model="email" type="email" class="form-control" required />
        </div>
        <div class="mb-3">
          <label class="form-label">Phone</label>
          <input v-model="phone" class="form-control" />
        </div>
        <div class="mb-3">
          <label class="form-label">Password</label>
          <input v-model="password" type="password" class="form-control" required minlength="6" />
        </div>
        <button class="btn btn-primary w-100" :disabled="loading">Register</button>
      </form>
      <p class="mt-3">Already have an account? <router-link to="/login">Login</router-link></p>
    </div>
  </div>
</template>

<script>
import AlertBox from "../components/AlertBox.vue";
import { api, setSession } from "../api";

export default {
  components: { AlertBox },
  data() {
    return { full_name: "", email: "", phone: "", password: "", error: "", loading: false };
  },
  methods: {
    async submit() {
      this.error = "";
      this.loading = true;
      try {
        const data = await api("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({
            full_name: this.full_name,
            email: this.email,
            phone: this.phone,
            password: this.password,
          }),
        });
        setSession(data.token, data.user);
        this.$router.push("/student");
      } catch (error) {
        this.error = error.message;
      } finally {
        this.loading = false;
      }
    },
  },
};
</script>
