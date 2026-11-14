<template>
  <div v-if="exam">
    <h2>{{ exam.name }}</h2>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />

    <section class="card card-body mb-3">
      <h5>Examination details and timelines</h5>
      <p class="small text-muted">
        Scheduling times below are entered in IST (Asia/Kolkata).
        The application converts them to UTC for storage.
        Leave a time blank to remove that boundary.
      </p>

      <p v-if="exam.results_published" class="text-muted">
        Published examination details are locked.
      </p>

      <form @submit.prevent="saveDetails">
        <fieldset :disabled="busy || exam.results_published">
          <div class="row g-2 mb-3">
            <div class="col-md-5">
              <label class="form-label">Examination name</label>
              <input
                v-model="editForm.name"
                class="form-control"
                required
              />
            </div>
            <div class="col-md-3">
              <label class="form-label">Examination type</label>
              <select v-model="editForm.exam_type" class="form-select">
                <option value="viva">Viva</option>
                <option value="practical">Practical</option>
                <option value="project_demo">Project Demo</option>
                <option value="assessment">Assessment</option>
              </select>
            </div>
            <div class="col-md-2">
              <label class="form-label">Duration (minutes)</label>
              <input
                v-model.number="editForm.duration_minutes"
                type="number"
                min="1"
                step="1"
                class="form-control"
                required
              />
            </div>
            <div class="col-md-2">
              <label class="form-label">Maximum marks</label>
              <input
                v-model.number="editForm.max_marks"
                type="number"
                min="1"
                step="1"
                class="form-control"
                required
              />
            </div>
          </div>

          <div class="mb-3">
            <label class="form-label">Instructions</label>
            <textarea
              v-model="editForm.instructions"
              class="form-control"
              rows="2"
            ></textarea>
          </div>

          <h6>Examiner slot creation window (IST)</h6>
          <div class="row g-2 mb-3">
            <div class="col-md-6">
              <label class="form-label">Slot creation starts</label>
              <input
                v-model="editForm.slot_creation_start"
                type="datetime-local"
                class="form-control"
              />
            </div>
            <div class="col-md-6">
              <label class="form-label">Slot creation ends</label>
              <input
                v-model="editForm.slot_creation_end"
                type="datetime-local"
                class="form-control"
              />
            </div>
          </div>

          <h6>Student booking window (IST)</h6>
          <div class="row g-2 mb-3">
            <div class="col-md-6">
              <label class="form-label">Booking starts</label>
              <input
                v-model="editForm.booking_start"
                type="datetime-local"
                class="form-control"
              />
            </div>
            <div class="col-md-6">
              <label class="form-label">Booking ends</label>
              <input
                v-model="editForm.booking_end"
                type="datetime-local"
                class="form-control"
              />
            </div>
          </div>

          <button class="btn btn-primary" type="submit">
            Save examination details
          </button>
        </fieldset>
      </form>
    </section>

    <section class="mb-3">
      <h5>Delete examination</h5>
      <p class="small text-muted">
        Deletion is blocked by the backend if any booking
        history exists. Published examinations are locked
        from deletion in this interface.
      </p>
      <button
        type="button"
        class="btn btn-outline-danger"
        :disabled="busy || exam.results_published"
        @click="deleteExam"
      >Delete examination</button>
    </section>
    <div class="mb-3">
      <label class="form-label">Status</label>
      <div class="d-flex gap-2">
        <select
          v-model="status"
          class="form-select w-auto"
          :disabled="busy || exam.results_published"
        >
          <option value="draft">draft</option>
          <option value="slot_creation">slot_creation</option>
          <option value="booking_open">booking_open</option>
          <option value="closed">closed</option>
          <option value="completed">completed</option>
        </select>
        <button
          class="btn btn-primary"
          :disabled="busy || exam.results_published"
          @click="setStatus"
        >Update status</button>
        <button
          class="btn btn-success"
          :disabled="busy || exam.results_published"
          @click="publish"
        >{{ exam.results_published ? 'Results published' : 'Publish results' }}</button>
      </div>
    </div>
    <section class="mb-4">
      <h5>Examination rubrics</h5>
      <p v-if="exam.results_published" class="text-muted">
        Published examination rubrics cannot be modified.
      </p>

      <form class="row g-2 mb-3" @submit.prevent="addRubric">
        <div class="col-md-5">
          <input v-model="rubric.criterion_name"
                 class="form-control" placeholder="Criterion"
                 required :disabled="busy || exam.results_published" />
        </div>
        <div class="col-md-3">
          <input v-model.number="rubric.max_marks" type="number"
                 min="1" step="1" class="form-control"
                 placeholder="Maximum marks"
                 required :disabled="busy || exam.results_published" />
        </div>
        <div class="col-md-2">
          <button class="btn btn-outline-primary"
                  :disabled="busy || exam.results_published">
            Add rubric
          </button>
        </div>
      </form>

      <div class="table-responsive">
        <table class="table table-sm align-middle">
          <thead>
            <tr>
              <th>Criterion</th>
              <th>Max marks</th>
              <th>Weightage</th>
              <th>Description</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rubrics" :key="r.id">
              <td>{{ r.criterion_name }}</td>
              <td>{{ r.max_marks }}</td>
              <td>{{ r.weightage }}</td>
              <td>{{ r.description }}</td>
              <td>
                <button type="button"
                        class="btn btn-sm btn-outline-primary me-2"
                        :disabled="busy || exam.results_published"
                        @click="startRubricEdit(r)">Edit</button>
                <button type="button"
                        class="btn btn-sm btn-outline-danger"
                        :disabled="busy || exam.results_published"
                        @click="deleteRubric(r)">Delete</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <form v-if="editingRubricId !== null"
            class="card card-body"
            @submit.prevent="saveRubricEdit">
        <h6>Edit rubric</h6>
        <fieldset :disabled="busy || exam.results_published">
          <div class="row g-2 mb-3">
            <div class="col-md-5">
              <label class="form-label">Criterion</label>
              <input v-model="rubricEdit.criterion_name"
                     class="form-control" required />
            </div>
            <div class="col-md-3">
              <label class="form-label">Maximum marks</label>
              <input v-model.number="rubricEdit.max_marks"
                     type="number" min="1" step="1"
                     class="form-control" required />
            </div>
            <div class="col-md-4">
              <label class="form-label">Weightage</label>
              <input v-model.number="rubricEdit.weightage"
                     type="number" min="0.01" step="any"
                     class="form-control" required />
            </div>
          </div>

          <div class="mb-3">
            <label class="form-label">Description</label>
            <textarea v-model="rubricEdit.description"
                      class="form-control"></textarea>
          </div>

          <div class="d-flex gap-2">
            <button type="submit" class="btn btn-primary">
              Save rubric
            </button>
            <button type="button"
                    class="btn btn-outline-secondary"
                    @click="cancelRubricEdit">Cancel</button>
          </div>
        </fieldset>
      </form>
    </section>
    <section class="mb-4">
      <h5>Examiner assignments</h5>

      <p v-if="exam.results_published" class="small text-muted">
        Published examination assignments are locked.
      </p>
      <p class="small text-muted">
        Removing an assignment does not delete or reassign
        existing examination slots or student bookings.
        Review those records before removing an examiner.
      </p>

      <form class="row g-2 mb-3" @submit.prevent="assign">
        <div class="col-md-6">
          <select
            v-model="examinerId"
            class="form-select"
            required
            :disabled="busy || exam.results_published"
          >
            <option value="">Select examiner</option>
            <option
              v-for="e in examiners"
              :key="e.id"
              :value="e.id"
            >{{ e.full_name }}</option>
          </select>
        </div>
        <div class="col-md-2">
          <button
            class="btn btn-outline-primary"
            :disabled="busy || exam.results_published"
          >Assign</button>
        </div>
      </form>

      <ul class="list-group">
        <li
          v-for="a in assignments"
          :key="a.id"
          class="list-group-item d-flex align-items-center justify-content-between gap-2"
        >
          <span>
            {{ a.examiner ? a.examiner.full_name : 'Examiner #' + a.examiner_id }}
          </span>
          <button
            type="button"
            class="btn btn-sm btn-outline-danger"
            :disabled="busy || exam.results_published"
            @click="removeAssignment(a)"
          >Remove</button>
        </li>
        <li
          v-if="assignments.length === 0"
          class="list-group-item text-muted"
        >No examiners assigned.</li>
      </ul>
    </section>
  </div>
