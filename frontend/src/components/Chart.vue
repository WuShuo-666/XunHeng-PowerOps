<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, PieChart } from 'echarts/charts'
import { DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([LineChart, PieChart, DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent, CanvasRenderer])
const props = defineProps<{ option: any; height?: string }>()
const element = ref<HTMLDivElement>()
let chart: echarts.ECharts | undefined
let observer: ResizeObserver | undefined
onMounted(() => { chart = echarts.init(element.value!); chart.setOption(props.option); observer = new ResizeObserver(() => chart?.resize()); observer.observe(element.value!) })
watch(() => props.option, option => chart?.setOption(option, true), { deep: true })
onUnmounted(() => { observer?.disconnect(); chart?.dispose() })
</script>
<template><div ref="element" :style="{ height: height || '300px', width: '100%' }" role="img" :aria-label="option.title?.text || '数据图表'"></div></template>
