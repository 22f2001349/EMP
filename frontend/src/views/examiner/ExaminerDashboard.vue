<template>
  <div>
    <h1 class="h2 mb-4">Examiner Dashboard</h1>
    <AlertBox :text="error" />
    <div class="row g-3 mb-4">
      <div class="col-6 col-lg-3">
        <div class="card h-100 shadow-sm"><div class="card-body"><h5>Assigned exams</h5><p class="fs-3 fw-semibold mb-0">{{ dashboard.assigned_examinations.length }}</p></div></div>
      </div>
      <div class="col-6 col-lg-3">
        <div class="card h-100 shadow-sm"><div class="card-body"><h5>Created slots</h5><p class="fs-3 fw-semibold mb-0">{{ dashboard.created_slots.length }}</p></div></div>
      </div>
      <div class="col-6 col-lg-3">
        <div class="card h-100 shadow-sm"><div class="card-body"><h5>Booked students</h5><p class="fs-3 fw-semibold mb-0">{{ dashboard.booked_students }}</p></div></div>
      </div>
      <div class="col-6 col-lg-3">
        <div class="card h-100 shadow-sm"><div class="card-body"><h5>Pending evaluations</h5><p class="fs-3 fw-semibold mb-0">{{ dashboard.pending_evaluations }}</p></div></div>
      </div>
    </div>
    <h5>Assigned examinations</h5>
    <ul>
      <li v-for="exam in dashboard.assigned_examinations" :key="exam.id">
        {{ exam.name }} — {{ exam.status }}
      </li>
    </ul>
    <h5>Created examination slots</h5>
    <p v-if="!dashboard.created_slots.length" class="text-muted">No slots created.</p>
    <ul v-else>
      <li v-for="slot in dashboard.created_slots" :key="slot.id">
        <router-link :to="'/examiner/slots/' + slot.id">
          {{ slot.examination?.name }} · {{ slot.display_date }} {{ slot.display_start_time }} IST
        </router-link>
        ({{ slot.status }})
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
      dashboard: { assigned_examinations: [], created_slots: [], booked_students: 0, pending_evaluations: 0 },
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
