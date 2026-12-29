// 统一维护已打开 DialogShell 的显示层级：后打开的弹窗总是压在先打开的弹窗之上。
// Reka Dialog 会 Teleport 到 body，组件树里的父子/兄弟关系不等于 DOM 顺序；
// 显式传入的 zIndex（如历史遗留的 230/260/300）继续作为该弹窗的最低层级保留。
import { shallowRef } from "vue";

const entries = shallowRef([]);
let nextToken = 0;

function normalize(list) {
  let top = 0;
  return list.map((entry) => {
    const z = top > 0 ? Math.max(entry.minZ, top + 2) : entry.minZ;
    top = z;
    return { ...entry, z };
  });
}

export function acquireModalLayer(minZIndex = 200) {
  const token = ++nextToken;
  const minZ = Number(minZIndex) || 200;
  entries.value = normalize([...entries.value, { token, minZ }]);
  return token;
}

export function releaseModalLayer(token) {
  if (token == null) return;
  const next = entries.value.filter((entry) => entry.token !== token);
  if (next.length !== entries.value.length) {
    entries.value = normalize(next);
  }
}

export function getModalLayerZ(token) {
  if (token == null) return 0;
  return entries.value.find((entry) => entry.token === token)?.z || 0;
}

export function resetModalStackForTests() {
  entries.value = [];
  nextToken = 0;
}
