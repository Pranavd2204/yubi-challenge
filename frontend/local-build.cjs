const fs = require("fs");
const path = require("path");
const esbuild = require("esbuild");
const postcss = require("postcss");
const tailwindcss = require("tailwindcss");
const autoprefixer = require("autoprefixer");

async function build() {
  fs.mkdirSync(path.join(__dirname, "dist", "assets"), { recursive: true });

  // Bundle JS first (note: main.tsx imports ./index.css, so esbuild emits an uncompiled CSS file)
  esbuild.buildSync({
    entryPoints: ["src/main.tsx"],
    bundle: true,
    minify: true,
    format: "esm",
    jsx: "automatic",
    outfile: "dist/assets/index.js",
    define: {
      "import.meta.env": JSON.stringify({
        VITE_API_BASE_URL: "http://127.0.0.1:8000",
      }),
    },
  });

  // Compile Tailwind + Autoprefixer AFTER esbuild so compiled CSS is not overwritten
  const cssInput = fs.readFileSync(path.join(__dirname, "src", "index.css"), "utf8");
  const { default: tailwindConfig } = await import("./tailwind.config.js");
  tailwindConfig.content = [
    path.join(__dirname, "index.html"),
    path.join(__dirname, "src", "**", "*.{ts,tsx}"),
  ];
  const cssResult = await postcss([tailwindcss(tailwindConfig), autoprefixer()]).process(
    cssInput,
    {
      from: path.join(__dirname, "src", "index.css"),
      to: path.join(__dirname, "dist", "assets", "index.css"),
    }
  );
  fs.writeFileSync(
    path.join(__dirname, "dist", "assets", "index.css"),
    cssResult.css,
    "utf8"
  );

  const html = fs
    .readFileSync("index.html", "utf8")
    .replace("/src/main.tsx", "/assets/index.js")
    .replace("</head>", '  <link rel="stylesheet" href="/assets/index.css" />\n  </head>');

  fs.writeFileSync("dist/index.html", html, "utf8");
  console.log(
    "Built frontend/dist/ successfully. Disk CSS bytes:",
    fs.statSync(path.join(__dirname, "dist", "assets", "index.css")).size
  );
}

build().catch((err) => {
  console.error(err);
  process.exit(1);
});
