<template>
  <div>
    <h2 class="mb-4">Admin Dashboard</h2>
    <AlertBox :text="error" />
    <div class="row g-3 mb-4">
      <div class="col-md-2" v-for="(value, key) in totals" :key="key">
        <div class="card h-100">
          <div class="card-body">
            <div class="text-muted text-capitalize">{{ key }}</div>
            <div class="fs-3">{{ value }}</div>
          </div>
        </div>
      </div>
    </div>
    <div class="row">
      <div class="col-md-6">
        <canvas ref="typeChart"></canvas>
      </div>
      <div class="col-md-6">
        <canvas ref="statusChart"></canvas>
      </div>
    </div>
  </div>
</template>

<script>
import { Chart, BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend } from "chart.js";
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend);

export default {
  components: { AlertBox },
  data() {
    return { error: "", totals: {}, typeCounts: {}, statusCounts: {}, charts: [] };
  },
  async mounted() {
    try {
      const data = await api("/api/admin/dashboard");
      this.totals = data.totals;
      this.typeCounts = data.exam_type_counts;
      this.statusCounts = data.exam_status_counts;
      this.$nextTick(() => this.draw());
    } catch (error) {
      this.error = error.message;
    }
  },
  beforeUnmount() {
    this.charts.forEach((chart) => chart.destroy());
  },
  methods: {
    draw() {
      this.charts.push(
        new Chart(this.$refs.typeChart, {
          type: "bar",
          data: {
            labels: Object.keys(this.typeCounts),
            datasets: [{ label: "Exams by type", data: Object.values(this.typeCounts), backgroundColor: "#0d6efd" }],
          },
        })
      );
      this.charts.push(
        new Chart(this.$refs.statusChart, {
          type: "bar",
          data: {
            labels: Object.keys(this.statusCounts),
            datasets: [{ label: "Exams by status", data: Object.values(this.statusCounts), backgroundColor: "#198754" }],
          },
        })
      );
    },
  },
};
</script>
