<template>
  <div 
    class="action-alert"
    :class="[
      `action-alert--${type}`,
      { 'action-alert--collapsible': collapsible },
      { 'action-alert--collapsed': isCollapsed }
    ]"
  >
    <div class="action-alert__header" @click="toggleCollapse">
      <!-- Icon -->
      <span class="action-alert__icon">{{ typeIcon }}</span>
      
      <!-- Title -->
      <div class="action-alert__title-section">
        <h4 class="action-alert__title">{{ title }}</h4>
        <span v-if="badge" class="action-alert__badge">{{ badge }}</span>
      </div>
      
      <!-- Collapse toggle -->
      <button v-if="collapsible" class="action-alert__toggle">
        <svg 
          class="action-alert__chevron" 
          :class="{ 'action-alert__chevron--rotated': !isCollapsed }"
          width="16" 
          height="16" 
          viewBox="0 0 16 16" 
          fill="none"
        >
          <path d="M4 6L8 10L12 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>
    </div>
    
    <!-- Content -->
    <div v-show="!isCollapsed" class="action-alert__content">
      <slot>
        <ul v-if="items.length" class="action-alert__list">
          <li v-for="(item, index) in items" :key="index" class="action-alert__item">
            <span class="action-alert__bullet">•</span>
            <span class="action-alert__item-text">{{ item }}</span>
          </li>
        </ul>
        <p v-else-if="message" class="action-alert__message">{{ message }}</p>
      </slot>
    </div>
    
    <!-- Actions -->
    <div v-if="$slots.actions && !isCollapsed" class="action-alert__actions">
      <slot name="actions"></slot>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  type: {
    type: String,
    default: 'info', // 'critical', 'success', 'warning', 'info'
    validator: (v) => ['critical', 'success', 'warning', 'info'].includes(v)
  },
  title: {
    type: String,
    required: true
  },
  message: {
    type: String,
    default: ''
  },
  items: {
    type: Array,
    default: () => []
  },
  badge: {
    type: [String, Number],
    default: null
  },
  collapsible: {
    type: Boolean,
    default: false
  },
  defaultCollapsed: {
    type: Boolean,
    default: false
  }
})

const isCollapsed = ref(props.defaultCollapsed)

const typeIcon = computed(() => {
  switch (props.type) {
    case 'critical': return '⚡'
    case 'success': return '✅'
    case 'warning': return '⚠️'
    case 'info': return '💡'
    default: return 'ℹ️'
  }
})

function toggleCollapse() {
  if (props.collapsible) {
    isCollapsed.value = !isCollapsed.value
  }
}
</script>

<style scoped>
.action-alert {
  border-radius: 12px;
  padding: 16px;
  transition: all 0.3s ease;
}

/* Type variants */
.action-alert--critical {
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.08), rgba(220, 38, 38, 0.05));
  border: 1px solid rgba(239, 68, 68, 0.2);
}

.action-alert--success {
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.08), rgba(16, 185, 129, 0.05));
  border: 1px solid rgba(34, 197, 94, 0.2);
}

.action-alert--warning {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.08), rgba(249, 115, 22, 0.05));
  border: 1px solid rgba(245, 158, 11, 0.2);
}

.action-alert--info {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.08), rgba(99, 102, 241, 0.05));
  border: 1px solid rgba(59, 130, 246, 0.2);
}

/* Header */
.action-alert__header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.action-alert--collapsible .action-alert__header {
  cursor: pointer;
}

.action-alert__icon {
  font-size: 1.25rem;
  flex-shrink: 0;
}

.action-alert__title-section {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
}

.action-alert__title {
  font-size: 0.9rem;
  font-weight: 600;
  margin: 0;
}

.action-alert--critical .action-alert__title { color: #dc2626; }
.action-alert--success .action-alert__title { color: #16a34a; }
.action-alert--warning .action-alert__title { color: #d97706; }
.action-alert--info .action-alert__title { color: #2563eb; }

.action-alert__badge {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 10px;
  text-transform: uppercase;
}

.action-alert--critical .action-alert__badge {
  background: rgba(239, 68, 68, 0.15);
  color: #dc2626;
}

.action-alert--success .action-alert__badge {
  background: rgba(34, 197, 94, 0.15);
  color: #16a34a;
}

.action-alert--warning .action-alert__badge {
  background: rgba(245, 158, 11, 0.15);
  color: #d97706;
}

.action-alert--info .action-alert__badge {
  background: rgba(59, 130, 246, 0.15);
  color: #2563eb;
}

/* Toggle */
.action-alert__toggle {
  background: none;
  border: none;
  padding: 4px;
  cursor: pointer;
  color: #9ca3af;
  transition: color 0.2s;
}

.action-alert__toggle:hover {
  color: #6b7280;
}

.action-alert__chevron {
  transition: transform 0.25s ease;
}

.action-alert__chevron--rotated {
  transform: rotate(180deg);
}

/* Content */
.action-alert__content {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(0, 0, 0, 0.05);
}

.action-alert__list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.action-alert__item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 0.85rem;
  color: #4b5563;
  padding: 4px 0;
}

.action-alert__bullet {
  color: #9ca3af;
  font-weight: bold;
}

.action-alert__message {
  font-size: 0.85rem;
  color: #4b5563;
  margin: 0;
  line-height: 1.5;
}

/* Actions */
.action-alert__actions {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(0, 0, 0, 0.05);
  display: flex;
  gap: 8px;
}
</style>
