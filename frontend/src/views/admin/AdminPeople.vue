<template>
  <div>
    <h2>People</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <h5>Add examiner</h5>
    <form class="row g-2 mb-4" @submit.prevent="addExaminer">
      <div class="col-12">
        <label class="form-check-label">
          <input
            v-model="form.invite_by_email"
            type="checkbox"
            class="form-check-input me-2"
          />
          Send secure email invitation
        </label>
        <div class="form-text">
          The examiner receives a password-setup link.
          SMTP and EXAMINER_SETUP_URL must be configured.
        </div>
      </div>
      <div class="col-md-3"><input v-model="form.full_name" class="form-control" placeholder="Name" required /></div>
      <div class="col-md-3"><input v-model="form.email" type="email" class="form-control" placeholder="Email" required /></div>
      <div class="col-md-2"><input v-model="form.department" class="form-control" placeholder="Department" /></div>
      <div class="col-md-2"><input v-if="!form.invite_by_email" v-model="form.password" type="password" class="form-control" placeholder="Password" required minlength="6" /></div>
      <div class="col-md-2"><button class="btn btn-primary w-100">Create</button></div>
    </form>
    <div class="row">
      <div class="col-md-6">
        <h5>Examiners</h5>
        <ul>
          <li v-for="e in examiners" :key="e.id">{{ e.full_name }} — {{ e.email }}</li>
        </ul>
      </div>
      <div class="col-md-6">
        <h5>Students</h5>
        <ul>
          <li v-for="s in students" :key="s.id">{{ s.full_name }} — {{ s.email }} ({{ s.status }})</li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return {
      examiners: [],
      students: [],
      message: "",
      ok: false,
      form: { full_name: "", email: "", department: "", password: "", invite_by_email: true },
    };
  },
  async created() {
    await this.load();
  },
  methods: {
    async load() {
      this.examiners = (await api("/api/admin/examiners")).examiners;
      this.students = (await api("/api/admin/students")).students;
    },
    async addExaminer() {
      try {
        const payload = { ...this.form };
        if (payload.invite_by_email) {
          delete payload.password;
        } else {
          delete payload.invite_by_email;
        }
        const data = await api("/api/admin/examiners", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        this.ok = true;
        this.message = data.message;
        this.form = { full_name: "", email: "", department: "", password: "", invite_by_email: true };
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
