import js from "@eslint/js";
import globals from "globals";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

const MENSAJE_DE_MONTOS = "Los montos viajan como texto: use formatoEsVe o leerCifra, nunca Number.";

export default tseslint.config(
  { ignores: ["dist", "node_modules"] },
  {
    files: ["src/**/*.{ts,tsx}"],
    extends: [js.configs.recommended, ...tseslint.configs.recommended, reactHooks.configs.flat.recommended],
    languageOptions: { ecmaVersion: 2023, globals: globals.browser },
    rules: {
      // Hallazgo 14 del recorrido (01-11-2026): estos componentes de Carbon traen textos por defecto en inglés; se usan
      // los de src/comun/carbonEs.tsx, que los dejan en español.
      "no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "@carbon/react",
              importNames: ["TabList", "Search", "InlineNotification", "InlineLoading", "PasswordInput", "Pagination", "TableHeader"],
              message: "Importe este componente de src/comun/carbonEs.tsx: allí lleva sus textos en español.",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["src/comun/carbonEs.tsx"],
    rules: { "no-restricted-imports": "off" },
  },
  {
    // «La interfaz no calcula montos»: en las carpetas y archivos de montos, y en los módulos de la frontera con la API que
    // los leen como texto, no se convierte una cifra. Se formatea con `formatoEsVe` o se lee con `leerCifra`. Esta lista
    // sustituye a las expresiones regulares que repetían 14 pruebas de componentes; `src/reglasDeLint.test.ts` la vigila.
    files: [
      "src/paginas/hoja/**/*.{ts,tsx}",
      "src/paginas/versiones/**/*.{ts,tsx}",
      "src/paginas/mercado/**/*.{ts,tsx}",
      "src/bienvenida/**/*.{ts,tsx}",
      "src/comun/CampoConBusqueda.tsx",
      "src/comun/logicaBusqueda.ts",
      "src/paginas/control/AntesYDespues.tsx",
      "src/api/mercado.ts",
      "src/api/librosAuditoria.ts",
    ],
    ignores: ["**/*.test.*"],
    rules: {
      "no-restricted-syntax": [
        "error",
        { selector: "CallExpression[callee.name=/^(Number|parseFloat|parseInt)$/]", message: MENSAJE_DE_MONTOS },
        {
          selector: "CallExpression[callee.object.name='Number'][callee.property.name=/^(parseFloat|parseInt)$/]",
          message: MENSAJE_DE_MONTOS,
        },
        { selector: "CallExpression[callee.property.name='toFixed']", message: MENSAJE_DE_MONTOS },
        { selector: "UnaryExpression[operator='+']", message: MENSAJE_DE_MONTOS },
      ],
    },
  },
  {
    files: ["scripts/**/*.mjs", "*.config.{js,ts}"],
    extends: [js.configs.recommended],
    languageOptions: { ecmaVersion: 2023, globals: globals.node },
  },
);
