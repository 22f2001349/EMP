<template>
  <div v-if="detail.examination">
    <header class="mb-4">
      <h1 class="h2">{{ detail.examination.name }}</h1>
      <p class="text-body-secondary mb-2">{{ detail.examination.instructions }}</p>
      <div class="d-flex flex-wrap align-items-center gap-2 small">
        <span>Duration: {{ detail.examination.duration_minutes }} min</span>
        <span>Max marks: {{ detail.examination.max_marks }}</span>
        <span class="badge" :class="detail.booking_open ? 'text-bg-success' : 'text-bg-secondary'">
          Booking: {{ detail.booking_open ? "Open" : "Closed" }}
        </span>
      </div>
    </header>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <section v-if="detail.my_booking" class="alert alert-primary d-flex flex-wrap align-items-center justify-content-between gap-3 mb-4">
      <div>
        <h2 class="h6 mb-1">Your booking</h2>
        <p class="mb-0 fw-semibold">
          {{ detail.my_booking.slot.display_date }} at {{ detail.my_booking.slot.display_start_time }} IST
        </p>
        <p v-if="detail.my_booking.slot.examiner" class="mb-0 small">
          Examiner: {{ detail.my_booking.slot.examiner.full_name }}
        </p>
      </div>
      <button v-if="detail.can_cancel" class="btn btn-sm btn-outline-danger" @click="cancel">Cancel booking</button>
    </section>
    <h2 id="exam-slots" class="h5">Exam slots</h2>
    <div class="table-responsive bg-white border rounded" tabindex="0" role="region" aria-labelledby="exam-slots">
      <table class="table align-middle mb-0">
        <thead class="table-light">
          <tr>
            <th>Date</th>
            <th>Time</th>
            <th>Examiner</th>
            <th>Seats</th>
            <th class="text-end">Action</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="slot in detail.slots" :key="slot.id">
            <td class="text-nowrap">{{ slot.display_date }}</td>
            <td>{{ slot.display_start_time }} - {{ slot.display_end_time }} IST<span v-if="slot.display_end_date !== slot.display_date"> (ends {{ slot.display_end_date }})</span></td>
            <td>{{ slot.examiner ? slot.examiner.full_name : "" }}</td>
            <td>
              <span class="text-nowrap">{{ slot.available_seats }} / {{ slot.max_capacity }}</span>
              <span class="badge text-capitalize ms-1" :class="slot.status === 'available' ? 'text-bg-success' : 'text-bg-secondary'">
                {{ slot.status }}
              </span>
            </td>
            <td class="text-end">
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
