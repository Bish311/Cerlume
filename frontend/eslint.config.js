import js from '@eslint/js'
import reactHooks from 'eslint-plugin-react-hooks'
import globals from 'globals'
import tseslint from 'typescript-eslint'

const NO_ENUM = {
  selector: 'TSEnumDeclaration',
  message: 'Use union string literals instead of enums.',
}
const NO_DEFAULT_EXPORT = {
  selector: 'ExportDefaultDeclaration',
  message: 'Use named exports.',
}
const NO_ARRAY_PIPELINES = {
  selector: 'CallExpression[callee.property.name=/^(filter|reduce|forEach)$/]',
  message: 'Use plain for loops.',
}

export default tseslint.config(
  { ignores: ['dist', 'src/api/schema.d.ts'] },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  reactHooks.configs.flat.recommended,
  {
    languageOptions: {
      globals: globals.browser,
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      'no-console': 'error',
      'no-warning-comments': [
        'error',
        { terms: ['todo', 'fixme', 'hack', 'xxx'], location: 'anywhere' },
      ],
      'max-lines': ['error', 150],
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/no-non-null-assertion': 'error',
      'no-restricted-syntax': ['error', NO_ENUM, NO_DEFAULT_EXPORT, NO_ARRAY_PIPELINES],
    },
  },
  {
    files: ['eslint.config.js', 'vite.config.ts'],
    rules: { 'no-restricted-syntax': ['error', NO_ENUM, NO_ARRAY_PIPELINES] },
  },
  {
    files: ['eslint.config.js'],
    extends: [tseslint.configs.disableTypeChecked],
  },
)
