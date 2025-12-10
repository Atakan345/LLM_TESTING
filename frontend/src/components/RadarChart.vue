<template>
  <div class="radar-chart-container" :style="{ height: height + 'px' }">
    <Radar v-if="chartData" :data="chartData" :options="chartOptions" />
    <div v-else class="radar-empty">
      <span>No data available</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import {
  Chart as ChartJS,
  RadialLinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend
} from 'chart.js'
import { Radar } from 'vue-chartjs'

// Register Chart.js components
ChartJS.register(RadialLinearScale, PointElement, LineElement, Filler, Tooltip, Legend)

const props = defineProps({
  labels: {
    type: Array,
    required: true
  },
  values: {
    type: Array,
    required: true
  },
  height: {
    type: Number,
    default: 300
  },
  maxValue: {
    type: Number,
    default: 100
  },
  backgroundColor: {
    type: String,
    default: 'rgba(59, 130, 246, 0.2)'
  },
  borderColor: {
    type: String,
    default: 'rgba(59, 130, 246, 0.8)'
  },
  pointBackgroundColor: {
    type: String,
    default: 'rgba(59, 130, 246, 1)'
  },
  showLegend: {
    type: Boolean,
    default: false
  },
  datasetLabel: {
    type: String,
    default: 'Test Scores'
  }
})

const chartData = computed(() => {
  if (!props.labels.length || !props.values.length) return null
  
  return {
    labels: props.labels,
    datasets: [
      {
        label: props.datasetLabel,
        data: props.values,
        fill: true,
        backgroundColor: props.backgroundColor,
        borderColor: props.borderColor,
        pointBackgroundColor: props.pointBackgroundColor,
        pointBorderColor: '#fff',
        pointHoverBackgroundColor: '#fff',
        pointHoverBorderColor: props.borderColor,
        pointRadius: 4,
        pointHoverRadius: 6,
        borderWidth: 2
      }
    ]
  }
})

const chartOptions = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      display: props.showLegend,
      position: 'bottom',
      labels: {
        font: {
          family: "'Inter', sans-serif",
          size: 12
        },
        color: '#6b7280'
      }
    },
    tooltip: {
      backgroundColor: 'rgba(17, 24, 39, 0.9)',
      titleFont: {
        family: "'Inter', sans-serif",
        size: 13,
        weight: '600'
      },
      bodyFont: {
        family: "'Inter', sans-serif",
        size: 12
      },
      padding: 12,
      cornerRadius: 8,
      callbacks: {
        label: (context) => {
          return `${context.dataset.label}: ${context.raw.toFixed(1)}%`
        }
      }
    }
  },
  scales: {
    r: {
      min: 0,
      max: props.maxValue,
      beginAtZero: true,
      ticks: {
        stepSize: 20,
        font: {
          size: 10
        },
        color: '#9ca3af',
        backdropColor: 'transparent'
      },
      pointLabels: {
        font: {
          family: "'Inter', sans-serif",
          size: 11,
          weight: '500'
        },
        color: '#374151',
        padding: 8
      },
      grid: {
        color: 'rgba(156, 163, 175, 0.2)',
        circular: true
      },
      angleLines: {
        color: 'rgba(156, 163, 175, 0.2)'
      }
    }
  },
  animation: {
    duration: 1000,
    easing: 'easeOutQuart'
  }
}))
</script>

<style scoped>
.radar-chart-container {
  width: 100%;
  position: relative;
}

.radar-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9ca3af;
  font-size: 0.875rem;
}
</style>