</template>

<script>
import AlertBox from "../../components/AlertBox.vue";
import { api } from "../../api";

export default {
  components: { AlertBox },
  data() {
    return {
      exam: null,
      busy: false,
      editForm: {
        name: "",
        exam_type: "viva",
        duration_minutes: 30,
        max_marks: 100,
        instructions: "",
        slot_creation_start: "",
        slot_creation_end: "",
        booking_start: "",
        booking_end: "",
      },
      rubrics: [],
      examiners: [],
      assignments: [],
      status: "draft",
      examinerId: "",
      rubric: { criterion_name: "", max_marks: 10 },
      editingRubricId: null,
      rubricEdit: {
        criterion_name: "",
        max_marks: 10,
        weightage: 1,
        description: "",
      },
      message: "",
      ok: false,
    };
  },
  async created() {
    await this.load();
  },
  methods: {
    utcToISTInput(value) {
      if (!value) return "";

      // Existing examination timestamps without offsets
      // represent UTC, not the browser's local timezone.
      const text = String(value).trim();
      const hasOffset = /(?:Z|[+-]\d{2}:\d{2})$/i.test(text);
      const normalized = hasOffset ? text : text + "Z";
      const date = new Date(normalized);

      if (Number.isNaN(date.getTime())) {
        throw new Error("Invalid stored examination timestamp.");
      }

      const istMillis = date.getTime() + 330 * 60 * 1000;
      return new Date(istMillis).toISOString().slice(0, 16);
    },
    istInputToUTC(value) {
      if (!value) return null;

      // An explicit +05:30 offset prevents browser timezone
      // settings from changing the submitted instant.
      const date = new Date(value + ":00+05:30");

      if (Number.isNaN(date.getTime())) {
        throw new Error("Invalid IST examination time.");
      }

      return date.toISOString().slice(0, 19) + "Z";
    },
    loadEditor() {
      this.editForm = {
        name: this.exam.name || "",
        exam_type: this.exam.exam_type,
        duration_minutes: Number(this.exam.duration_minutes),
        max_marks: Number(this.exam.max_marks),
        instructions: this.exam.instructions || "",
        slot_creation_start: this.utcToISTInput(
          this.exam.slot_creation_start
        ),
        slot_creation_end: this.utcToISTInput(
          this.exam.slot_creation_end
        ),
        booking_start: this.utcToISTInput(
          this.exam.booking_start
        ),
        booking_end: this.utcToISTInput(
          this.exam.booking_end
        ),
      };
    },
    async saveDetails() {
      if (!this.exam || this.busy || this.exam.results_published) {
        return;
      }

      const form = this.editForm;
      const name = form.name.trim();
      const duration = Number(form.duration_minutes);
      const maxMarks = Number(form.max_marks);

      if (
        !name ||
        !Number.isInteger(duration) ||
        duration < 1 ||
        !Number.isInteger(maxMarks) ||
        maxMarks < 1
      ) {
        this.ok = false;
        this.message = (
          "Name, positive integer duration and " +
          "positive integer maximum marks are required."
        );
        return;
      }

      const validWindow = (start, end) => (
        !start || !end || start <= end
      );

      if (
        !validWindow(
          form.slot_creation_start, form.slot_creation_end
        ) ||
        !validWindow(
          form.booking_start, form.booking_end
        )
      ) {
        this.ok = false;
        this.message = (
          "Each window must end at or after its start."
        );
        return;
      }

      this.busy = true;
      try {
        const payload = {
          name,
          exam_type: form.exam_type,
          duration_minutes: duration,
          max_marks: maxMarks,
          instructions: form.instructions,
          slot_creation_start: this.istInputToUTC(
            form.slot_creation_start
          ),
          slot_creation_end: this.istInputToUTC(
            form.slot_creation_end
          ),
          booking_start: this.istInputToUTC(
            form.booking_start
          ),
          booking_end: this.istInputToUTC(
            form.booking_end
          ),
        };

        const data = await api(
          "/api/admin/examinations/" + this.exam.id,
          {
            method: "PUT",
            body: JSON.stringify(payload),
          }
        );

        await this.load();
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    async deleteExam() {
      if (!this.exam || this.busy || this.exam.results_published) {
        return;
      }

      const examId = this.exam.id;
      const confirmed = window.prompt(
        "Permanently delete examination #" + examId +
        " (" + this.exam.name + ")? Type DELETE to confirm. " +
        "Examinations with booking history cannot be deleted."
      );

      if (confirmed !== "DELETE") return;

      this.busy = true;
      try {
        await api(
          "/api/admin/examinations/" + examId,
          { method: "DELETE" }
        );
        await this.$router.push("/admin/exams");
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    async load() {
      const exams = (await api("/api/admin/examinations")).examinations;
      this.exam = exams.find((item) => String(item.id) === String(this.$route.params.id));
      if (!this.exam) {
        this.ok = false;
        this.message = "Examination not found.";
        return;
      }
      this.status = this.exam.status;
      this.loadEditor();
      this.rubrics = (await api("/api/admin/examinations/" + this.exam.id + "/rubrics")).rubrics;
      this.assignments = (await api("/api/admin/examinations/" + this.exam.id + "/assignments")).assignments;
      this.examiners = (await api("/api/admin/examiners")).examiners;
    },
    async setStatus() {
      if (!this.exam || this.busy || this.exam.results_published) {
        return;
      }

      this.busy = true;

      try {
        const data = await api(
          "/api/admin/examinations/" + this.exam.id + "/status",
          {
            method: "POST",
            body: JSON.stringify({ status: this.status }),
          }
        );

        this.exam = data.examination;
        this.status = this.exam.status;
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    async publish() {
      if (!this.exam || this.busy || this.exam.results_published) {
        return;
      }

      this.busy = true;

      try {
        const data = await api(
          "/api/admin/examinations/" + this.exam.id + "/publish",
          { method: "POST" }
        );

        if (
          !data.examination ||
          String(data.examination.id) !== String(this.exam.id) ||
          !data.examination.results_published
        ) {
          throw new Error(
            "Publication response was unexpected. Refresh the page to verify result status."
          );
        }

        // The server returns the authoritative published record.
        // Vue reacts to this update and locks the edit controls.
        this.exam = data.examination;
        this.status = this.exam.status;
        this.editingRubricId = null;
        this.examinerId = "";

        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    async refreshRubrics() {
      const data = await api(
        "/api/admin/examinations/" + this.exam.id + "/rubrics"
      );
      this.rubrics = data.rubrics;
    },
    async addRubric() {
      if (!this.exam || this.exam.results_published || this.busy) return;

      const criterion = this.rubric.criterion_name.trim();
      const maximum = Number(this.rubric.max_marks);

      if (!criterion || !Number.isInteger(maximum) || maximum < 1) {
        this.ok = false;
        this.message = "A criterion and positive integer marks are required.";
        return;
      }

      this.busy = true;
      try {
        await api(
          "/api/admin/examinations/" + this.exam.id + "/rubrics",
          {
            method: "POST",
            body: JSON.stringify({
              criterion_name: criterion,
              max_marks: maximum,
            }),
          }
        );
        await this.refreshRubrics();
        this.rubric = { criterion_name: "", max_marks: 10 };
        this.ok = true;
        this.message = "Rubric added.";
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    startRubricEdit(rubric) {
      if (!this.exam || this.exam.results_published || this.busy) return;

      this.editingRubricId = rubric.id;
      this.rubricEdit = {
        criterion_name: rubric.criterion_name,
        max_marks: Number(rubric.max_marks),
        weightage: Number(rubric.weightage ?? 1),
        description: rubric.description || "",
      };
      this.message = "";
    },
    cancelRubricEdit() {
      if (!this.busy) this.editingRubricId = null;
    },
    async saveRubricEdit() {
      if (
        !this.exam ||
        this.exam.results_published ||
        this.busy ||
        this.editingRubricId === null
      ) return;

      const criterion = this.rubricEdit.criterion_name.trim();
      const maximum = Number(this.rubricEdit.max_marks);
      const weightage = Number(this.rubricEdit.weightage);

      if (
        !criterion ||
        !Number.isInteger(maximum) ||
        maximum < 1 ||
        !Number.isFinite(weightage) ||
        weightage <= 0
      ) {
        this.ok = false;
        this.message = "Provide valid criterion, marks and weightage.";
        return;
      }

      this.busy = true;
      try {
        const data = await api(
          "/api/admin/rubrics/" + this.editingRubricId,
          {
            method: "PUT",
            body: JSON.stringify({
              criterion_name: criterion,
              max_marks: maximum,
              weightage,
              description: this.rubricEdit.description,
            }),
          }
        );

        await this.refreshRubrics();
        this.editingRubricId = null;
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },
    async deleteRubric(rubric) {
      if (!this.exam || this.exam.results_published || this.busy) return;

      const confirmation = window.prompt(
        "Delete rubric '" + rubric.criterion_name +
        "'? Type DELETE to confirm. " +
        "Existing evaluations may reference this rubric."
      );

      if (confirmation !== "DELETE") return;

      this.busy = true;
      try {
        const data = await api(
          "/api/admin/rubrics/" + rubric.id,
          { method: "DELETE" }
        );

        await this.refreshRubrics();

        if (this.editingRubricId === rubric.id) {
          this.editingRubricId = null;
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
    async removeAssignment(assignment) {
      if (
        !this.exam ||
        this.exam.results_published ||
        this.busy ||
        !assignment ||
        !this.assignments.some(item => item.id === assignment.id)
      ) return;

      const examinerName = assignment.examiner
        ? assignment.examiner.full_name
        : "Examiner #" + assignment.examiner_id;

      const confirmed = window.confirm(
        "Remove " + examinerName + " from examination " +
        this.exam.name + "? " +
        "Existing slots and student bookings will NOT be " +
        "automatically deleted or reassigned. " +
        "Review existing schedules before proceeding."
      );

      if (!confirmed) return;

      this.busy = true;

      try {
        const data = await api(
          "/api/admin/assignments/" + assignment.id,
          { method: "DELETE" }
        );

        const refreshed = await api(
          "/api/admin/examinations/" +
          this.exam.id + "/assignments"
        );

        this.assignments = refreshed.assignments;
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },

    async assign() {
      if (
        !this.exam ||
        this.busy ||
        this.exam.results_published ||
        !this.examinerId
      ) return;

      this.busy = true;

      try {
        await api(
          "/api/admin/examinations/" + this.exam.id + "/assignments",
          {
            method: "POST",
            body: JSON.stringify({
              examiner_id: Number(this.examinerId),
            }),
          }
        );

        await this.load();
        this.ok = true;
        this.message = "Examiner assigned.";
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
