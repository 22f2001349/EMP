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
          </tr>
        </thead>
        <tbody>
          <tr v-for="b in bookings" :key="b.id">
            <td>{{ b.slot && b.slot.examination ? b.slot.examination.name : "" }}</td>
            <td>{{ b.slot ? b.slot.display_date : "" }} {{ b.slot ? b.slot.display_start_time : "" }} {{ b.slot ? "IST" : "" }}</td>
            <td>{{ b.slot && b.slot.examiner ? b.slot.examiner.full_name : "" }}</td>
            <td>{{ b.status }}</td>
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
