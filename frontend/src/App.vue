<template>
  <div>
    <AppNavbar />
    <main class="container py-4">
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
