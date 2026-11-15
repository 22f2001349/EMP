<template>
  <div class="container py-5" style="max-width: 560px">
    <h2>Set up your examiner account</h2>

    <p class="text-muted">
      Create your password using the invitation from your administrator. You can sign in after your administrator approves the account.
    </p>

    <div v-if="error" class="alert alert-danger" role="alert">
      {{ error }}
    </div>

    <div v-if="success" class="alert alert-success" role="status">
      {{ success }}
    </div>

    <form v-if="!completed && token" @submit.prevent="completeSetup">
      <div class="mb-3">
        <label for="examiner-password" class="form-label">
          New password
        </label>
        <input
          id="examiner-password"
          v-model="password"
          type="password"
          class="form-control"
          minlength="8"
          autocomplete="new-password"
          required
        />
      </div>

      <div class="mb-3">
        <label for="examiner-confirm" class="form-label">
          Confirm password
        </label>
        <input
          id="examiner-confirm"
          v-model="confirmation"
          type="password"
          class="form-control"
          minlength="8"
          autocomplete="new-password"
          required
        />
      </div>

      <button type="submit" class="btn btn-primary" :disabled="busy">
        {{ busy ? "Saving..." : "Set password" }}
      </button>
    </form>

    <div class="mt-4">
      <router-link to="/login">Go to login</router-link>
    </div>
  </div>
</template>

<script>
import { api } from "../../api";

export default {
  data() {
    return {
      token: "",
      password: "",
      confirmation: "",
      busy: false,
      completed: false,
      error: "",
      success: "",
    };
  },

  created() {
    const candidate = this.$route.query.token;

    if (
      typeof candidate !== "string" ||
      !candidate ||
      candidate.length > 4096
    ) {
      this.error = "Invalid or missing invitation link.";
      return;
    }

    this.token = candidate;

    // Clear the token from the visible URL.
    window.history.replaceState(
      window.history.state,
      "",
      this.$route.path
    );
  },

  methods: {
    async completeSetup() {
      this.error = "";

      if (this.password.length < 8) {
        this.error = "Use at least eight password characters.";
        return;
      }

      if (this.password !== this.confirmation) {
        this.error = "Passwords do not match.";
        return;
      }

      this.busy = true;

      try {
        const result = await api(
          "/api/auth/accept-examiner-invite",
          {
            method: "POST",
            body: JSON.stringify({
              token: this.token,
              password: this.password,
            }),
          }
        );

        this.completed = true;
        this.success = result.message || "Password saved. Awaiting administrator approval.";
        this.token = "";
        this.password = "";
        this.confirmation = "";
      } catch (error) {
        this.error = error.message;
      } finally {
        this.busy = false;
      }
    },
  },
};
</script>
