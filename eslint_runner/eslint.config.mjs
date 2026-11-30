
import js from "@eslint/js";
import globals from "globals";
import tseslint from "typescript-eslint";

const typescriptConfigs = tseslint.configs.recommended.map((config) => ({
  ...config,
  files: ["**/*.ts", "**/*.tsx", "**/*.mts", "**/*.cts"],
  languageOptions: {
    ...config.languageOptions,
    globals: {
      ...globals.browser,
    },
  },
}));

export default [
  {
    ignores: ["node_modules/**", "dist/**", "build/**"],
  },

  {
    files: ["**/*.js", "**/*.jsx", "**/*.mjs", "**/*.cjs"],
    ...js.configs.recommended,
    languageOptions: {
      globals: globals.browser,
    },
  },

  ...typescriptConfigs,
];
