<template>
  <div v-if="payload.slot">
    <h2>Evaluate students</h2>
    <p>{{ payload.slot.examination.name }} · {{ payload.slot.display_date }} {{ payload.slot.display_start_time }} IST</p>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <div v-for="booking in payload.bookings" :key="booking.id" class="card mb-3">
      <div class="card-body">
        <h5>{{ booking.student.full_name }}</h5>
        <p v-if="booking.evaluation">Already submitted. Total: {{ booking.evaluation.total_marks }}</p>
        <form v-else @submit.prevent="evaluate(booking)">
          <div class="mb-2" v-for="rubric in payload.rubrics" :key="rubric.id">
            <label class="form-label">{{ rubric.criterion_name }} (max {{ rubric.max_marks }})</label>
            <input v-model.number="marks[booking.id][rubric.id]" type="number" min="0" :max="rubric.max_marks" class="form-control" required />
          </div>
          <div class="mb-2">
            <label class="form-label">Remarks</label>
            <textarea v-model="remarks[booking.id]" class="form-control"></textarea>
          </div>
          <button class="btn btn-success">Submit marks</button>
        </form>
      </div>
    </div>
    <button class="btn btn-outline-secondary" @click="completeSlot">Mark slot completed</button>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return { payload: {}, marks: {}, remarks: {}, message: "", ok: false };
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      try {
        this.payload = await api("/api/examiner/slots/" + this.$route.params.id + "/bookings");
        const marks = {};
        const remarks = {};
        for (const booking of this.payload.bookings) {
          marks[booking.id] = {};
          remarks[booking.id] = "";
          for (const rubric of this.payload.rubrics) {
            marks[booking.id][rubric.id] = 0;
          }
        }
        this.marks = marks;
        this.remarks = remarks;
      } catch (error) {
        this.message = error.message;
      }
    },
    async evaluate(booking) {
      const items = this.payload.rubrics.map((rubric) => ({
        rubric_id: rubric.id,
        marks_awarded: this.marks[booking.id][rubric.id],
      }));
      try {
        const data = await api("/api/examiner/bookings/" + booking.id + "/evaluate", {
          method: "POST",
          body: JSON.stringify({ items, remarks: this.remarks[booking.id] }),
        });
        this.ok = true;
        this.message = data.message;
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async completeSlot() {
      try {
        const data = await api("/api/examiner/slots/" + this.$route.params.id + "/complete", { method: "POST" });
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
