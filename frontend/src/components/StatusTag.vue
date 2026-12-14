<script setup lang="ts">
import { labels, tones } from '../utils'
defineProps<{ status: string; label?: string }>()
</script>
<template><span class="status-tag" :class="tones[status] || 'info'"><i></i>{{ label || labels[status] || status }}</span></template>
