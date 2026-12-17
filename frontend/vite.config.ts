import path from "path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const outDir = process.env.BUILD_OUT_DIR
  ? path.resolve(__dirname, process.env.BUILD_OUT_DIR)
  : path.resolve(__dirname, "../static/dist");

export default defineConfig({
  base: "/static/dist/",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  build: {
    outDir,
    emptyOutDir: true,
    rollupOptions: {
      input: {
        admin: path.resolve(__dirname, "src/entries/admin.tsx"),
        storefront: path.resolve(__dirname, "src/entries/storefront.tsx"),
      },
      output: {
        entryFileNames: "[name].js",
        chunkFileNames: "chunks/[name]-[hash].js",
        assetFileNames: (assetInfo) => {
          if (assetInfo.name && assetInfo.name.endsWith(".css")) {
            return "styles.css";
          }
          return "assets/[name]-[hash][extname]";
        },
      },
    },
  },
});
