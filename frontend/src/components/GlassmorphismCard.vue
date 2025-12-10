<template>
  <div 
    class="glass-card"
    :class="[
      `glass-card--${variant}`,
      { 'glass-card--hoverable': hoverable },
      { 'glass-card--active': active }
    ]"
  >
    <!-- Header -->
    <div v-if="$slots.header || title" class="glass-card__header">
      <slot name="header">
        <div class="glass-card__title">
          <span v-if="icon" class="glass-card__icon">{{ icon }}</span>
          {{ title }}
        </div>
      </slot>
    </div>
    
    <!-- Content -->
    <div class="glass-card__content">
      <slot></slot>
    </div>
    
    <!-- Footer -->
    <div v-if="$slots.footer" class="glass-card__footer">
      <slot name="footer"></slot>
    </div>
  </div>
</template>

<script setup>
defineProps({
  title: {
    type: String,
    default: ''
  },
  icon: {
    type: String,
    default: ''
  },
  variant: {
    type: String,
    default: 'default', // 'default', 'primary', 'success', 'warning', 'danger', 'info'
    validator: (v) => ['default', 'primary', 'success', 'warning', 'danger', 'info'].includes(v)
  },
  hoverable: {
    type: Boolean,
    default: true
  },
  active: {
    type: Boolean,
    default: false
  }
})
</script>

<style scoped>
.glass-card {
  position: relative;
  border-radius: 16px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.3);
  box-shadow: 
    0 4px 6px -1px rgba(0, 0, 0, 0.05),
    0 2px 4px -2px rgba(0, 0, 0, 0.05),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
}

.glass-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, 
    transparent, 
    rgba(255, 255, 255, 0.8) 50%, 
    transparent
  );
}

/* Variants */
.glass-card--primary {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.1), rgba(139, 92, 246, 0.1));
  border-color: rgba(59, 130, 246, 0.2);
}

.glass-card--success {
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.1), rgba(16, 185, 129, 0.1));
  border-color: rgba(34, 197, 94, 0.2);
}

.glass-card--warning {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.1), rgba(249, 115, 22, 0.1));
  border-color: rgba(245, 158, 11, 0.2);
}

.glass-card--danger {
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.1), rgba(220, 38, 38, 0.1));
  border-color: rgba(239, 68, 68, 0.2);
}

.glass-card--info {
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.1), rgba(59, 130, 246, 0.1));
  border-color: rgba(6, 182, 212, 0.2);
}

/* Hoverable */
.glass-card--hoverable:hover {
  transform: translateY(-2px);
  box-shadow: 
    0 10px 15px -3px rgba(0, 0, 0, 0.08),
    0 4px 6px -4px rgba(0, 0, 0, 0.05),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
  border-color: rgba(255, 255, 255, 0.5);
}

.glass-card--primary.glass-card--hoverable:hover {
  border-color: rgba(59, 130, 246, 0.4);
  box-shadow: 
    0 10px 15px -3px rgba(59, 130, 246, 0.15),
    0 4px 6px -4px rgba(59, 130, 246, 0.1),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
}

.glass-card--success.glass-card--hoverable:hover {
  border-color: rgba(34, 197, 94, 0.4);
  box-shadow: 
    0 10px 15px -3px rgba(34, 197, 94, 0.15),
    0 4px 6px -4px rgba(34, 197, 94, 0.1),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
}

.glass-card--warning.glass-card--hoverable:hover {
  border-color: rgba(245, 158, 11, 0.4);
}

.glass-card--danger.glass-card--hoverable:hover {
  border-color: rgba(239, 68, 68, 0.4);
}

/* Active state */
.glass-card--active {
  border-color: rgba(59, 130, 246, 0.5);
  box-shadow: 
    0 0 0 3px rgba(59, 130, 246, 0.1),
    0 4px 6px -1px rgba(0, 0, 0, 0.05);
}

/* Header */
.glass-card__header {
  margin-bottom: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
}

.glass-card__title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.875rem;
  font-weight: 600;
  color: #374151;
  text-transform: uppercase;
  letter-spacing: 0.025em;
}

.glass-card__icon {
  font-size: 1.1em;
}

/* Content */
.glass-card__content {
  position: relative;
}

/* Footer */
.glass-card__footer {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(0, 0, 0, 0.05);
}
</style>
