<template>
  <div>
    <h1 class="h2 mb-4">Student Dashboard</h1>
    <AlertBox :text="error" />
    <div class="row g-3">
      <div class="col-md-6">
        <div class="card h-100 shadow-sm">
          <div class="card-body">
            <h5>Available examinations</h5>
            <p v-if="!dashboard.available_examinations.length" class="text-muted">None open for booking.</p>
            <ul>
              <li v-for="exam in dashboard.available_examinations" :key="exam.id">
                <router-link :to="'/student/exams/' + exam.id">{{ exam.name }} · View available slots</router-link>
                ({{ exam.exam_type }})
              </li>
            </ul>
          </div>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card h-100 shadow-sm">
          <div class="card-body">
            <h5>Upcoming examinations</h5>
            <p v-if="!dashboard.upcoming_examinations.length" class="text-muted">No upcoming slots.</p>
            <ul v-else>
              <li v-for="exam in dashboard.upcoming_examinations" :key="exam.id">
                <router-link :to="'/student/exams/' + exam.id">{{ exam.name }}</router-link>
                · {{ exam.next_slot.display_date }} {{ exam.next_slot.display_start_time }} IST
              </li>
            </ul>
          </div>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card h-100 shadow-sm">
          <div class="card-body">
            <h5>My examination schedule</h5>
            <p v-if="!dashboard.bookings.length" class="text-muted">No active bookings.</p>
            <ul>
              <li v-for="b in dashboard.bookings" :key="b.id">
                {{ b.slot && b.slot.examination ? b.slot.examination.name : "Exam" }}
                on {{ b.slot ? b.slot.display_date : "" }} {{ b.slot ? b.slot.display_start_time : "" }} {{ b.slot ? "IST" : "" }} ({{ b.status }})
              </li>
            </ul>
          </div>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card h-100 shadow-sm">
          <div class="card-body">
            <h5>Published results</h5>
            <p v-if="!dashboard.published_results.length" class="text-muted">No published results yet.</p>
            <ul>
              <li v-for="r in dashboard.published_results" :key="r.id">
                {{ r.slot.examination.name }} — {{ r.evaluation.total_marks }} marks
              </li>
            </ul>
          </div>
        </div>
      </div>
    </div>

    <div class="card shadow-sm mt-4">
      <div class="card-body">
        <h5>Export Examination History</h5>
        <p class="text-muted">
          Generate a CSV containing your examination history.
          Marks are included only after results are published.
        </p>

        <button
          class="btn btn-primary"
          type="button"
          :disabled="exportBusy"
          @click="startExport"
        >
          {{ exportBusy ? "Generating CSV..." : "Export Examination History" }}
        </button>

        <p
          v-if="exportMessage"
          class="mt-3 mb-0"
          role="status"
          aria-live="polite"
        >
          {{ exportMessage }}
        </p>

        <p
          v-if="exportError"
          class="text-danger mt-3 mb-0"
          role="alert"
        >
          {{ exportError }}
        </p>

        <button
          v-if="exportStatus === 'completed'"
          class="btn btn-success mt-3"
          type="button"
          :disabled="downloading"
          @click="downloadExport"
        >
          {{ downloading ? "Downloading..." : "Download CSV" }}
        </button>
      </div>
    </div>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api, getToken, getUser } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return {
      error: "",
      dashboard: { available_examinations: [], upcoming_examinations: [], bookings: [], published_results: [] },
      exportJobId: null,
      exportStatus: "",
      exportBusy: false,
      exportMessage: "",
      exportError: "",
      downloading: false,
      exportTimer: null,
      checkingExportJobId: null,
      exportActive: true,
    };
  },
  async created() {
    this.restoreExport();

    try {
      this.dashboard = await api("/api/student/dashboard");
    } catch (error) {
      this.error = error.message;
    }
  },
  beforeUnmount() {
    this.exportActive = false;
    this.stopExportPolling();
  },
  methods: {
    exportStorageKey() {
      const user = getUser();
      if (!user || user.role !== "student" || !user.id) return null;
      return "emp_student_export_" + user.id;
    },
    saveExport() {
      const key = this.exportStorageKey();
      if (key && this.exportJobId) {
        sessionStorage.setItem(key, String(this.exportJobId));
      }
    },
    restoreExport() {
      const key = this.exportStorageKey();
      if (!key) return;

      const stored = sessionStorage.getItem(key);
      if (!stored || !/^[1-9]\d*$/.test(stored)) {
        if (stored) sessionStorage.removeItem(key);
        return;
      }

      this.exportJobId = Number(stored);
      this.exportBusy = true;
      this.exportMessage = "Checking your previous export...";

      this.exportTimer = setInterval(() => {
        this.checkExportStatus();
      }, 2000);

      this.checkExportStatus();
    },
    stopExportPolling() {
      if (this.exportTimer !== null) {
        clearInterval(this.exportTimer);
        this.exportTimer = null;
      }
    },
    async startExport() {
      if (this.exportBusy) return;

      this.stopExportPolling();
      this.exportBusy = true;
      this.exportError = "";
      this.exportMessage = "Submitting your export request...";
      this.exportStatus = "";
      this.exportJobId = null;

      try {
        const response = await api("/api/student/exports", {
          method: "POST",
        });

        if (!this.exportActive) return;

        this.exportJobId = response.job.id;
        this.saveExport();
        this.exportStatus = response.job.status;
        this.exportMessage = "Export queued. Preparing your CSV...";

        this.exportTimer = setInterval(() => {
          this.checkExportStatus();
        }, 2000);

        await this.checkExportStatus();
      } catch (error) {
        if (!this.exportActive) return;
        this.stopExportPolling();
        this.exportBusy = false;
        this.exportMessage = "";
        this.exportError = error.message;
      }
    },
    async checkExportStatus() {
      if (
        !this.exportActive ||
        !this.exportJobId ||
        this.checkingExportJobId === this.exportJobId
      ) {
        return;
      }

      const requestedId = this.exportJobId;
      this.checkingExportJobId = requestedId;

      try {
        const response = await api(
          "/api/student/exports/" + requestedId
        );

        if (!this.exportActive || this.exportJobId !== requestedId) return;

        const job = response.job;
        this.exportStatus = job.status;

        if (job.status === "completed") {
          this.stopExportPolling();
          this.exportBusy = false;
          this.exportMessage = "Your CSV is ready to download.";
        } else if (job.status === "failed") {
          this.stopExportPolling();
          this.exportBusy = false;
          this.exportMessage = "";
          this.exportError = job.error_message || "Export generation failed.";
        } else {
          this.exportMessage = "Generating your CSV...";
        }
      } catch (error) {
        if (!this.exportActive || this.exportJobId !== requestedId) return;
        this.stopExportPolling();
        this.exportBusy = false;
        this.exportMessage = "";
        this.exportError = error.message;

        if (error.status === 404) {
          const key = this.exportStorageKey();
          if (key) sessionStorage.removeItem(key);
          this.exportJobId = null;
          this.exportStatus = "";
        }
      } finally {
        if (this.checkingExportJobId === requestedId) {
          this.checkingExportJobId = null;
        }
      }
    },
    async downloadExport() {
      if (!this.exportJobId || this.downloading) return;

      this.downloading = true;
      this.exportError = "";

      try {
        const token = getToken();
        if (!token) {
          throw new Error("Session expired. Please log in again.");
        }

        const response = await fetch(
          "/api/student/exports/" + this.exportJobId + "/download",
          {
            headers: {
              Authorization: "Bearer " + token,
            },
          }
        );

        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.error || "CSV download failed.");
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");

        link.href = url;
        link.download = "student-history-" + this.exportJobId + ".csv";
        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(url);
      } catch (error) {
        if (this.exportActive) {
          this.exportError = error.message;
        }
      } finally {
        if (this.exportActive) {
          this.downloading = false;
        }
      }
    },
  },
};
</script>
