import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// 默认指向本地后端的 8000 端口。E2E 场景下后端起在 8011，
// 通过 PW_API_BASE 覆盖（e2e.yml 里已设置）。
const BACKEND = process.env.PW_API_BASE || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  
  preview: {
    host: true,
    proxy: {
      '/api': {
        target: BACKEND,
        changeOrigin: true,
        secure: false,
      },
      '/uploads': {
        target: BACKEND,
        changeOrigin: true,
        secure: false
      }
    }
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    https: false,
    proxy: {
      '/api': {
        target: BACKEND,
        changeOrigin: true,
        secure: false
      },
      '/uploads': {
        target: BACKEND,
        changeOrigin: true,
        secure: false
      }
    }
  },
  build: {
    chunkSizeWarningLimit: 1000,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('echarts') || id.includes('zrender')) return 'vendor-echarts'
            if (id.includes('vue') || id.includes('pinia')) return 'vendor-vue'
            // 只被懒加载子树（MobileLayout）引用的重依赖，不强制归入 vendor，
            // 由打包器按引用关系分到对应 chunk，避免首屏预加载。
            if (id.includes('@zxing') || id.includes('html-to-image')) return undefined
            return 'vendor'
          }
        }
      }
    }
  }
})
