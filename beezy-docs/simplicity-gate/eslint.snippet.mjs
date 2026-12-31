// Beezy simplicity gate: ESLint snippet for first-party TS packages.
// Merge into the package's eslint config. Requires @typescript-eslint
// v8 with type-aware rules enabled (parserOptions.project set).
export const beezySimplicityRules = {
  "@typescript-eslint/switch-exhaustiveness-check": [
    "error",
    { considerDefaultExhaustiveForUnions: true, requireDefaultForNonUnion: false }
  ],
  "@typescript-eslint/no-explicit-any": "error",
  "@typescript-eslint/no-non-null-assertion": "error",
  "@typescript-eslint/consistent-type-definitions": ["error", "type"],
  "@typescript-eslint/explicit-module-boundary-types": "error",
  "no-restricted-syntax": [
    "error",
    {
      selector: "TSEnumDeclaration",
      message:
        "Use a discriminated union of string literals, not a TS enum (AGENTS.md simplicity standard)."
    }
  ]
};
