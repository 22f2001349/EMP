<template>
  <div>
    <h2>Jobs and exports</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <div class="card mb-4">
      <div class="card-body">
        <h5>Background jobs</h5>
        <p class="text-muted">These queue Celery tasks. Redis and a worker must be running.</p>
        <button class="btn btn-outline-primary me-2" @click="queueReminders">Queue daily reminders</button>
        <button class="btn btn-outline-primary" @click="queueReport">Queue monthly report</button>
        <ul class="mt-3" v-if="reports.length">
          <li v-for="name in reports" :key="name">
            <a href="#" @click.prevent="downloadReport(name)">{{ name }}</a>
          </li>
        </ul>
      </div>
    </div>
    <div class="card">
      <div class="card-body">
        <h5>CSV export</h5>
        <form class="row g-2 align-items-end" @submit.prevent="requestExport">
          <div class="col-md-4">
            <label class="form-label">Type</label>
            <select v-model="exportType" class="form-select">
              <option value="bookings">bookings</option>
              <option value="evaluations">evaluations</option>
              <option value="examinations">examinations</option>
            </select>
          </div>
          <div class="col-md-2">
            <button class="btn btn-primary">Request export</button>
          </div>
        </form>
        <table class="table table-sm mt-3">
          <thead>
            <tr><th>ID</th><th>Type</th><th>Status</th><th>Created</th><th>File</th></tr>
          </thead>
          <tbody>
            <tr v-for="job in jobs" :key="job.id">
              <td>{{ job.id }}</td>
              <td>{{ job.export_type }}</td>
              <td>{{ job.status }}</td>
              <td>{{ job.created_at }}</td>
              <td>
                <button v-if="job.has_file" class="btn btn-sm btn-outline-success" @click="downloadExport(job.id)">
                  Download
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api, getToken } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return { message: "", ok: false, exportType: "bookings", jobs: [], reports: [] };
  },
  async created() {
    await this.refresh();
  },
  methods: {
    async refresh() {
      this.jobs = (await api("/api/admin/exports")).jobs;
      this.reports = (await api("/api/admin/reports")).reports;
    },
    async queueReminders() {
      try {
        const data = await api("/api/admin/jobs/reminders", { method: "POST" });
        this.ok = true;
        this.message = data.message + " task " + data.task_id;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async queueReport() {
      try {
        const data = await api("/api/admin/jobs/monthly-report", { method: "POST", body: JSON.stringify({}) });
        this.ok = true;
        this.message = data.message + " task " + data.task_id;
        setTimeout(() => this.refresh(), 2000);
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async requestExport() {
      try {
        const data = await api("/api/admin/exports", {
          method: "POST",
          body: JSON.stringify({ export_type: this.exportType }),
        });
        this.ok = true;
        this.message = data.message;
        setTimeout(() => this.refresh(), 2000);
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async downloadBlob(path, filename) {
      const response = await fetch(path, { headers: { Authorization: "Bearer " + getToken() } });
      if (!response.ok) {
        throw new Error("Download failed.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    },
    async downloadExport(id) {
      try {
        await this.downloadBlob("/api/admin/exports/" + id + "/download", "export-" + id + ".csv");
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
    async downloadReport(name) {
      try {
        await this.downloadBlob("/api/admin/reports/" + name, name);
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      }
    },
  },
};
</script>
