<template>
  <div>
    <h2>Courses</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <form class="row g-2 mb-3" @submit.prevent="create">
      <div class="col-md-2"><input v-model="form.code" class="form-control" placeholder="Code" required /></div>
      <div class="col-md-4"><input v-model="form.name" class="form-control" placeholder="Name" required /></div>
      <div class="col-md-4"><input v-model="form.description" class="form-control" placeholder="Description" /></div>
      <div class="col-md-2"><button class="btn btn-primary w-100">Add</button></div>
    </form>
    <table class="table">
      <thead><tr><th>Code</th><th>Name</th><th>Status</th></tr></thead>
      <tbody>
        <tr v-for="c in courses" :key="c.id">
          <td>{{ c.code }}</td>
          <td>{{ c.name }}</td>
          <td>{{ c.status }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return { courses: [], message: "", ok: false, form: { code: "", name: "", description: "" } };
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      const data = await api("/api/admin/courses");
      this.courses = data.courses;
    },
    async create() {
      try {
        const data = await api("/api/admin/courses", { method: "POST", body: JSON.stringify(this.form) });
        this.ok = true;
        this.message = data.message;
        this.form = { code: "", name: "", description: "" };
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
