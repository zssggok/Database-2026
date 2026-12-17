import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from './stores/auth'
import { privateSite } from './api'
export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', component: () => import('./views/HomeView.vue'), meta: { title: '发现音乐' } },
    { path: '/now-playing', component: () => import('./views/NowPlayingView.vue'), meta: { title: '正在播放' } },
    { path: '/artists/:id(\\d+)', component: () => import('./views/CatalogDetailView.vue'), meta: { title: '歌手' } },
    { path: '/albums/:id(\\d+)', component: () => import('./views/CatalogDetailView.vue'), meta: { title: '专辑' } },
    {
      path: '/playlists',
      component: () => import('./views/PlaylistsView.vue'),
      meta: { title: '精选歌单' },
    },
    {
      path: '/playlists/:id(\\d+)',
      component: () => import('./views/PlaylistView.vue'),
      meta: { title: '歌单详情' },
    },
    {
      path: '/tracks/:id(\\d+)',
      component: () => import('./views/TrackView.vue'),
      meta: { title: '音乐详情' },
    },
    {
      path: '/me/tracks/:id(\\d+)',
      component: () => import('./views/TrackView.vue'),
      meta: { title: '我的音乐', auth: true },
    },
    {
      path: '/login',
      component: () => import('./views/AuthView.vue'),
      meta: { title: '登录拾音' },
    },
    {
      path: '/register',
      component: () => import('./views/AuthView.vue'),
      meta: { title: '注册拾音' },
    },
    {
      path: '/me',
      component: () => import('./views/ProfileView.vue'),
      meta: { title: '个人中心', auth: true },
    },
    {
      path: '/upload/:id(\\d+)?',
      component: () => import('./views/UploadView.vue'),
      meta: { title: '上传与编辑', auth: true },
    },
    { path: '/admin', redirect: '/admin/reviews' },
    {
      path: '/admin/:section(reviews|catalog|stats|users)',
      component: () => import('./views/AdminView.vue'),
      meta: { title: '管理后台', auth: true, admin: true },
    },
    {
      path: '/forbidden',
      component: () => import('./views/NotFoundView.vue'),
      meta: { title: '无访问权限' },
    },
    {
      path: '/:pathMatch(.*)*',
      component: () => import('./views/NotFoundView.vue'),
      meta: { title: '页面未找到' },
    },
  ],
})
router.beforeEach((to) => {
  const user = useAuthStore().user
  if (privateSite && to.path === '/register') return user ? '/' : '/login'
  if (!user && (to.meta.auth || (privateSite && to.path !== '/login'))) {
    return { path: '/login', query: { next: to.fullPath } }
  }
  if (to.meta.admin && user?.role !== 'admin') return '/forbidden'
})
router.afterEach((to) => {
  document.title = `${to.meta.title || '音乐分享与歌单管理'} · 拾音`
})
