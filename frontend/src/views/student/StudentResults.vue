<template>
  <div>
    <h2>Published results</h2>
    <AlertBox :text="error" />
    <div v-for="r in results" :key="r.id" class="card mb-3">
      <div class="card-body">
        <h5>{{ r.slot.examination.name }}</h5>
        <p>Total: {{ r.evaluation.total_marks }} / {{ r.slot.examination.max_marks }}</p>
        <p>Remarks: {{ r.evaluation.remarks || "—" }}</p>
        <ul>
          <li v-for="item in r.evaluation.items || []" :key="item.id">
            {{ item.criterion_name }}: {{ item.marks_awarded }} / {{ item.max_marks }}
          </li>
        </ul>
      </div>
    </div>
    <p v-if="!results.length" class="text-muted">No published results yet.</p>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return { results: [], error: "" };
  },
  async created() {
    try {
      const data = await api("/api/student/results");
      this.results = data.results;
    } catch (error) {
      this.error = error.message;
    }
  },
};
</script>
