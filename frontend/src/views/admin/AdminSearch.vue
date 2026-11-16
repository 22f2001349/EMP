<template>
  <div>
    <h1 class="h2 mb-3">Search</h1>
    <form class="row g-2 mb-3" @submit.prevent="search">
      <div class="col-md-6">
        <label class="visually-hidden" for="admin-search-query">Search query</label>
        <input id="admin-search-query" v-model="q" class="form-control"
               placeholder="Name, email, or record ID" required />
      </div>
      <div class="col-md-3">
        <label class="visually-hidden" for="admin-search-category">Result category</label>
        <select id="admin-search-category" v-model="type" class="form-select">
          <option value="all">All</option>
          <option value="students">Students</option>
          <option value="examiners">Examiners</option>
          <option value="examinations">Examinations</option>
          <option value="bookings">Bookings</option>
        </select>
      </div>
      <div class="col-md-3">
        <button type="submit" class="btn btn-primary w-100" :disabled="loading">
          {{ loading ? "Searching…" : "Search" }}
        </button>
      </div>
    </form>
    <p class="small text-muted">
      Enter a numeric ID to include exact record-ID matches.
      Select a category to narrow your search.
    </p>
    <AlertBox :text="error" />
    <p v-if="result && !tables.length" class="text-body-secondary" role="status">
      No matching records found.
    </p>

    <section v-for="table in tables" :key="table.id" class="card shadow-sm mb-3">
      <h2 :id="'search-' + table.id" class="card-header bg-white h5 mb-0">
        {{ table.title }} <span class="small text-body-secondary">({{ table.rows.length }})</span>
      </h2>
      <div class="table-responsive" tabindex="0" role="region" :aria-labelledby="'search-' + table.id">
        <table class="table table-striped align-middle mb-0">
          <thead class="table-light">
            <tr>
              <th v-for="heading in table.headings" :key="heading" scope="col">{{ heading }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in table.rows" :key="row[0]">
              <td v-for="(value, index) in row" :key="index">{{ value === "" || value == null ? "—" : value }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

const tables = [
  {
    id: "students",
    title: "Students",
    headings: ["ID", "Name", "Email", "Status"],
    row: (student) => [student.id, student.full_name, student.email, label(student.status)],
  },
  {
    id: "examiners",
    title: "Examiners",
    headings: ["ID", "Name", "Email", "Department", "Status"],
    row: (examiner) => [
      examiner.id, examiner.full_name, examiner.email, examiner.department, label(examiner.status),
    ],
  },
  {
    id: "examinations",
    title: "Examinations",
    headings: ["ID", "Examination", "Course", "Type", "Status", "Maximum marks"],
    row: (exam) => [
      exam.id, exam.name, exam.course?.code ?? exam.course_id,
      label(exam.exam_type), label(exam.status), exam.max_marks,
    ],
  },
  {
    id: "bookings",
    title: "Bookings",
    headings: ["ID", "Student", "Examination", "Examiner", "Slot (IST)", "Status"],
    row: (booking) => [
      booking.id,
      booking.student?.full_name ?? booking.student_id,
      booking.slot?.examination?.name,
      booking.slot?.examiner?.full_name,
      [booking.slot?.display_date, booking.slot?.display_start_time].filter(Boolean).join(" "),
      label(booking.status),
    ],
  },
];

function label(value) {
  if (!value) return "";
  const text = value.replaceAll("_", " ");
  return text[0].toUpperCase() + text.slice(1);
}

export default {
  components: { AlertBox },
  data() {
    return { q: "", type: "all", result: null, error: "", loading: false };
  },
  computed: {
    tables() {
      return tables.filter(({ id }) => this.result?.[id]?.length).map((table) => ({
        ...table,
        rows: this.result[table.id].map(table.row),
      }));
    },
  },
  methods: {
    async search() {
      if (this.loading) return;
      this.loading = true;
      this.error = "";
      this.result = null;
      try {
        this.result = await api("/api/admin/search?q=" + encodeURIComponent(this.q) + "&type=" + this.type);
      } catch (error) {
        this.error = error.message;
      } finally {
        this.loading = false;
      }
    },
  },
};
</script>
