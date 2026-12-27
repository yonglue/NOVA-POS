#!/usr/bin/env node
/**
 * 从后端 FastAPI 应用离线导出 OpenAPI schema，生成 src/api/schema.d.ts。
 *
 * 注意：后端在严格安全模式下会关闭 /docs、/redoc、/openapi.json（均返回 404），
 * 所以这里不通过 HTTP 抓取，而是直接 import app.main 里的 FastAPI 实例调用 app.openapi()。
 * 只读取路由与模型定义，不启动服务、不触发 lifespan，不会写库。
 *
 * 用法：npm run api:types
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = path.resolve(frontendDir, "..");
const outFile = path.join(frontendDir, "src/api/schema.d.ts");

function resolvePython() {
  const candidates = [
    process.env.PYTHON,
    path.join(repoRoot, ".venv/bin/python"),
    "python3",
  ].filter(Boolean);
  for (const candidate of candidates) {
    try {
      execFileSync(candidate, ["-c", "import fastapi"], { cwd: repoRoot, stdio: "ignore" });
      return candidate;
    } catch {
      // 试下一个候选解释器
    }
  }
  throw new Error(
    "找不到装有后端依赖的 Python 解释器。请先在仓库根目录建好 .venv 并安装 requirements.txt，或设置 PYTHON 环境变量。",
  );
}

const python = resolvePython();
const pyCode = [
  "import json",
  "from app.main import app",
  "schema = app.openapi()",
  "print(json.dumps(schema))",
].join("\n");

const stdout = execFileSync(python, ["-c", pyCode], {
  cwd: repoRoot,
  encoding: "utf8",
  maxBuffer: 64 * 1024 * 1024,
});
const jsonStart = stdout.indexOf('{"openapi"');
if (jsonStart === -1) {
  throw new Error(`后端导出结果不是预期的 OpenAPI JSON：\n${stdout.slice(0, 500)}`);
}

const tmpFile = path.join(os.tmpdir(), `nova-openapi-${process.pid}.json`);
fs.writeFileSync(tmpFile, stdout.slice(jsonStart));

try {
  const cli = path.join(frontendDir, "node_modules/openapi-typescript/bin/cli.js");
  // --default-non-nullable=false：后端 Pydantic 里「有默认值、可不传」的字段
  // 在 OpenAPI 里不在 required 中，但带 default。默认配置会把它们生成成必填；
  // 关掉这个选项才能得到与后端契约一致的可选字段（如 FiscalReprintPayload.doc_type）。
  execFileSync(process.execPath, [cli, tmpFile, "-o", outFile, "--default-non-nullable=false"], {
    cwd: frontendDir,
    stdio: "inherit",
  });
} finally {
  fs.rmSync(tmpFile, { force: true });
}

const schema = JSON.parse(stdout.slice(jsonStart));
console.log(
  `已生成 ${path.relative(frontendDir, outFile)}：${Object.keys(schema.paths || {}).length} 条路径，` +
    `${Object.keys(schema.components?.schemas || {}).length} 个模型。`,
);