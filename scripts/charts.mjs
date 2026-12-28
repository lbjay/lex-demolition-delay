/** Render one SVG per chart and use the same layout for print and screen. */
import {readFile, writeFile} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {renderMermaid} from "@mermaid-js/mermaid-cli";
import puppeteer from "puppeteer";

const folder = process.argv[2];
const font = await readFile("node_modules/@fontsource-variable/noto-sans/files/noto-sans-latin-wdth-normal.woff2");
const css = '@font-face{font-family:"Noto Sans ExtraCondensed";font-variation-settings:"wdth" 62.5;' +
  'src:url(data:font/woff2;base64,' + font.toString("base64") + ') format("woff2")}';
const cssFile = folder + "/font.css";
await writeFile(cssFile, css);
const browser = await puppeteer.launch({headless: "shell"});

async function render(name) {
  const source = JSON.parse(await readFile(folder + "/" + name + ".json", "utf8"));
  const {data} = await renderMermaid(browser, source.diagram, "svg", {
    viewport: {width: 1800, height: 1800, deviceScaleFactor: 1},
    customFontCSS: [{cssUrl: pathToFileURL(cssFile), allowParentDirectoryLevel: 0}],
    fontEmbed: false,
    mermaidConfig: {securityLevel: "strict", fontFamily: "Noto Sans ExtraCondensed"}
  });
  const page = await browser.newPage();
  await page.setOfflineMode(true);
  await page.setViewport({width: 816, height: 1056, deviceScaleFactor: 4});
  await page.setContent('<!doctype html><html lang="en"><head><meta charset="utf-8">' +
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; font-src data:">' +
    '<style>' + css + ' @page{size:letter;margin:0} body{margin:0;padding:32px;box-sizing:border-box;' +
    'height:1055px;display:flex;flex-direction:column;align-items:center;font:15px Arial,sans-serif}' +
    'h1{margin:0 0 10px;font-size:21px;text-align:center} main{flex:1;min-height:0;width:100%;' +
    'display:flex;align-items:center;justify-content:center;margin:12px 0} header{text-align:center} footer{font-size:12px}' +
    'table{width:100%;border-collapse:collapse;margin-bottom:8px;color:#173249;font:11.5px/1.25 Arial}' +
    'th,td{padding:5px 7px;text-align:left;vertical-align:top;border-bottom:1px solid #ccd8d9}' +
    'thead{background:#173249;color:white} tbody th{color:#12645c;width:14%}' +
    'td{width:32%} td:last-child{background:#edf8f5;width:21%}' +
    '.note{font-size:11px;margin:0 0 8px;width:100%;color:#173249}' +
    'svg{max-width:none!important}</style></head><body><h1></h1><header></header><main>' +
    new TextDecoder().decode(data) + '</main>' + source.comparison + '<footer></footer></body></html>');
  await page.evaluate(async ({title, subtitle, revision, diagram}) => {
    document.title = title;
    document.querySelector("h1").textContent = title;
    document.querySelector("header").textContent = subtitle || "";
    document.querySelector("footer").textContent = "Working draft · " + revision;
    const fonts = await document.fonts.load('17px "Noto Sans ExtraCondensed"');
    if (!fonts.length) throw new Error("Missing diagram font");
    const svg = document.querySelector("main svg");
    const box = svg.viewBox.baseVal;
    const area = svg.parentElement;
    const scale = Math.min(area.clientWidth / box.width, area.clientHeight / box.height);
    svg.style.width = box.width * scale + "px";
    svg.style.height = box.height * scale + "px";
    await document.fonts.ready;
    const normalize = text => text.replaceAll(/<[^>]+>|\s/g, "");
    const labels = [...svg.querySelectorAll(".nodeLabel, .edgeLabel")].map(el => normalize(el.textContent));
    for (const match of diagram.matchAll(/(?:\[+|\{\{)\(?"([^"]+)"|-->\|([^|]+)\|/g)) {
      if (!labels.includes(normalize(match[1] || match[2]))) throw new Error("Missing chart label");
    }
    for (const el of svg.querySelectorAll("foreignObject > div")) {
      if (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2)
        throw new Error("Clipped diagram label");
    }
  }, source);
  const svg = await page.$("main svg");
  await svg.screenshot({path: folder + "/" + name + ".png"});
  await page.pdf({path: folder + "/" + name + ".pdf", printBackground: true,
    preferCSSPageSize: true, tagged: true});
  await page.close();
}

try {
  for (const name of process.argv.slice(3)) await render(name);
} finally {
  await browser.close();
}
