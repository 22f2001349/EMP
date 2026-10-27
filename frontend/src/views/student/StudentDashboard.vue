<template>
  <div>
    <h2 class="mb-4">Student Dashboard</h2>
    <AlertBox :text="error" />
    <div class="row g-3">
      <div class="col-md-6">
        <div class="card h-100">
          <div class="card-body">
            <h5>Available examinations</h5>
            <p v-if="!dashboard.available_examinations.length" class="text-muted">None open for booking.</p>
            <ul>
              <li v-for="exam in dashboard.available_examinations" :key="exam.id">
                <router-link :to="'/student/exams/' + exam.id">{{ exam.name }}</router-link>
                ({{ exam.exam_type }})
              </li>
            </ul>
          </div>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card h-100">
          <div class="card-body">
            <h5>My bookings</h5>
            <p v-if="!dashboard.bookings.length" class="text-muted">No active bookings.</p>
            <ul>
              <li v-for="b in dashboard.bookings" :key="b.id">
                {{ b.slot && b.slot.examination ? b.slot.examination.name : "Exam" }}
                on {{ b.slot ? b.slot.slot_date : "" }} {{ b.slot ? b.slot.start_time : "" }}
              </li>
            </ul>
          </div>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card h-100">
          <div class="card-body">
            <h5>Published results</h5>
            <p v-if="!dashboard.published_results.length" class="text-muted">No published results yet.</p>
            <ul>
              <li v-for="r in dashboard.published_results" :key="r.id">
                {{ r.slot.examination.name }} — {{ r.evaluation.total_marks }} marks
              </li>
            </ul>
          </div>
        </div>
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
      error: "",
      dashboard: { available_examinations: [], bookings: [], published_results: [] },
    };
  },
  async created() {
    try {
      this.dashboard = await api("/api/student/dashboard");
    } catch (error) {
      this.error = error.message;
    }
  },
};
</script>
