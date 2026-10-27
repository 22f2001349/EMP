<template>
  <div>
    <h2 class="mb-4">Examiner Dashboard</h2>
    <AlertBox :text="error" />
    <div class="row g-3 mb-4">
      <div class="col-md-4">
        <div class="card"><div class="card-body"><h5>Assigned exams</h5><p class="display-6">{{ dashboard.assigned_examinations.length }}</p></div></div>
      </div>
      <div class="col-md-4">
        <div class="card"><div class="card-body"><h5>Booked students</h5><p class="display-6">{{ dashboard.booked_students }}</p></div></div>
      </div>
      <div class="col-md-4">
        <div class="card"><div class="card-body"><h5>Pending evaluations</h5><p class="display-6">{{ dashboard.pending_evaluations }}</p></div></div>
      </div>
    </div>
    <h5>Assigned examinations</h5>
    <ul>
      <li v-for="exam in dashboard.assigned_examinations" :key="exam.id">
        {{ exam.name }} — {{ exam.status }}
      </li>
    </ul>
    <router-link class="btn btn-primary" to="/examiner/slots">Manage slots</router-link>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return {
      error: "",
      dashboard: { assigned_examinations: [], booked_students: 0, pending_evaluations: 0 },
    };
  },
  async created() {
    try {
      this.dashboard = await api("/api/examiner/dashboard");
    } catch (error) {
      this.error = error.message;
    }
  },
};
</script>
