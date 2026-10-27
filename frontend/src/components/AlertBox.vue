<template>
  <div v-if="text" class="alert" :class="'alert-' + type" role="alert">{{ text }}</div>
</template>

<script>
export default {
  props: {
    text: { type: String, default: "" },
    type: { type: String, default: "danger" },
  },
};
</script>
