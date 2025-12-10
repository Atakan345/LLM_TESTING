<template>
  <div class="radial-progress-container" :style="{ width: size + 'px', height: size + 'px' }">
    <svg :width="size" :height="size" class="radial-progress-svg">
      <!-- Background circle -->
      <circle
        :cx="center"
        :cy="center"
        :r="radius"
        fill="none"
        :stroke="backgroundColor"
        :stroke-width="strokeWidth"
        class="radial-bg"
      />
      <!-- Progress circle -->
      <circle
        :cx="center"
        :cy="center"
        :r="radius"
        fill="none"
        :stroke="currentColor"
        :stroke-width="strokeWidth"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="dashOffset"
        stroke-linecap="round"
        class="radial-progress"
        :style="{ transition: `stroke-dashoffset ${animationDuration}ms ease-out, stroke 300ms ease` }"
      />
      <!-- Glow effect -->
      <circle
        :cx="center"
        :cy="center"
        :r="radius"
        fill="none"
        :stroke="currentColor"
        :stroke-width="strokeWidth + 4"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="dashOffset"
        stroke-linecap="round"
        class="radial-glow"
        :style="{ 
          transition: `stroke-dashoffset ${animationDuration}ms ease-out`,
          opacity: 0.3,
          filter: 'blur(4px)'
        }"
      />
    </svg>
    <!-- Center content -->
    <div class="radial-content">
      <div class="radial-value" :style="{ color: currentColor, fontSize: valueFontSize + 'px' }">
        {{ displayValue }}{{ suffix }}
      </div>
      <div v-if="label" class="radial-label">{{ label }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'

const props = defineProps({
  value: {
    type: Number,
    default: 0
  },
  maxValue: {
    type: Number,
    default: 100
  },
  size: {
    type: Number,
    default: 120
  },
  strokeWidth: {
    type: Number,
    default: 10
  },
  backgroundColor: {
    type: String,
    default: 'rgba(229, 231, 235, 0.5)'
  },
  label: {
    type: String,
    default: ''
  },
  suffix: {
    type: String,
    default: '%'
  },
  animationDuration: {
    type: Number,
    default: 1500
  },
  colorMode: {
    type: String,
    default: 'gradient' // 'gradient', 'single', 'custom'
  },
  customColor: {
    type: String,
    default: '#3b82f6'
  }
})

const animatedValue = ref(0)
const center = computed(() => props.size / 2)
const radius = computed(() => (props.size - props.strokeWidth) / 2 - 4)
const circumference = computed(() => 2 * Math.PI * radius.value)
const valueFontSize = computed(() => Math.max(props.size / 5, 14))

const displayValue = computed(() => {
  return Math.round(animatedValue.value)
})

const dashOffset = computed(() => {
  const progress = animatedValue.value / props.maxValue
  return circumference.value * (1 - progress)
})

const currentColor = computed(() => {
  if (props.colorMode === 'custom') {
    return props.customColor
  }
  if (props.colorMode === 'single') {
    return props.customColor
  }
  // Gradient mode - color based on value
  const value = animatedValue.value
  if (value >= 85) return '#22c55e' // green
  if (value >= 70) return '#84cc16' // lime
  if (value >= 55) return '#eab308' // yellow
  if (value >= 40) return '#f97316' // orange
  return '#ef4444' // red
})

function animateValue(from, to, duration) {
  const startTime = performance.now()
  const diff = to - from
  
  function update(currentTime) {
    const elapsed = currentTime - startTime
    const progress = Math.min(elapsed / duration, 1)
    
    // Easing function (ease-out-cubic)
    const eased = 1 - Math.pow(1 - progress, 3)
    animatedValue.value = from + diff * eased
    
    if (progress < 1) {
      requestAnimationFrame(update)
    }
  }
  
  requestAnimationFrame(update)
}

watch(() => props.value, (newVal, oldVal) => {
  animateValue(oldVal || 0, newVal, props.animationDuration)
}, { immediate: false })

onMounted(() => {
  // Start animation from 0
  setTimeout(() => {
    animateValue(0, props.value, props.animationDuration)
  }, 100)
})
</script>

<style scoped>
.radial-progress-container {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.radial-progress-svg {
  transform: rotate(-90deg);
  position: absolute;
  top: 0;
  left: 0;
}

.radial-bg {
  opacity: 0.5;
}

.radial-content {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
}

.radial-value {
  font-weight: 700;
  line-height: 1;
}

.radial-label {
  font-size: 0.65em;
  color: #6b7280;
  margin-top: 2px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
</style>
