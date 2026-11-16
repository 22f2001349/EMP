<template>
  <div>
    <header class="dashboard-header rounded-4 p-4 p-lg-5 mb-4">
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
        <h1 class="h2 fw-semibold mb-0">Admin Dashboard</h1>
        <div class="d-flex flex-wrap gap-2">
          <router-link class="btn btn-light" to="/admin/exams">Examinations</router-link>
          <router-link class="btn btn-outline-light" to="/admin/bookings">Bookings</router-link>
          <router-link class="btn btn-outline-light" to="/admin/search">Search records</router-link>
        </div>
      </div>
    </header>
    <AlertBox :text="error" />
    <p v-if="!loaded && !error" class="text-body-secondary" role="status">Loading dashboard…</p>
    <div v-if="loaded" class="row g-3 mb-4">
      <div class="col-6 col-md-4 col-xl-2" v-for="(value, key) in totals" :key="key">
        <div class="card h-100 shadow-sm">
          <div class="card-body d-flex flex-column justify-content-center text-center">
            <div class="small text-body-secondary text-capitalize">{{ key }}</div>
            <div class="fs-2 fw-semibold">{{ value }}</div>
          </div>
        </div>
      </div>
    </div>
    <div v-if="loaded" class="row g-3">
      <div class="col-lg-6">
        <section class="card card-body shadow-sm h-100" aria-labelledby="exam-type-heading">
          <h2 id="exam-type-heading" class="h5 mb-3">Examinations by type</h2>
          <div v-if="Object.keys(typeCounts).length" class="dashboard-chart position-relative">
            <canvas ref="typeChart" role="img" :aria-label="chartSummary(typeCounts)"></canvas>
          </div>
          <p v-else class="text-body-secondary mb-0">No examinations to show.</p>
        </section>
      </div>
      <div class="col-lg-6">
        <section class="card card-body shadow-sm h-100" aria-labelledby="exam-status-heading">
          <h2 id="exam-status-heading" class="h5 mb-3">Examinations by status</h2>
          <div v-if="Object.keys(statusCounts).length" class="dashboard-chart position-relative">
            <canvas ref="statusChart" role="img" :aria-label="chartSummary(statusCounts)"></canvas>
          </div>
          <p v-else class="text-body-secondary mb-0">No examination statuses to show.</p>
        </section>
      </div>
    </div>
  </div>
</template>

<script>
import { markRaw } from "vue";
import { Chart, BarController, BarElement, CategoryScale, LinearScale, Tooltip } from "chart.js";
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip);

function examLabel(value) {
  return value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
}

export default {
  components: { AlertBox },
  data() {
    return { error: "", loaded: false, totals: {}, typeCounts: {}, statusCounts: {}, charts: [] };
  },
  async mounted() {
    try {
      const data = await api("/api/admin/dashboard");
      this.totals = data.totals;
      this.typeCounts = data.exam_type_counts;
      this.statusCounts = data.exam_status_counts;
      this.loaded = true;
      await this.$nextTick();
      this.drawChart(this.$refs.typeChart, this.typeCounts, "#0d6efd");
      this.drawChart(this.$refs.statusChart, this.statusCounts, "#198754");
    } catch (error) {
      this.error = error.message;
    }
  },
  beforeUnmount() {
    this.charts.forEach((chart) => chart.destroy());
  },
  methods: {
    chartSummary(counts) {
      return Object.entries(counts).map(([label, count]) => examLabel(label) + " " + count).join(", ");
    },
    drawChart(canvas, counts, color) {
      if (!canvas) return;
      const chart = new Chart(canvas, {
        type: "bar",
        data: {
          labels: Object.keys(counts).map(examLabel),
          datasets: [{ label: "Examinations", data: Object.values(counts), backgroundColor: color, maxBarThickness: 72 }],
        },
        options: {
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true, ticks: { precision: 0, maxTicksLimit: 5 } },
          },
        },
      });
      this.charts.push(markRaw(chart));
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
