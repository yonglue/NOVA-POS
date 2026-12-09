// E2E 共享 fixture：给浏览器注入一个已绑定的设备身份。
//
// 主 E2E 会反复 localStorage.clear() 再登录；设备身份如果也跟着被清掉，
// 每次都会注册成一台新的 PENDING 设备，所有收银/收款写请求就会 403
// DEVICE_NOT_BOUND。这里在每次文档加载时把 global-setup 绑定好的
// install_id / device_id 写回 localStorage，并让 clear() 保留这两个键。
import fs from 'node:fs'

import { test as base, expect } from '@playwright/test'

const deviceFile = process.env.PW_E2E_DEVICE_FILE
let device = null
if (deviceFile) {
  try {
    device = JSON.parse(fs.readFileSync(deviceFile, 'utf8'))
  } catch {
    // 独立套件（smoke/reportes）没有设备文件，保持原行为即可。
  }
}

export const test = base.extend({
  context: async ({ context }, use) => {
    if (device?.install_id && device?.device_id) {
      await context.addInitScript(
        ({ installId, deviceId }) => {
          const installKey = 'novapos_install_id'
          const deviceKey = 'novapos_device_id'
          try {
            localStorage.setItem(installKey, installId)
            localStorage.setItem(deviceKey, deviceId)
            const proto = Storage.prototype
            if (!proto.__e2eDeviceClearPatched) {
              const originalClear = proto.clear
              proto.clear = function () {
                originalClear.call(this)
                if (this === window.localStorage) {
                  this.setItem(installKey, installId)
                  this.setItem(deviceKey, deviceId)
                }
              }
              proto.__e2eDeviceClearPatched = true
            }
          } catch {
            // localStorage 不可用时交给应用自己的注册流程。
          }
        },
        { installId: device.install_id, deviceId: device.device_id },
      )
    }
    await use(context)
  },
})

export { expect }
