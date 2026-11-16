<template>
  <div v-if="payload.slot">
    <header class="mb-4">
      <h1 class="h2">Evaluate students</h1>
      <p class="fw-semibold mb-1">{{ payload.slot.examination.name }}</p>
      <p class="text-body-secondary mb-0">{{ payload.slot.display_date }} at {{ payload.slot.display_start_time }} IST</p>
    </header>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <div v-for="booking in payload.bookings" :key="booking.id" class="card shadow-sm mb-3">
      <div class="card-body p-3 p-md-4">
        <h2 class="h5 mb-3">{{ booking.student.full_name }}</h2>
        <p v-if="booking.evaluation" class="mb-0">Already submitted. Total: {{ booking.evaluation.total_marks }}</p>
        <form v-else @submit.prevent="evaluate(booking)">
          <div class="row g-3 mb-3">
            <div class="col-sm-6" v-for="rubric in payload.rubrics" :key="rubric.id">
              <label class="form-label" :for="'marks-' + booking.id + '-' + rubric.id">
                {{ rubric.criterion_name }} (max {{ rubric.max_marks }})
              </label>
              <input
                :id="'marks-' + booking.id + '-' + rubric.id"
                v-model.number="marks[booking.id][rubric.id]"
                type="number"
                min="0"
                :max="rubric.max_marks"
                class="form-control"
                required
              />
            </div>
          </div>
          <div class="mb-3">
            <label class="form-label" :for="'remarks-' + booking.id">Remarks</label>
            <textarea :id="'remarks-' + booking.id" v-model="remarks[booking.id]" class="form-control" rows="3"></textarea>
          </div>
          <button class="btn btn-primary" type="submit">Submit marks</button>
        </form>
      </div>
    </div>
    <div class="border-top pt-3 mt-4">
      <button class="btn btn-outline-secondary" type="button" @click="completeSlot">Mark slot completed</button>
    </div>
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
