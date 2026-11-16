<template>
  <div class="d-flex flex-column min-vh-100 bg-body-tertiary">
    <AppNavbar />
    <main
      class="container py-3 py-md-4"
      :class="{ 'flex-grow-1 d-flex flex-column justify-content-center': ['/login', '/admin'].includes($route.matched[0]?.path) }"
    >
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
