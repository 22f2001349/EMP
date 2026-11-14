<template>
  <div>
    <h2>Courses</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />

    <form class="row g-2 mb-3" @submit.prevent="create">
      <div class="col-md-2">
        <input v-model="form.code" class="form-control" placeholder="Code" required />
      </div>
      <div class="col-md-4">
        <input v-model="form.name" class="form-control" placeholder="Name" required />
      </div>
      <div class="col-md-4">
        <input v-model="form.description" class="form-control" placeholder="Description" />
      </div>
      <div class="col-md-2">
        <button class="btn btn-primary w-100" :disabled="busy">Add</button>
      </div>
    </form>

    <div class="table-responsive">
      <table class="table align-middle">
        <thead>
          <tr>
            <th>Code</th>
            <th>Name</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="course in courses" :key="course.id">
            <td>{{ course.code }}</td>
            <td>{{ course.name }}</td>
            <td>{{ course.status }}</td>
            <td>
              <button
                type="button"
                class="btn btn-sm btn-outline-primary me-2"
                :disabled="busy"
                @click="startEdit(course)"
              >Edit</button>
              <button
                type="button"
                class="btn btn-sm btn-outline-danger"
                :disabled="busy"
                @click="remove(course)"
              >Delete</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <form
      v-if="editingId !== null"
      class="card card-body mt-3"
      @submit.prevent="saveEdit"
    >
      <h5>Edit course</h5>

      <div class="row g-2">
        <div class="col-md-3">
          <label class="form-label">Course code</label>
          <input v-model="editForm.code" class="form-control" required />
        </div>
        <div class="col-md-4">
          <label class="form-label">Course name</label>
          <input v-model="editForm.name" class="form-control" required />
        </div>
        <div class="col-md-3">
          <label class="form-label">Description</label>
          <input v-model="editForm.description" class="form-control" />
        </div>
        <div class="col-md-2">
          <label class="form-label">Status</label>
          <select v-model="editForm.status" class="form-select">
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </select>
        </div>
      </div>

      <div class="d-flex gap-2 mt-3">
        <button class="btn btn-primary" :disabled="busy">
          Save changes
        </button>
        <button
          type="button"
          class="btn btn-outline-secondary"
          :disabled="busy"
          @click="cancelEdit"
        >Cancel</button>
      </div>
    </form>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return {
      courses: [],
      message: "",
      ok: false,
      busy: false,
      editingId: null,
      form: {
        code: "",
        name: "",
        description: "",
      },
      editForm: {
        code: "",
        name: "",
        description: "",
        status: "active",
      },
    };
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      const data = await api("/api/admin/courses");
      this.courses = data.courses;
    },
    async create() {
      if (this.busy) return;
      this.busy = true;
      try {
        const data = await api("/api/admin/courses", {
          method: "POST",
          body: JSON.stringify(this.form),
        });
        this.ok = true;
        this.message = data.message;
        this.form = { code: "", name: "", description: "" };
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    startEdit(course) {
      this.editingId = course.id;
      this.editForm = {
        code: course.code,
        name: course.name,
        description: course.description || "",
        status: course.status || "active",
      };
      this.message = "";
    },
    cancelEdit() {
      this.editingId = null;
      this.message = "";
    },
    async saveEdit() {
      if (this.editingId === null || this.busy) return;

      const payload = {
        code: this.editForm.code.trim(),
        name: this.editForm.name.trim(),
        description: this.editForm.description.trim(),
        status: this.editForm.status,
      };

      if (!payload.code || !payload.name) {
        this.ok = false;
        this.message = "Course code and name are required.";
        return;
      }

      this.busy = true;
      try {
        const data = await api(
          "/api/admin/courses/" + this.editingId,
          {
            method: "PUT",
            body: JSON.stringify(payload),
          }
        );

        this.ok = true;
        this.message = data.message;
        this.editingId = null;
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    async remove(course) {
      if (this.busy) return;

      const confirmed = window.confirm(
        "Delete course " + course.code + "? " +
        "Courses with examinations cannot be deleted."
      );

      if (!confirmed) return;

      this.busy = true;
      try {
        const data = await api(
          "/api/admin/courses/" + course.id,
          { method: "DELETE" }
        );

        if (this.editingId === course.id) {
          this.editingId = null;
        }

        this.ok = true;
        this.message = data.message;
        await this.load();
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
  },
};
</script>
