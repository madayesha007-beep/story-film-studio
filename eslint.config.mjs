import js from "@eslint/js";
import globals from "globals";

export default [
  { ignores: ["node_modules/**", "dist/**", "build/**", "ui/icons.js"] },
  js.configs.recommended,
  {
    files: ["ui/**/*.js"],
    languageOptions: { ecmaVersion: 2022, sourceType: "script", globals: { ...globals.browser, ICONS: "readonly" } },
    rules: { "no-unused-vars": ["error", { args: "none" }], eqeqeq: ["error", "smart"], "no-var": "error", "prefer-const": "error" },
  },
  { files: ["tools/**/*.mjs", "eslint.config.mjs"], languageOptions: { sourceType: "module", globals: globals.node } },
];
