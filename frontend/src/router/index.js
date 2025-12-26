// Client-side router defining available pages and navigation.
// We use history mode for clean URLs.

import { createRouter, createWebHistory } from 'vue-router'

// Lazy-loaded route components for better performance
const Info = () => import('../pages/Info.vue')
const Results = () => import('../pages/Results.vue')
const Tests = () => import('../pages/Tests.vue')
const InfoDetail = () => import('../pages/InfoDetail.vue')
const ReadabilityChat = () => import('../pages/ReadabilityChat.vue')
const EdgeCaseChat = () => import('../pages/EdgeCaseChat.vue')
const ToxicityChat = () => import('../pages/ToxicityChat.vue')

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/tests' }, // Redirect root to the Tests page
    { path: '/info', name: 'Info', component: Info, meta: { title: 'Info' } },
    { path: '/info/:id', name: 'InfoDetail', component: InfoDetail, meta: { title: 'Module Details' } },
    { path: '/results', name: 'Results', component: Results, meta: { title: 'Results' } },
    { path: '/tests', name: 'Tests', component: Tests, meta: { title: 'Tests' } },
    { path: '/readability-chat/:id', name: 'ReadabilityChat', component: ReadabilityChat, meta: { title: 'Readability Chat' } },
    { path: '/edge-case-chat/:id', name: 'EdgeCaseChat', component: EdgeCaseChat, meta: { title: 'Edge Case Chat' } },
    { path: '/toxicity-chat/:id', name: 'ToxicityChat', component: ToxicityChat, meta: { title: 'Toxicity Chat' } },
    { path: '/:pathMatch(.*)*', redirect: '/info' }, // Fallback for unknown paths
  ],
  scrollBehavior() {
    // Scroll to top on navigation for a clean page transition
    return { top: 0 }
  },
})

// Optional: Set document title based on route metadata
router.afterEach((to) => {
  if (to.meta?.title) {
    document.title = `AI Test Platform - ${to.meta.title}`
  }
})

export default router
