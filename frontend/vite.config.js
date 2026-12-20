import fs from 'node:fs'
import path from 'node:path'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// 默认指向本地后端的 8000 端口。E2E 场景下后端起在 8011，
// 通过 PW_API_BASE 覆盖（e2e.yml 里已设置）。
const BACKEND = process.env.PW_API_BASE || 'http://127.0.0.1:8000'

// 生成构建资源清单，供 Service Worker 安装时预缓存全部 JS/CSS/字体/图片。
// 只预缓存首页 HTML 不够：断网刷新会拿到 index.html，但引用的带 hash 的 JS/CSS
// 不在缓存里，页面只能显示空白壳。
function swAssetManifest() {
  let publicDir = ''
  const walkPublic = (dir, prefix = '') => {
    const files = []
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name
      if (entry.isDirectory()) {
        files.push(...walkPublic(path.join(dir, entry.name), rel))
      } else if (entry.isFile() && rel !== 'sw.js') {
        // 词库 phrasebook-*.json、品牌 SVG、PWA 图标都在 public 下，
        // 首屏在 SW 接管前就会请求它们，必须一并预缓存。
        files.push(`/${rel}`)
      }
    }
    return files
  }
  return {
    name: 'sw-asset-manifest',
    apply: 'build',
    configResolved(config) {
      publicDir = config.publicDir
    },
    generateBundle(_options, bundle) {
      const files = Object.keys(bundle)
        .filter((fileName) => fileName.startsWith('assets/') && /\.(js|css|woff2?|ttf|png|jpe?g|svg|webp)$/.test(fileName))
        .map((fileName) => `/${fileName}`)
      if (publicDir && fs.existsSync(publicDir)) {
        files.push(...walkPublic(publicDir))
      }
      const uniqueFiles = [...new Set(files)].sort()
      this.emitFile({
        type: 'asset',
        fileName: 'sw-assets.json',
        source: JSON.stringify(uniqueFiles),
      })
    },
  }
}

export default defineConfig({
  plugins: [vue(), swAssetManifest()],
  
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
