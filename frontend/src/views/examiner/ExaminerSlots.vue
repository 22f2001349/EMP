<template>
  <div>
    <h2>My slots</h2>
    <p class="small text-muted">New slots use IST (Asia/Kolkata). <span v-if="editingSlotId !== null">Editing saved date and time in {{ editingTimezoneName === "UTC" ? "UTC (historical slot)" : "IST" }}.</span></p>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <form class="row g-2 mb-4" @submit.prevent="createSlot">
      <div class="col-md-3">
        <select v-model="form.examination_id" class="form-select" :disabled="editingSlotId !== null" required>
          <option value="">Select examination</option>
          <option v-for="exam in exams" :key="exam.id" :value="exam.id">{{ exam.name }}</option>
        </select>
      </div>
      <div class="col-md-2"><input v-model="form.slot_date" type="date" class="form-control" required /></div>
      <div class="col-md-2"><input v-model="form.start_time" type="time" class="form-control" required /></div>
      <div class="col-md-2"><input v-model="form.end_time" type="time" class="form-control" required /></div>
      <div class="col-md-1"><input v-model.number="form.max_capacity" type="number" min="1" class="form-control" required /></div>
      <div class="col-md-2"><button type="submit" class="btn btn-primary w-100">
          {{ editingSlotId === null ? "Add slot" : "Save changes" }}
        </button>
        <button
          v-if="editingSlotId !== null"
          type="button"
          class="btn btn-sm btn-outline-secondary mt-1"
          @click="resetForm"
        >Discard edit</button></div>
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
            <td>{{ slot.display_date }}</td>
            <td>{{ slot.display_start_time }} - {{ slot.display_end_time }} IST<span v-if="slot.display_end_date !== slot.display_date"> (ends {{ slot.display_end_date }})</span></td>
            <td>{{ slot.available_seats }} / {{ slot.max_capacity }}</td>
            <td>
              <router-link class="btn btn-sm btn-outline-primary me-1" :to="'/examiner/slots/' + slot.id">Students</router-link>
              <button
                v-if="canManageSlot(slot)"
                type="button"
                class="btn btn-sm btn-outline-secondary me-1"
                @click="startEdit(slot)"
              >Edit</button>
              <button
                v-if="canManageSlot(slot)"
                type="button"
                class="btn btn-sm btn-outline-danger"
                @click="cancelSlot(slot)"
              >Cancel slot</button>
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
      editingSlotId: null,
      editingTimezoneName: "Asia/Kolkata",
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
    canManageSlot(slot) {
      const exam = this.exams.find(
        (item) => item.id === slot.examination_id
      );
      return Boolean(
        exam &&
        exam.can_update_slots &&
        ["available", "full"].includes(slot.status)
      );
    },
    resetForm() {
      this.editingSlotId = null;
      this.editingTimezoneName = "Asia/Kolkata";
      this.form = {
        examination_id: "",
        slot_date: "",
        start_time: "10:00",
        end_time: "10:20",
        max_capacity: 1,
      };
    },
    startEdit(slot) {
      if (!this.canManageSlot(slot)) return;
      this.editingSlotId = slot.id;
      this.editingTimezoneName = slot.timezone_name;
      this.form = {
        examination_id: slot.examination_id,
        slot_date: slot.slot_date,
        start_time: String(slot.start_time || "").slice(0, 5),
        end_time: String(slot.end_time || "").slice(0, 5),
        max_capacity: slot.max_capacity,
      };
      this.message = "Editing slot #" + slot.id;
      this.ok = true;
    },
    async cancelSlot(slot) {
      if (!this.canManageSlot(slot)) return;
      if (!window.confirm("Cancel this examination slot?")) return;
      try {
        const data = await api(
          "/api/examiner/slots/" + slot.id,
          { method: "DELETE" }
        );
        this.ok = true;
        this.message = data.message;
        if (this.editingSlotId === slot.id) this.resetForm();
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async createSlot() {
      this.message = "";
      try {
        const editing = this.editingSlotId !== null;
        const payload = editing
          ? {
              slot_date: this.form.slot_date,
              start_time: this.form.start_time,
              end_time: this.form.end_time,
              max_capacity: this.form.max_capacity,
            }
          : this.form;
        const data = await api(
          editing
            ? "/api/examiner/slots/" + this.editingSlotId
            : "/api/examiner/slots",
          {
            method: editing ? "PUT" : "POST",
            body: JSON.stringify(payload),
          }
        );
        this.ok = true;
        this.message = data.message;
        this.resetForm();
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
