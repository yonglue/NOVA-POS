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
      "no-use-before-define": [
        "warn",
        {
          functions: false,
          classes: true,
          variables: true,
        },
      ],
      "no-unused-vars": [
        "warn",
        {
          args: "none",
          ignoreRestSiblings: true,
          caughtErrors: "none",
        },
      ],
      "vue/multi-word-component-names": "off",
      // 历史遗留架构债暂降级为 warn，避免为上线 ESLint 做大范围重构；真实运行时 bug 仍保持 error
      "vue/no-mutating-props": "warn",
      "vue/no-unused-vars": "warn",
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
