// Bundle attribution with the self-hosted webfonts and icons.
const { readFileSync, appendFileSync } = require("node:fs");
const names = [
  "@fontsource-variable/golos-text",
  "@fontsource-variable/playfair-display",
  "@fontsource-variable/noto-naskh-arabic",
  "lucide-react",
  "react",
  "react-dom",
];
for (const name of names) {
  const license = readFileSync("node_modules/" + name + "/LICENSE", "utf8");
  appendFileSync(
    "../ui.css",
    "\n/*! " + name + "\n" + license.replaceAll("*/", "* /") + " */\n",
  );
}
