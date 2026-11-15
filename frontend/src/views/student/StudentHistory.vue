<template>
  <div>
    <h2>Booking history</h2>
    <AlertBox :text="error" />
    <div class="table-responsive">
      <table class="table table-striped">
        <thead>
          <tr>
            <th>Examination</th>
            <th>Date</th>
            <th>Examiner</th>
            <th>Status</th>
            <th>Completion</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="b in bookings" :key="b.id">
            <td>{{ b.slot && b.slot.examination ? b.slot.examination.name : "" }}</td>
            <td>{{ b.slot ? b.slot.display_date : "" }} {{ b.slot ? b.slot.display_start_time : "" }} {{ b.slot ? "IST" : "" }}</td>
            <td>{{ b.slot && b.slot.examiner ? b.slot.examiner.full_name : "" }}</td>
            <td>{{ b.status }}</td>
            <td>
              <span v-if="b.status === 'completed' && b.evaluation?.evaluated_at">
                Evaluated {{ new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeZone: 'Asia/Kolkata' }).format(new Date(b.evaluation.evaluated_at)) }}
              </span>
              <span v-else-if="b.status === 'completed'">Completed</span>
              <span v-else>—</span>
            </td>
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
    return { bookings: [], error: "" };
  },
  async created() {
    try {
      const data = await api("/api/student/bookings");
      this.bookings = data.bookings;
    } catch (error) {
      this.error = error.message;
    }
  },
};
</script>
