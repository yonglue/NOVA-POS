import crypto from 'node:crypto'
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
// 仅桌面端使用或体积较大、适合运行期按需缓存（Stale-While-Revalidate）的资源，不进移动端首屏预缓存。
const SW_PRECACHE_EXCLUDE_SUBSTRINGS = [
  '/PrintTemplatesPanel-',
  '/PosView-',
  '/BackupView-',
  '/ProcurementCenterView-',
  '/MobileBarcodeScanner-',
  '/vendor-zxing-',
  '/PartsView-',
  '/ClientsView-',
  '/ContabilidadView-',
  '/ReportsView-',
  '/PayrollView-',
  '/CashRegisterView-',
  '/PosDailyFlowModal-',
  // 以下为已排除懒加载页面的专属子块（PosView / PrintTemplatesPanel / FiscalCashierView）。
  // 父块不预缓存时子块也不预取，统一走运行期按需缓存，避免安装时白下载。
  '/FiscalCashierView-',
  '/FiscalInvoiceView-',
  '/TemplateEditorModal-',
  '/WholesaleOrderView-',
  '/PosShiftModal-',
  '/PosHistoryModal-',
  '/PosReceivablesModal-',
  '/QuotationHistoryModal-',
  '/ShiftClosePanel-',
  '/ClientFormModal-',
]
const SW_PRECACHE_EXCLUDE_FILES = new Set([
  '/locales/phrasebook-en.json',
  '/locales/phrasebook-zh.json',
])

function shouldPrecacheAsset(assetUrl) {
  if (assetUrl.startsWith('/brand/windows/')) return false
  if (assetUrl.startsWith('/brand/novapos_splash_')) return false
  if (SW_PRECACHE_EXCLUDE_FILES.has(assetUrl)) return false
  if (SW_PRECACHE_EXCLUDE_SUBSTRINGS.some((token) => assetUrl.includes(token))) return false
  return true
}

function swAssetManifest() {
  let publicDir = ''
  let outDir = 'dist'
  let pkgVersion = '0.0.0'
  let assetsHash = ''
  const walkPublic = (dir, prefix = '') => {
    const files = []
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name
      if (entry.isDirectory()) {
        files.push(...walkPublic(path.join(dir, entry.name), rel))
      } else if (entry.isFile() && rel !== 'sw.js') {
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
      outDir = path.resolve(config.root, config.build.outDir)
      try {
        const pkg = JSON.parse(fs.readFileSync(path.join(config.root, 'package.json'), 'utf-8'))
        pkgVersion = pkg.version || pkgVersion
      } catch {
        // 忽略读取失败，保留默认版本号
      }
    },
    generateBundle(_options, bundle) {
      const files = Object.keys(bundle)
        .filter((fileName) => fileName.startsWith('assets/') && /\.(js|css|woff2?|ttf|png|jpe?g|svg|webp)$/.test(fileName))
        .map((fileName) => `/${fileName}`)
      if (publicDir && fs.existsSync(publicDir)) {
        files.push(...walkPublic(publicDir))
      }
      const uniqueFiles = [...new Set(files)].filter(shouldPrecacheAsset).sort()
      const manifestJson = JSON.stringify(uniqueFiles)
      assetsHash = crypto.createHash('sha256').update(manifestJson).digest('hex').slice(0, 8)
      this.emitFile({
        type: 'asset',
        fileName: 'sw-assets.json',
        source: manifestJson,
      })
    },
    closeBundle() {
      const swPath = path.join(outDir, 'sw.js')
      if (!assetsHash || !fs.existsSync(swPath)) return
      const swContent = fs.readFileSync(swPath, 'utf-8')
      const nextVersion = `v${pkgVersion}-${assetsHash}`
      const patched = swContent.replace(
        /const CACHE_VERSION = ['"][^'"]+['"];/,
        `const CACHE_VERSION = '${nextVersion}';`,
      )
      if (patched !== swContent) {
        fs.writeFileSync(swPath, patched, 'utf-8')
      }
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
            const mod = id.replace(/\\/g, '/')
            // 精确按包名匹配，避免 id.includes('vue') 把 lucide-vue-next 也塞进来。
            if (/\/node_modules\/(?:vue|@vue|pinia)\//.test(mod)) return 'vendor-vue'
            // 只被懒加载子树（MobileLayout）引用的重依赖，不强制归入 vendor，
            // 由打包器按引用关系分到对应 chunk，避免首屏预加载。
            if (mod.includes('/@zxing/')) return 'vendor-zxing'
            if (
              mod.includes('/html-to-image/') ||
              mod.includes('/jsbarcode/') ||
              mod.includes('/qrcode-generator/')
            ) return undefined
            return 'vendor'
          }
        }
      }
    }
  }
})
