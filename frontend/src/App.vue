<template>
  <div class="min-vh-100 bg-body-tertiary">
    <AppNavbar />
    <main class="container py-3 py-md-4">
      <router-view />
    </main>
  </div>
</template>

<script>
import AppNavbar from "./components/AppNavbar.vue";

export default {
  components: { AppNavbar },
};
</script>
