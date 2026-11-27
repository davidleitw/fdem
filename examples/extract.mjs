// Node.js 18+ with a running fdem API.
// Usage: node examples/extract.mjs invoice.png
import { readFile } from "node:fs/promises";

const imagePath = process.argv[2];
if (!imagePath) {
  console.error("Usage: node examples/extract.mjs <invoice.png|invoice.jpg|invoice.webp>");
  process.exit(1);
}

const apiUrl = process.env.API_URL || "http://127.0.0.1:8000";
const url = `${apiUrl.replace(/\/$/, "")}/v1/extract`;
const invoice = JSON.parse(await readFile(new URL("./invoice.json", import.meta.url), "utf8"));
const image = (await readFile(imagePath)).toString("base64");

async function extract(request) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    throw new Error(`fdem returned HTTP ${response.status}: ${await response.text()}`);
  }
  return response.json();
}

// Expected text output:
// {"invoice_number":"INV-1042","company":"Acme Trading Ltd.","invoice_date":"2026-04-17","total_due":3480,"items":[
//   {"description":"Blue notebooks","amount":1200},{"description":"Thermal paper rolls","amount":2280}]}
console.log(JSON.stringify((await extract(invoice)).answers));

// A clear rendering of the sample invoice should produce the same answers.
console.log(JSON.stringify((await extract({ fields: invoice.fields, image })).answers));
