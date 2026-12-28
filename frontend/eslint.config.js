import globals from "globals";
import pluginVue from "eslint-plugin-vue";

export default [
  {
    ignores: ["dist/**", "public/**", "node_modules/**", "coverage/**"],
  },
  ...pluginVue.configs["flat/essential"],
  {
    files: ["src/**/*.{js,mjs,vue}"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: {
        ...globals.browser,
        ...globals.es2024,
      },
    },
    rules: {
      "no-undef": "error",
      "no-dupe-keys": "error",
      "no-duplicate-case": "error",
      "no-unreachable": "error",
      "no-restricted-globals": [
        "error",
        {
          name: "history",
          message: "避免裸用全局 window.history；若需浏览器历史请显式写 window.history。",
        },
        {
          name: "event",
          message: "避免裸用全局 window.event；请使用显式事件参数。",
        },
        {
          name: "status",
          message: "避免裸用全局 window.status。",
        },
      ],
      // script setup 里闭包/模板延迟引用常跨函数，.vue 关闭该规则（见下方 override）。
      // .js 层已重排为“定义在前”，保持 error 防回退。
      "no-use-before-define": [
        "error",
        {
          functions: false,
          classes: true,
          variables: true,
        },
      ],
      "no-unused-vars": [
        "error",
        {
          args: "none",
          ignoreRestSiblings: true,
          caughtErrors: "none",
        },
      ],
      "vue/multi-word-component-names": "off",
      // 子组件不得改 prop：已在 2026-12 全部清完（40 处），规则升回 error 防回退
      "vue/no-mutating-props": "error",
      "vue/no-unused-vars": "error",
      // 防止模板继续引用已拆走/未传入的父组件变量或事件
      "vue/no-undef-properties": "error",
      // 禁止运行时字符串求值，避免 CSP 与注入风险
      "no-new-func": "error",
    },
  },
  {
    files: ["src/**/*.vue"],
    rules: {
      // 模板和事件回调里大量“函数 A 引用后文声明的函数 B”，属正常延迟引用；
      // TDZ 由 typecheck + 单测兜底。
      "no-use-before-define": "off",
    },
  },
  {
    files: ["src/**/*.test.js"],
    languageOptions: {
      globals: {
        ...globals.node,
        describe: "readonly",
        it: "readonly",
        test: "readonly",
        expect: "readonly",
        vi: "readonly",
        beforeEach: "readonly",
        afterEach: "readonly",
        beforeAll: "readonly",
        afterAll: "readonly",
      },
    },
  },
];
