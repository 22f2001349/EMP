<template>
  <div>
    <h2>Search</h2>
    <form class="row g-2 mb-3" @submit.prevent="search">
      <div class="col-md-6"><input v-model="q" class="form-control" placeholder="Name, email, exam..." required /></div>
      <div class="col-md-3">
        <select v-model="type" class="form-select">
          <option value="all">All</option>
          <option value="students">Students</option>
          <option value="examiners">Examiners</option>
          <option value="examinations">Examinations</option>
          <option value="bookings">Bookings</option>
        </select>
      </div>
      <div class="col-md-3"><button class="btn btn-primary w-100">Search</button></div>
    </form>
    <AlertBox :text="error" />
    <pre class="bg-light p-3">{{ JSON.stringify(result, null, 2) }}</pre>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return { q: "", type: "all", result: {}, error: "" };
  },
  methods: {
    async search() {
      this.error = "";
      try {
        this.result = await api("/api/admin/search?q=" + encodeURIComponent(this.q) + "&type=" + this.type);
      } catch (error) {
        this.error = error.message;
      }
    },
  },
};
</script>
