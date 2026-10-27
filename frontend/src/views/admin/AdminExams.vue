<template>
  <div>
    <h2>Examinations</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <form class="row g-2 mb-3" @submit.prevent="create">
      <div class="col-md-3">
        <select v-model="form.course_id" class="form-select" required>
          <option value="">Course</option>
          <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }}</option>
        </select>
      </div>
      <div class="col-md-3"><input v-model="form.name" class="form-control" placeholder="Name" required /></div>
      <div class="col-md-2">
        <select v-model="form.exam_type" class="form-select">
          <option value="viva">Viva</option>
          <option value="practical">Practical</option>
          <option value="project_demo">Project Demo</option>
          <option value="assessment">Assessment</option>
        </select>
      </div>
      <div class="col-md-1"><input v-model.number="form.duration_minutes" type="number" class="form-control" /></div>
      <div class="col-md-1"><input v-model.number="form.max_marks" type="number" class="form-control" /></div>
      <div class="col-md-2"><button class="btn btn-primary w-100">Create</button></div>
    </form>
    <table class="table">
      <thead><tr><th>Name</th><th>Type</th><th>Status</th><th></th></tr></thead>
      <tbody>
        <tr v-for="exam in exams" :key="exam.id">
          <td>{{ exam.name }}</td>
          <td>{{ exam.exam_type }}</td>
          <td>{{ exam.status }}</td>
          <td><router-link class="btn btn-sm btn-outline-primary" :to="'/admin/exams/' + exam.id">Manage</router-link></td>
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
    return {
      courses: [],
      exams: [],
      message: "",
      ok: false,
      form: { course_id: "", name: "", exam_type: "viva", duration_minutes: 30, max_marks: 100 },
    };
  },
  async created() {
    this.courses = (await api("/api/admin/courses")).courses;
    this.exams = (await api("/api/admin/examinations")).examinations;
  },
  methods: {
    async create() {
      try {
        const data = await api("/api/admin/examinations", { method: "POST", body: JSON.stringify(this.form) });
        this.ok = true;
        this.message = data.message;
        this.exams = (await api("/api/admin/examinations")).examinations;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
