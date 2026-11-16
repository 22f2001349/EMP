<template>
  <div>
    <header class="dashboard-header rounded-4 p-4 p-lg-5 mb-4">
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
        <h1 class="h2 fw-semibold mb-0">Examiner Dashboard</h1>
        <router-link class="btn btn-light" to="/examiner/slots">Manage slots</router-link>
      </div>
    </header>
    <AlertBox :text="error" />
    <div class="row g-3 mb-4">
      <div v-for="(value, label) in stats" :key="label" class="col-6 col-lg-3">
        <div class="card h-100 shadow-sm">
          <div class="card-body d-flex flex-column justify-content-center text-center">
            <div class="small text-body-secondary">{{ label }}</div>
            <div class="fs-2 fw-semibold">{{ value }}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="row g-3 align-items-start">
      <div class="col-lg-4">
        <section class="card shadow-sm" aria-labelledby="assigned-heading">
          <div class="card-body">
            <h2 id="assigned-heading" class="h5 mb-3">Assigned examinations</h2>
            <p v-if="!dashboard.assigned_examinations.length" class="text-body-secondary mb-0">
              No examinations assigned.
            </p>
            <ul v-else class="list-group list-group-flush">
              <li v-for="exam in dashboard.assigned_examinations" :key="exam.id"
                  class="list-group-item px-0 d-flex flex-wrap align-items-center justify-content-between gap-2">
                <span class="fw-semibold text-break">{{ exam.name }}</span>
                <span class="badge text-bg-light text-capitalize">{{ formatStatus(exam.status) }}</span>
              </li>
            </ul>
          </div>
        </section>
      </div>

      <div class="col-lg-8">
        <section class="card shadow-sm" aria-labelledby="slots-heading">
          <div class="card-body">
            <div class="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-3">
              <div>
                <h2 id="slots-heading" class="h5 mb-1">Created examination slots</h2>
                <p v-if="dashboard.created_slots.length" class="small text-body-secondary mb-0" role="status">
                  {{ visibleSlots.length }} of {{ dashboard.created_slots.length }} slots
                </p>
              </div>
              <input v-if="dashboard.created_slots.length" v-model="slotQuery" type="search"
                     class="form-control form-control-sm slot-filter"
                     placeholder="Filter by exam name" aria-label="Filter slots by exam name" />
            </div>
            <p v-if="!visibleSlots.length" class="text-body-secondary mb-0">
              {{ dashboard.created_slots.length ? "No slots match your filter." : "No slots created." }}
            </p>
            <div v-else class="table-responsive slot-list border rounded" tabindex="0"
                 role="region" aria-labelledby="slots-heading">
              <table class="table table-sm table-hover align-middle mb-0">
                <thead class="table-light sticky-top">
                  <tr>
                    <th scope="col">Exam</th>
                    <th scope="col">Date and time (IST)</th>
                    <th scope="col">Status</th>
                    <th scope="col" class="text-end">Action</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="slot in visibleSlots" :key="slot.id">
                    <td>
                      <div class="fw-semibold">{{ slot.examination?.name || "Examination" }}</div>
                      <div class="small text-body-secondary">Slot #{{ slot.id }}</div>
                    </td>
                    <td class="text-nowrap">
                      <div>{{ slot.display_date || "—" }}</div>
                      <div v-if="slot.display_start_time" class="small">
                        {{ slot.display_start_time }}<span v-if="slot.display_end_time">–{{ slot.display_end_time }}</span>
                        <span v-if="slot.display_end_date && slot.display_end_date !== slot.display_date">
                          (ends {{ slot.display_end_date }})
                        </span>
                      </div>
                    </td>
                    <td><span class="badge text-bg-light text-capitalize">{{ formatStatus(slot.status) }}</span></td>
                    <td class="text-end">
                      <router-link class="btn btn-sm btn-outline-primary text-nowrap"
                                   :to="'/examiner/slots/' + slot.id"
                                   :aria-label="'View students for slot ' + slot.id">
                        View students
                      </router-link>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>
      </div>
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
      error: "",
      slotQuery: "",
      dashboard: { assigned_examinations: [], created_slots: [], booked_students: 0, pending_evaluations: 0 },
    };
  },
  async created() {
    try {
      this.dashboard = await api("/api/examiner/dashboard");
    } catch (error) {
      this.error = error.message;
    }
  },
  computed: {
    stats() {
      return {
        "Assigned exams": this.dashboard.assigned_examinations.length,
        "Created slots": this.dashboard.created_slots.length,
        "Booked students": this.dashboard.booked_students,
        "Pending evaluations": this.dashboard.pending_evaluations,
      };
    },
    visibleSlots() {
      const query = this.slotQuery.trim().toLowerCase();
      return this.dashboard.created_slots
        .filter((slot) => (slot.examination?.name || "").toLowerCase().includes(query))
        .sort((first, second) => {
          const firstTime = (first.display_date || "") + (first.display_start_time || "");
          const secondTime = (second.display_date || "") + (second.display_start_time || "");
          return secondTime.localeCompare(firstTime) || first.id - second.id;
        });
    },
  },
  methods: {
    formatStatus(status) {
      return status?.replaceAll("_", " ") || "—";
    },
  },
};
</script>

<style scoped>
.dashboard-header {
  background: linear-gradient(115deg, #14283f, #1d4667);
  color: #fff;
}

.slot-filter {
  max-width: 13rem;
}

.slot-list {
  max-height: 22rem;
  overflow: auto;
}
</style>
