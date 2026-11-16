<template>
  <div>
    <h1 class="h2 mb-3">Bookings and slots</h1>
    <AlertBox :text="message" :type="ok ? 'success' : 'danger'" />
    <h2 id="admin-slots" class="h5">Slots</h2>
    <div class="table-responsive bg-white border rounded mb-4" tabindex="0" role="region" aria-labelledby="admin-slots">
      <table class="table table-sm align-middle mb-0">
        <thead class="table-light"><tr><th>ID</th><th>Exam</th><th>Examiner</th><th>Date</th><th>Seats</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>
          <tr v-for="s in slots" :key="s.id">
            <td>{{ s.id }}</td>
            <td>{{ s.examination ? s.examination.name : "" }}</td>
            <td>{{ s.examiner ? s.examiner.full_name : "" }}</td>
            <td>{{ s.display_date }} {{ s.display_start_time }} IST</td>
            <td>{{ s.available_seats }}/{{ s.max_capacity }}</td>
            <td>{{ s.status }}</td>
            <td>
              <button v-if="s.can_manage" class="btn btn-sm btn-outline-secondary me-2" type="button"
                :disabled="busy" @click="startSlotEdit(s)">Edit</button>
              <button v-if="s.can_manage && s.available_seats === s.max_capacity"
                class="btn btn-sm btn-outline-danger" type="button"
                :disabled="busy" @click="cancelSlot(s)">Cancel slot</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <form v-if="editingSlot" class="card card-body mb-4" @submit.prevent="saveSlot">
      <h6>Edit slot #{{ editingSlot.id }} ({{ editingSlot.timezone_name }})</h6>
      <fieldset :disabled="busy" class="row g-2">
        <label class="col-md-3">Date
          <input v-model="slotForm.slot_date" class="form-control" type="date" required />
        </label>
        <label class="col-md-3">Start time
          <input v-model="slotForm.start_time" class="form-control" type="time" required />
        </label>
        <label class="col-md-3">End time
          <input v-model="slotForm.end_time" class="form-control" type="time" required />
        </label>
        <label class="col-md-3">Capacity
          <input v-model.number="slotForm.max_capacity" class="form-control" type="number" min="1" required />
        </label>
        <label class="col-12">Meeting link
          <input v-model="slotForm.meeting_link" class="form-control" />
        </label>
        <div class="col-12">
          <button class="btn btn-primary me-2" type="submit">Save slot</button>
          <button class="btn btn-outline-secondary" type="button" @click="editingSlot = null">Discard</button>
        </div>
      </fieldset>
    </form>
    <h2 id="admin-bookings" class="h5">Bookings</h2>
    <div class="table-responsive bg-white border rounded mb-4" tabindex="0" role="region" aria-labelledby="admin-bookings">
      <table class="table table-sm align-middle mb-0">
        <thead class="table-light"><tr><th>ID</th><th>Student</th><th>Slot</th><th>Status</th><th>Reschedule</th><th>Reassign examiner</th></tr></thead>
        <tbody>
          <tr v-for="b in bookings" :key="b.id">
            <td>{{ b.id }}</td>
            <td>{{ b.student ? b.student.full_name : "" }}</td>
            <td>{{ b.slot_id }}</td>
            <td>{{ b.status }}</td>
            <td>
              <form class="input-group input-group-sm flex-nowrap" @submit.prevent="reschedule(b)">
                <input
                  v-model="targets[b.id]"
                  class="form-control"
                  placeholder="New slot ID"
                  aria-label="New slot ID"
                  :disabled="busy || b.status !== 'booked'"
                />
                <button
                  class="btn btn-outline-primary"
                  :disabled="busy || b.status !== 'booked'"
                >Move</button>
              </form>
            </td>
            <td>
              <form
                class="d-flex gap-1"
                @submit.prevent="reassign(b)"
              >
                <select
                  v-model.number="reassignTargets[b.id]"
                  class="form-select form-select-sm"
                  aria-label="Choose another examiner's available slot"
                  :disabled="busy || eligibleReassignmentSlots(b).length === 0"
                  required
                >
                  <option value="">Choose examiner and slot</option>
                  <option
                    v-for="s in eligibleReassignmentSlots(b)"
                    :key="s.id"
                    :value="s.id"
                  >
                    {{ s.examiner ? s.examiner.full_name : 'Examiner #' + s.examiner_id }}
                    | Slot #{{ s.id }}
                    | {{ s.display_date }} {{ s.display_start_time }} IST
                    | {{ s.available_seats }} seat(s)
                  </option>
                </select>
                <button
                  class="btn btn-sm btn-outline-primary"
                  :disabled="busy || eligibleReassignmentSlots(b).length === 0"
                >Reassign</button>
              </form>
              <small
                v-if="b.status === 'booked' && eligibleReassignmentSlots(b).length === 0"
                class="text-muted"
              >
                No eligible alternative examiner slot.
              </small>
            </td>
          </tr>
        </tbody>
      </table>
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
      slots: [],
      bookings: [],
      targets: {},
      reassignTargets: {},
      editingSlot: null,
      slotForm: {},
      busy: false,
      message: "",
      ok: false,
    };
  },
  async created() {
    await this.load();
  },
  methods: {
    async load() {
      this.slots = (await api("/api/admin/slots")).slots;
      this.bookings = (await api("/api/admin/bookings")).bookings;
    },

    startSlotEdit(slot) {
      this.editingSlot = slot;
      this.slotForm = {
        slot_date: slot.slot_date,
        start_time: slot.start_time,
        end_time: slot.end_time,
        max_capacity: slot.max_capacity,
        meeting_link: slot.meeting_link || "",
      };
    },

    async saveSlot() {
      if (!this.editingSlot || this.busy) return;
      await this.changeSlot(this.editingSlot.id, {
        method: "PUT",
        body: JSON.stringify(this.slotForm),
      });
    },

    async cancelSlot(slot) {
      if (this.busy || !window.confirm(`Cancel slot #${slot.id}? Its record will remain in the slot list.`)) return;
      await this.changeSlot(slot.id, { method: "DELETE" });
    },

    async changeSlot(id, request) {
      this.busy = true;
      this.message = "";
      try {
        const data = await api(`/api/admin/slots/${id}`, request);
        if (this.editingSlot?.id === id) this.editingSlot = null;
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

    eligibleReassignmentSlots(booking) {
      if (
        !booking ||
        booking.status !== "booked" ||
        !booking.slot ||
        !booking.slot.examination ||
        booking.slot.examination.results_published
      ) return [];

      return this.slots.filter((slot) =>
        slot.examination_id === booking.slot.examination_id &&
        slot.examiner_id !== booking.slot.examiner_id &&
        Number(slot.available_seats) > 0 &&
        (!slot.starts_at || Date.parse(slot.starts_at) > Date.now()) &&
        !["cancelled", "completed", "full"].includes(slot.status)
      );
    },

    async reschedule(booking) {
      if (this.busy || !booking || booking.status !== "booked") return;

      const slotId = Number(this.targets[booking.id]);

      if (!Number.isSafeInteger(slotId) || slotId < 1) {
        this.ok = false;
        this.message = "Enter a valid positive slot ID.";
        return;
      }

      this.busy = true;
      try {
        const data = await api(
          "/api/admin/bookings/" + booking.id + "/reschedule",
          {
            method: "POST",
            body: JSON.stringify({ slot_id: slotId }),
          }
        );

        await this.load();
        delete this.targets[booking.id];
        this.ok = true;
        this.message = data.message;
      } catch (error) {
        this.ok = false;
        this.message = error.message;
      } finally {
        this.busy = false;
      }
    },

    async reassign(booking) {
      if (this.busy || !booking || booking.status !== "booked") return;

      const selectedId = Number(
        this.reassignTargets[booking.id]
      );

      const target = this.eligibleReassignmentSlots(booking)
        .find((slot) => slot.id === selectedId);

      if (!target) {
        this.ok = false;
        this.message = "Select an available slot belonging to another examiner.";
        return;
      }

      const examinerName = target.examiner
        ? target.examiner.full_name
        : "examiner #" + target.examiner_id;

      const confirmed = window.confirm(
        "Reassign booking #" + booking.id +
        " to " + examinerName +
        " (slot #" + target.id + ")?" +
        " The student's booked slot will change."
      );

      if (!confirmed) return;

      this.busy = true;
      try {
        const data = await api(
          "/api/admin/bookings/" + booking.id + "/reassign",
          {
            method: "POST",
            body: JSON.stringify({ slot_id: selectedId }),
          }
        );

        await this.load();
        delete this.reassignTargets[booking.id];
        this.ok = true;
        this.message = data.message;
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
