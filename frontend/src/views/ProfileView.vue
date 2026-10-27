<template>
  <div class="col-md-7">
    <h2>Profile</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <form @submit.prevent="save">
      <div class="mb-3">
        <label class="form-label">Full name</label>
        <input v-model="full_name" class="form-control" required />
      </div>
      <div class="mb-3">
        <label class="form-label">Phone</label>
        <input v-model="phone" class="form-control" />
      </div>
      <div class="mb-3" v-if="role === 'examiner'">
        <label class="form-label">Department</label>
        <input v-model="department" class="form-control" />
      </div>
      <div class="mb-3">
        <label class="form-label">New password (optional)</label>
        <input v-model="password" type="password" class="form-control" minlength="6" />
      </div>
      <button class="btn btn-primary">Save</button>
    </form>
  </div>
</template>

<script>
import AlertBox from "../components/AlertBox.vue";
import { api, getUser, setSession, getToken } from "../api";

export default {
  components: { AlertBox },
  data() {
    const user = getUser() || {};
    return {
      full_name: user.full_name || "",
      phone: user.phone || "",
      department: user.department || "",
      role: user.role,
      password: "",
      message: "",
      ok: false,
    };
  },
  methods: {
    async save() {
      this.message = "";
      try {
        const data = await api("/api/auth/profile", {
          method: "PUT",
          body: JSON.stringify({
            full_name: this.full_name,
            phone: this.phone,
            department: this.department,
            password: this.password || undefined,
          }),
        });
        setSession(getToken(), data.user);
        this.ok = true;
        this.message = "Profile updated.";
        this.password = "";
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
