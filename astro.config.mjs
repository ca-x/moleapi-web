import { defineConfig } from "astro/config";
import tailwind from "@tailwindcss/vite";

export default defineConfig({
  site: "https://ca-x.github.io",
  base: "/moleapi-web/",
  vite: { plugins: [tailwind()] },
});
