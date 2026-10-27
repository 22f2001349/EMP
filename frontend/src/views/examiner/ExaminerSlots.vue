<template>
  <div>
    <h2>My slots</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <form class="row g-2 mb-4" @submit.prevent="createSlot">
      <div class="col-md-3">
        <select v-model="form.examination_id" class="form-select" required>
          <option value="">Select examination</option>
          <option v-for="exam in exams" :key="exam.id" :value="exam.id">{{ exam.name }}</option>
        </select>
      </div>
      <div class="col-md-2"><input v-model="form.slot_date" type="date" class="form-control" required /></div>
      <div class="col-md-2"><input v-model="form.start_time" type="time" class="form-control" required /></div>
      <div class="col-md-2"><input v-model="form.end_time" type="time" class="form-control" required /></div>
      <div class="col-md-1"><input v-model.number="form.max_capacity" type="number" min="1" class="form-control" required /></div>
      <div class="col-md-2"><button class="btn btn-primary w-100">Add slot</button></div>
    </form>
    <div class="table-responsive">
      <table class="table">
        <thead>
          <tr>
            <th>Exam</th>
            <th>Date</th>
            <th>Time</th>
            <th>Seats</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="slot in slots" :key="slot.id">
            <td>{{ slot.examination ? slot.examination.name : "" }}</td>
            <td>{{ slot.slot_date }}</td>
            <td>{{ slot.start_time }} - {{ slot.end_time }}</td>
            <td>{{ slot.available_seats }} / {{ slot.max_capacity }}</td>
            <td>
              <router-link class="btn btn-sm btn-outline-primary" :to="'/examiner/slots/' + slot.id">Students</router-link>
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
    return {
      exams: [],
      slots: [],
      message: "",
      ok: false,
      form: { examination_id: "", slot_date: "", start_time: "10:00", end_time: "10:20", max_capacity: 1 },
    };
  },
  async created() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const exams = await api("/api/examiner/examinations");
        this.exams = exams.examinations;
        const slots = await api("/api/examiner/slots");
        this.slots = slots.slots;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async createSlot() {
      this.message = "";
      try {
        const data = await api("/api/examiner/slots", {
          method: "POST",
          body: JSON.stringify(this.form),
        });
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
