<template>
  <div>
    <header class="dashboard-header rounded-4 p-4 p-lg-5 mb-4">
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
        <h1 class="h2 fw-semibold mb-0">Admin Dashboard</h1>
        <div class="d-flex flex-wrap gap-2">
          <router-link class="btn btn-light" to="/admin/exams">Examinations</router-link>
          <router-link class="btn btn-outline-light" to="/admin/bookings">Bookings</router-link>
        </div>
      </div>
    </header>
    <AlertBox :text="error" />
    <div class="row g-3 mb-4">
      <div class="col-6 col-md-4 col-xl-2" v-for="(value, key) in totals" :key="key">
        <div class="card h-100 shadow-sm">
          <div class="card-body d-flex flex-column justify-content-center text-center py-3 py-md-4">
            <div class="small text-body-secondary text-capitalize">{{ key }}</div>
            <div class="fs-2 fw-semibold lh-sm mt-1">{{ value }}</div>
          </div>
        </div>
      </div>
    </div>
    <div class="row g-3">
      <div class="col-md-6">
        <section class="card card-body shadow-sm h-100" aria-labelledby="exam-type-heading">
          <h2 id="exam-type-heading" class="h6 mb-3">Examinations by type</h2>
          <div class="dashboard-chart position-relative">
            <canvas ref="typeChart" role="img" aria-label="Examinations by type"></canvas>
          </div>
        </section>
      </div>
      <div class="col-md-6">
        <section class="card card-body shadow-sm h-100" aria-labelledby="exam-status-heading">
          <h2 id="exam-status-heading" class="h6 mb-3">Examinations by status</h2>
          <div class="dashboard-chart position-relative">
            <canvas ref="statusChart" role="img" aria-label="Examinations by status"></canvas>
          </div>
        </section>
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
      const chartOptions = () => ({
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0, maxTicksLimit: 5 } } },
      });
      this.charts.push(
        new Chart(this.$refs.typeChart, {
          type: "bar",
          data: {
            labels: Object.keys(this.typeCounts),
            datasets: [{ label: "Exams by type", data: Object.values(this.typeCounts), backgroundColor: "#0d6efd", maxBarThickness: 72 }],
          },
          options: chartOptions(),
        })
      );
      this.charts.push(
        new Chart(this.$refs.statusChart, {
          type: "bar",
          data: {
            labels: Object.keys(this.statusCounts),
            datasets: [{ label: "Exams by status", data: Object.values(this.statusCounts), backgroundColor: "#198754", maxBarThickness: 72 }],
          },
          options: chartOptions(),
        })
      );
    },
  },
};
</script>

<style scoped>
.dashboard-header {
  background: linear-gradient(115deg, #14283f, #1d4667);
  color: #fff;
}
.dashboard-chart {
  height: 11rem;
}
</style>
