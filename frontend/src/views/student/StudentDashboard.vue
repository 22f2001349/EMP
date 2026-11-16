<template>
  <div>
    <header class="dashboard-header rounded-4 p-4 p-lg-5 mb-4">
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
        <h1 class="h2 fw-semibold mb-0">Student Dashboard</h1>
        <div class="d-flex flex-wrap gap-2">
          <router-link class="btn btn-light" to="/student/exams">Browse examinations</router-link>
          <router-link class="btn btn-outline-light" to="/student/results">View results</router-link>
        </div>
      </div>
    </header>

    <AlertBox :text="error" />
    <div class="row g-3">
      <div class="col-lg-7">
        <section class="card card-body h-100 shadow-sm" aria-labelledby="student-schedule">
          <h2 id="student-schedule" class="h5 mb-3">My examination schedule</h2>
          <p v-if="!dashboard.bookings.length" class="text-body-secondary mb-0">No bookings yet.</p>
          <div v-else class="table-responsive" tabindex="0" role="region" aria-labelledby="student-schedule">
            <table class="table table-sm align-middle mb-0">
              <thead class="table-light">
                <tr>
                  <th scope="col">Examination</th>
                  <th scope="col">Date and time (IST)</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="booking in dashboard.bookings" :key="booking.id">
                  <td class="fw-semibold">{{ booking.slot?.examination?.name || "Examination" }}</td>
                  <td class="text-nowrap">
                    {{ [booking.slot?.display_date, booking.slot?.display_start_time].filter(Boolean).join(" ") || "—" }}
                  </td>
                  <td><span class="badge text-bg-light text-capitalize">{{ booking.status }}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <div class="col-lg-5">
        <section class="card card-body h-100 shadow-sm" aria-labelledby="student-results">
          <h2 id="student-results" class="h5 mb-3">Published results</h2>
          <p v-if="!dashboard.published_results.length" class="text-body-secondary mb-0">
            No published results yet.
          </p>
          <ul v-else class="list-group list-group-flush">
            <li v-for="result in dashboard.published_results" :key="result.id"
                class="list-group-item px-0 d-flex flex-wrap align-items-center justify-content-between gap-2">
              <span class="fw-semibold text-break">{{ result.slot.examination.name }}</span>
              <span class="badge text-bg-success">
                {{ result.evaluation.total_marks }} / {{ result.slot.examination.max_marks }}
              </span>
            </li>
          </ul>
        </section>
      </div>

      <div class="col-lg-7">
        <section class="card card-body h-100 shadow-sm" aria-labelledby="student-available">
          <h2 id="student-available" class="h5 mb-3">Available examinations</h2>
          <p v-if="!dashboard.available_examinations.length" class="text-body-secondary mb-0">
            No examinations open for booking.
          </p>
          <ul v-else class="list-group list-group-flush">
            <li v-for="exam in dashboard.available_examinations" :key="exam.id"
                class="list-group-item px-0 d-flex flex-wrap align-items-center justify-content-between gap-2">
              <router-link class="fw-semibold text-break" :to="'/student/exams/' + exam.id">
                {{ exam.name }}
              </router-link>
              <span class="badge text-bg-light text-capitalize">{{ exam.exam_type?.replaceAll("_", " ") }}</span>
            </li>
          </ul>
        </section>
      </div>

      <div class="col-lg-5">
        <section class="card card-body h-100 shadow-sm" aria-labelledby="student-upcoming">
          <h2 id="student-upcoming" class="h5 mb-3">Upcoming examinations</h2>
          <p v-if="!dashboard.upcoming_examinations.length" class="text-body-secondary mb-0">
            No upcoming slots.
          </p>
          <ul v-else class="list-group list-group-flush">
            <li v-for="exam in dashboard.upcoming_examinations" :key="exam.id"
                class="list-group-item px-0">
              <router-link class="fw-semibold text-break" :to="'/student/exams/' + exam.id">
                {{ exam.name }}
              </router-link>
              <div class="small text-body-secondary">
                Next slot: {{ exam.next_slot.display_date }} at {{ exam.next_slot.display_start_time }} IST
              </div>
            </li>
          </ul>
        </section>
      </div>
    </div>

    <section class="card card-body shadow-sm mt-3" aria-labelledby="student-export">
      <div class="d-flex flex-wrap align-items-center justify-content-between gap-3">
        <div>
          <h2 id="student-export" class="h5 mb-1">Export Examination History</h2>
          <p class="small text-body-secondary mb-0">The CSV includes marks once results are published.</p>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <button class="btn btn-outline-primary" type="button" :disabled="exportBusy" @click="startExport">
            {{ exportBusy ? "Generating CSV..." : "Export Examination History" }}
          </button>
          <button v-if="exportStatus === 'completed'" class="btn btn-success" type="button"
                  :disabled="downloading" @click="downloadExport">
            {{ downloading ? "Downloading..." : "Download CSV" }}
          </button>
        </div>
      </div>
      <p v-if="exportMessage" class="small mt-3 mb-0" role="status" aria-live="polite">
        {{ exportMessage }}
      </p>
      <p v-if="exportError" class="small text-danger mt-3 mb-0" role="alert">
        {{ exportError }}
      </p>
    </section>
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

<style scoped>
.dashboard-header {
  background: linear-gradient(115deg, #14283f, #1d4667);
  color: #fff;
}
</style>
