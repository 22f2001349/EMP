<template>
  <div>
    <h2>People</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <h5>Add examiner</h5>
    <form class="row g-2 mb-4" @submit.prevent="addExaminer">
      <div class="col-12">
        <label class="form-check-label">
          <input
            v-model="form.invite_by_email"
            type="checkbox"
            class="form-check-input me-2"
          />
          Send secure email invitation
        </label>
        <div class="form-text">
          The examiner receives a password-setup link.
          SMTP and EXAMINER_SETUP_URL must be configured.
        </div>
      </div>
      <div class="col-md-3"><input v-model="form.full_name" class="form-control" placeholder="Name" required /></div>
      <div class="col-md-3"><input v-model="form.email" type="email" class="form-control" placeholder="Email" required /></div>
      <div class="col-md-2"><input v-model="form.department" class="form-control" placeholder="Department" /></div>
      <div class="col-md-2"><input v-if="!form.invite_by_email" v-model="form.password" type="password" class="form-control" placeholder="Password" required minlength="6" /></div>
      <div class="col-md-2"><button class="btn btn-primary w-100" :disabled="busy">Create</button></div>
    </form>
    <div class="row">
      <div class="col-12 mb-4">
        <h5>Examiners</h5>
        <p class="small text-muted">
          Deactivating an examiner immediately blocks their existing login token.
          Existing examinations and evaluation history are retained.
        </p>

        <div class="table-responsive">
          <table class="table table-sm align-middle">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Department</th>
                <th>Phone</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="e in examiners" :key="e.id">
                <td>{{ e.full_name }}</td>
                <td>{{ e.email }}</td>
                <td>{{ e.department || '—' }}</td>
                <td>{{ e.phone || '—' }}</td>
                <td>{{ e.status }}</td>
                <td>
                  <div class="d-flex gap-2">
                    <button
                      type="button"
                      class="btn btn-sm btn-outline-primary"
                      :disabled="busy"
                      @click="startExaminerEdit(e)"
                    >Edit</button>

                    <button
                      type="button"
                      class="btn btn-sm"
                      :class="e.status === 'active' ? 'btn-outline-danger' : 'btn-outline-success'"
                      :disabled="busy"
                      @click="toggleExaminerStatus(e)"
                    >
                      {{ e.status === 'active' ? 'Deactivate' : 'Activate' }}
                    </button>
                  </div>
                </td>
              </tr>

              <tr v-if="examiners.length === 0">
                <td colspan="6" class="text-muted">
                  No examiners found.
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <form
          v-if="editingExaminerId !== null"
          class="card card-body mb-3"
          @submit.prevent="saveExaminerEdit"
        >
          <h6>Edit examiner details</h6>

          <fieldset :disabled="busy">
            <div class="row g-2 mb-3">
              <div class="col-md-4">
                <label class="form-label">Full name</label>
                <input
                  v-model="examinerEdit.full_name"
                  required
                  class="form-control"
                />
              </div>

              <div class="col-md-4">
                <label class="form-label">Department</label>
                <input
                  v-model="examinerEdit.department"
                  class="form-control"
                />
              </div>

              <div class="col-md-4">
                <label class="form-label">Phone</label>
                <input
                  v-model="examinerEdit.phone"
                  class="form-control"
                />
              </div>
            </div>

            <div class="d-flex gap-2">
              <button type="submit" class="btn btn-primary">
                Save examiner
              </button>

              <button
                type="button"
                class="btn btn-outline-secondary"
                @click="cancelExaminerEdit"
              >Cancel</button>
            </div>
          </fieldset>
        </form>
      </div>
      <div class="col-12 mb-4">
        <h5>Students</h5>
        <p class="small text-muted">
          Edit student names or activate/deactivate accounts.
          Deactivated students cannot sign in or use their
          existing tokens while inactive. Booking and
          evaluation history is retained.
        </p>

        <div class="table-responsive">
          <table class="table table-sm align-middle">
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in students" :key="s.id">
                <td>{{ s.id }}</td>
                <td>{{ s.full_name }}</td>
                <td>{{ s.email }}</td>
                <td>{{ s.status }}</td>
                <td>
                  <div class="d-flex gap-2">
                    <button
                      type="button"
                      class="btn btn-sm btn-outline-primary"
                      :disabled="busy"
                      @click="startStudentEdit(s)"
                    >Edit</button>

                    <button
                      type="button"
                      class="btn btn-sm"
                      :class="s.status === 'active' ? 'btn-outline-danger' : 'btn-outline-success'"
                      :disabled="busy"
                      @click="toggleStudentStatus(s)"
                    >
                      {{ s.status === 'active' ? 'Deactivate' : 'Activate' }}
                    </button>
                  </div>
                </td>
              </tr>

              <tr v-if="students.length === 0">
                <td colspan="5" class="text-muted">
                  No students found.
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <form
          v-if="editingStudentId !== null"
          class="card card-body mb-3"
          @submit.prevent="saveStudentEdit"
        >
          <h6>Edit student</h6>

          <fieldset :disabled="busy">
            <div class="row g-2 mb-3">
              <div class="col-md-6">
                <label class="form-label">Full name</label>
                <input
                  v-model="studentEdit.full_name"
                  class="form-control"
                  required
                />
              </div>
            </div>

            <div class="d-flex gap-2">
              <button
                type="submit"
                class="btn btn-primary"
              >Save student</button>

              <button
                type="button"
                class="btn btn-outline-secondary"
                @click="cancelStudentEdit"
              >Cancel</button>
            </div>
          </fieldset>
        </form>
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
      examiners: [],
      students: [],
      busy: false,
      editingExaminerId: null,
      examinerEdit: {
        full_name: "",
        department: "",
        phone: "",
      },
      editingStudentId: null,
      studentEdit: {
        full_name: "",
      },
      message: "",
      ok: false,
      form: { full_name: "", email: "", department: "", password: "", invite_by_email: true },
    };
  },
  async created() {
    await this.load();
  },
  methods: {
    async load() {
      this.examiners = (await api("/api/admin/examiners")).examiners;
      this.students = (await api("/api/admin/students")).students;
    },
    startExaminerEdit(examiner) {
      if (this.busy) return;

      this.editingExaminerId = examiner.id;
      this.examinerEdit = {
        full_name: examiner.full_name || "",
        department: examiner.department || "",
        phone: examiner.phone || "",
      };
      this.message = "";
    },

    cancelExaminerEdit() {
      if (!this.busy) this.editingExaminerId = null;
    },

    async saveExaminerEdit() {
      if (this.busy || this.editingExaminerId === null) return;

      const fullName = String(
        this.examinerEdit.full_name || ""
      ).trim();

      if (!fullName) {
        this.ok = false;
        this.message = "Examiner name cannot be blank.";
        return;
      }

      const id = this.editingExaminerId;
      this.busy = true;

      try {
        const data = await api("/api/admin/examiners/" + id, {
          method: "PUT",
          body: JSON.stringify({
            full_name: fullName,
            department: String(
              this.examinerEdit.department || ""
            ).trim(),
            phone: String(
              this.examinerEdit.phone || ""
            ).trim(),
          }),
        });

        await this.load();
        this.editingExaminerId = null;
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },

    async toggleExaminerStatus(examiner) {
      if (this.busy) return;

      const nextStatus = examiner.status === "active"
        ? "inactive" : "active";

      const action = nextStatus === "inactive"
        ? "Deactivate" : "Activate";

      const confirmed = window.confirm(
        action + " examiner " + examiner.full_name +
        " (" + examiner.email + ")?" +
        (nextStatus === "inactive"
          ? " Existing login tokens will stop working immediately."
          : "")
      );

      if (!confirmed) return;

      this.busy = true;

      try {
        const data = await api(
          "/api/admin/examiners/" + examiner.id,
          {
            method: "PUT",
            body: JSON.stringify({
              status: nextStatus,
            }),
          }
        );

        await this.load();

        if (this.editingExaminerId === examiner.id) {
          this.editingExaminerId = null;
        }

        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },

    startStudentEdit(student) {
      if (this.busy) return;

      this.editingStudentId = student.id;
      this.studentEdit = {
        full_name: student.full_name || "",
      };
      this.message = "";
    },

    cancelStudentEdit() {
      if (!this.busy) {
        this.editingStudentId = null;
      }
    },

    async saveStudentEdit() {
      if (this.busy || this.editingStudentId === null) return;

      const fullName = String(
        this.studentEdit.full_name || ""
      ).trim();

      if (!fullName) {
        this.ok = false;
        this.message = "Student name cannot be blank.";
        return;
      }

      const studentId = this.editingStudentId;
      this.busy = true;

      try {
        const data = await api(
          "/api/admin/students/" + studentId,
          {
            method: "PUT",
            body: JSON.stringify({
              full_name: fullName,
            }),
          }
        );

        await this.load();
        this.editingStudentId = null;
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },

    async toggleStudentStatus(student) {
      if (this.busy) return;

      const nextStatus = student.status === "active"
        ? "inactive" : "active";

      const action = nextStatus === "inactive"
        ? "Deactivate" : "Activate";

      const confirmed = window.confirm(
        action + " student " + student.full_name +
        " (" + student.email + ")?" +
        (nextStatus === "inactive"
          ? " The student will lose access while inactive."
          : "")
      );

      if (!confirmed) return;

      this.busy = true;

      try {
        const data = await api(
          "/api/admin/students/" + student.id,
          {
            method: "PUT",
            body: JSON.stringify({
              status: nextStatus,
            }),
          }
        );

        await this.load();

        if (this.editingStudentId === student.id) {
          this.editingStudentId = null;
        }

        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },

    async addExaminer() {
      if (this.busy) return;
      this.busy = true;
      try {
        const payload = { ...this.form };
        if (payload.invite_by_email) {
          delete payload.password;
        } else {
          delete payload.invite_by_email;
        }
        const data = await api("/api/admin/examiners", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        this.ok = true;
        this.message = data.message;
        this.form = { full_name: "", email: "", department: "", password: "", invite_by_email: true };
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
