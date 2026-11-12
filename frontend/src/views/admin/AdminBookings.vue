<template>
  <div>
    <h2>Bookings and slots</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <h5>Slots</h5>
    <table class="table table-sm">
      <thead><tr><th>ID</th><th>Exam</th><th>Examiner</th><th>Date</th><th>Seats</th></tr></thead>
      <tbody>
        <tr v-for="s in slots" :key="s.id">
          <td>{{ s.id }}</td>
          <td>{{ s.examination ? s.examination.name : "" }}</td>
          <td>{{ s.examiner ? s.examiner.full_name : "" }}</td>
          <td>{{ s.display_date }} {{ s.display_start_time }} IST</td>
          <td>{{ s.available_seats }}/{{ s.max_capacity }}</td>
        </tr>
      </tbody>
    </table>
    <h5>Bookings</h5>
    <table class="table table-sm">
      <thead><tr><th>ID</th><th>Student</th><th>Slot</th><th>Status</th><th>Reschedule</th></tr></thead>
      <tbody>
        <tr v-for="b in bookings" :key="b.id">
          <td>{{ b.id }}</td>
          <td>{{ b.student ? b.student.full_name : "" }}</td>
          <td>{{ b.slot_id }}</td>
          <td>{{ b.status }}</td>
          <td>
            <form class="d-flex gap-1" @submit.prevent="reschedule(b)">
              <input v-model="targets[b.id]" class="form-control form-control-sm" placeholder="New slot ID" />
              <button class="btn btn-sm btn-outline-primary">Move</button>
            </form>
          </td>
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
    return { slots: [], bookings: [], targets: {}, message: "", ok: false };
  },
  async created() {
    this.slots = (await api("/api/admin/slots")).slots;
    this.bookings = (await api("/api/admin/bookings")).bookings;
  },
  methods: {
    async reschedule(booking) {
      try {
        const data = await api("/api/admin/bookings/" + booking.id + "/reschedule", {
          method: "POST",
          body: JSON.stringify({ slot_id: Number(this.targets[booking.id]) }),
        });
        this.ok = true;
        this.message = data.message;
        this.bookings = (await api("/api/admin/bookings")).bookings;
        this.slots = (await api("/api/admin/slots")).slots;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
