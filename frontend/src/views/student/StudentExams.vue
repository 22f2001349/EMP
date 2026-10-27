<template>
  <div>
    <h2>Examinations</h2>
    <form class="row g-2 mb-3" @submit.prevent="load">
      <div class="col-md-6">
        <input v-model="q" class="form-control" placeholder="Search examinations" />
      </div>
      <div class="col-md-4">
        <select v-model="exam_type" class="form-select">
          <option value="">All types</option>
          <option value="viva">Viva</option>
          <option value="practical">Practical</option>
          <option value="project_demo">Project Demo</option>
          <option value="assessment">Assessment</option>
        </select>
      </div>
      <div class="col-md-2">
        <button class="btn btn-primary w-100">Search</button>
      </div>
    </form>
    <AlertBox :text="error" />
    <div class="table-responsive">
      <table class="table table-striped">
        <thead>
          <tr>
            <th>Name</th>
            <th>Course</th>
            <th>Type</th>
            <th>Status</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="exam in exams" :key="exam.id">
            <td>{{ exam.name }}</td>
            <td>{{ exam.course ? exam.course.code : "" }}</td>
            <td>{{ exam.exam_type }}</td>
            <td>{{ exam.status }}</td>
            <td><router-link class="btn btn-sm btn-outline-primary" :to="'/student/exams/' + exam.id">View slots</router-link></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return { q: "", exam_type: "", exams: [], error: "" };
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      this.error = "";
      const params = new URLSearchParams();
      if (this.q) params.set("q", this.q);
      if (this.exam_type) params.set("exam_type", this.exam_type);
      try {
        const data = await api("/api/student/examinations?" + params.toString());
        this.exams = data.examinations;
      } catch (error) {
        this.error = error.message;
      }
    },
  },
};
</script>
