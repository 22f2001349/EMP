<template>
  <div v-if="detail.examination">
    <h2>{{ detail.examination.name }}</h2>
    <p>{{ detail.examination.instructions }}</p>
    <p>
      Duration: {{ detail.examination.duration_minutes }} min · Max marks: {{ detail.examination.max_marks }} ·
      Booking: {{ detail.booking_open ? "Open" : "Closed" }}
    </p>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <div v-if="detail.my_booking" class="alert alert-info">
      You are booked on {{ detail.my_booking.slot.display_date }} at {{ detail.my_booking.slot.display_start_time }} IST.
      <button v-if="detail.can_cancel" class="btn btn-sm btn-outline-danger ms-2" @click="cancel">Cancel booking</button>
    </div>
    <div class="table-responsive">
      <table class="table">
        <thead>
          <tr>
            <th>Date</th>
            <th>Time</th>
            <th>Examiner</th>
            <th>Seats</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="slot in detail.slots" :key="slot.id">
            <td>{{ slot.display_date }}</td>
            <td>{{ slot.display_start_time }} - {{ slot.display_end_time }} IST<span v-if="slot.display_end_date !== slot.display_date"> (ends {{ slot.display_end_date }})</span></td>
            <td>{{ slot.examiner ? slot.examiner.full_name : "" }}</td>
            <td>{{ slot.available_seats }} / {{ slot.max_capacity }} ({{ slot.status }})</td>
            <td>
              <button
                class="btn btn-sm btn-primary"
                :disabled="!detail.booking_open || slot.status !== 'available' || detail.my_booking || slotHasStarted(slot)"
                @click="book(slot.id)"
              >
                Book
              </button>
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
    return { detail: {}, message: "", ok: false };
  },
  created() {
    this.load();
  },
  methods: {
    slotHasStarted(slot) {
      return Boolean(slot.starts_at) && Date.parse(slot.starts_at) <= Date.now();
    },
    async load() {
      try {
        this.detail = await api("/api/student/examinations/" + this.$route.params.id);
      } catch (error) {
        this.message = error.message;
        this.ok = false;
      }
    },
    async book(slotId) {
      this.message = "";
      try {
        const data = await api("/api/student/bookings", {
          method: "POST",
          body: JSON.stringify({ slot_id: slotId }),
        });
        this.ok = true;
        this.message = data.message;
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async cancel() {
      try {
        const data = await api("/api/student/bookings/" + this.detail.my_booking.id + "/cancel", { method: "POST" });
        this.ok = true;
        this.message = data.message;
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
