<template>
  <span class="animated-counter" :style="{ color: color }">
    <span class="counter-value">{{ formattedValue }}</span>
    <span v-if="suffix" class="counter-suffix">{{ suffix }}</span>
  </span>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'

const props = defineProps({
  value: {
    type: Number,
    required: true
  },
  duration: {
    type: Number,
    default: 1500
  },
  decimals: {
    type: Number,
    default: 0
  },
  suffix: {
    type: String,
    default: ''
  },
  prefix: {
    type: String,
    default: ''
  },
  color: {
    type: String,
    default: 'inherit'
  },
  separator: {
    type: String,
    default: ','
  },
  startOnMount: {
    type: Boolean,
    default: true
  }
})

const animatedValue = ref(0)

const formattedValue = computed(() => {
  const val = animatedValue.value.toFixed(props.decimals)
  
  // Add thousands separator
  if (props.separator) {
    const parts = val.split('.')
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, props.separator)
    return props.prefix + parts.join('.')
  }
  
  return props.prefix + val
})

function easeOutExpo(t) {
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t)
}

function animateValue(from, to, duration) {
  const startTime = performance.now()
  const diff = to - from
  
  function update(currentTime) {
    const elapsed = currentTime - startTime
    const progress = Math.min(elapsed / duration, 1)
    const eased = easeOutExpo(progress)
    
    animatedValue.value = from + diff * eased
    
    if (progress < 1) {
      requestAnimationFrame(update)
    } else {
      animatedValue.value = to // Ensure exact final value
    }
  }
  
  requestAnimationFrame(update)
}

watch(() => props.value, (newVal, oldVal) => {
  animateValue(oldVal || 0, newVal, props.duration)
})

onMounted(() => {
  if (props.startOnMount) {
    setTimeout(() => {
      animateValue(0, props.value, props.duration)
    }, 100)
  } else {
    animatedValue.value = props.value
  }
})
</script>

<style scoped>
.animated-counter {
  display: inline-flex;
  align-items: baseline;
  font-variant-numeric: tabular-nums;
}

.counter-value {
  font-weight: 700;
}

.counter-suffix {
  font-weight: 600;
  margin-left: 1px;
}
</style>
