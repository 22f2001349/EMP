<template>
  <div v-if="exam">
    <h2>{{ exam.name }}</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <div class="mb-3">
      <label class="form-label">Status</label>
      <div class="d-flex gap-2">
        <select v-model="status" class="form-select w-auto">
          <option value="draft">draft</option>
          <option value="slot_creation">slot_creation</option>
          <option value="booking_open">booking_open</option>
          <option value="closed">closed</option>
          <option value="completed">completed</option>
        </select>
        <button class="btn btn-primary" @click="setStatus">Update status</button>
        <button class="btn btn-success" @click="publish">Publish results</button>
      </div>
    </div>
    <h5>Rubrics</h5>
    <form class="row g-2 mb-3" @submit.prevent="addRubric">
      <div class="col-md-4"><input v-model="rubric.criterion_name" class="form-control" placeholder="Criterion" required /></div>
      <div class="col-md-2"><input v-model.number="rubric.max_marks" type="number" class="form-control" placeholder="Max" required /></div>
      <div class="col-md-2"><button class="btn btn-outline-primary">Add</button></div>
    </form>
    <ul>
      <li v-for="r in rubrics" :key="r.id">{{ r.criterion_name }} ({{ r.max_marks }})</li>
    </ul>
    <h5>Assign examiner</h5>
    <form class="row g-2 mb-3" @submit.prevent="assign">
      <div class="col-md-6">
        <select v-model="examinerId" class="form-select" required>
          <option value="">Select examiner</option>
          <option v-for="e in examiners" :key="e.id" :value="e.id">{{ e.full_name }}</option>
        </select>
      </div>
      <div class="col-md-2"><button class="btn btn-outline-primary">Assign</button></div>
    </form>
    <ul>
      <li v-for="a in assignments" :key="a.id">{{ a.examiner.full_name }}</li>
    </ul>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return {
      exam: null,
      rubrics: [],
      examiners: [],
      assignments: [],
      status: "draft",
      examinerId: "",
      rubric: { criterion_name: "", max_marks: 10 },
      message: "",
      ok: false,
    };
  },
  async created() {
    await this.load();
  },
  methods: {
    async load() {
      const exams = (await api("/api/admin/examinations")).examinations;
      this.exam = exams.find((item) => String(item.id) === String(this.$route.params.id));
      this.status = this.exam.status;
      this.rubrics = (await api("/api/admin/examinations/" + this.exam.id + "/rubrics")).rubrics;
      this.assignments = (await api("/api/admin/examinations/" + this.exam.id + "/assignments")).assignments;
      this.examiners = (await api("/api/admin/examiners")).examiners;
    },
    async setStatus() {
      try {
        const data = await api("/api/admin/examinations/" + this.exam.id + "/status", {
          method: "POST",
          body: JSON.stringify({ status: this.status }),
        });
        this.ok = true;
        this.message = data.message;
        this.exam = data.examination;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async publish() {
      try {
        const data = await api("/api/admin/examinations/" + this.exam.id + "/publish", { method: "POST" });
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async addRubric() {
      try {
        await api("/api/admin/examinations/" + this.exam.id + "/rubrics", {
          method: "POST",
          body: JSON.stringify(this.rubric),
        });
        this.ok = true;
        this.message = "Rubric added.";
        this.rubric = { criterion_name: "", max_marks: 10 };
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async assign() {
      try {
        await api("/api/admin/examinations/" + this.exam.id + "/assignments", {
          method: "POST",
          body: JSON.stringify({ examiner_id: Number(this.examinerId) }),
        });
        this.ok = true;
        this.message = "Examiner assigned.";
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
