/** Serve the validated output under a project subpath and exercise it in Chromium. */
import assert from "node:assert/strict";
import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import {extname} from "node:path";
import puppeteer from "puppeteer";

const base = "/lex-demolition-delay/";
const types = {
  ".html": "text/html; charset=utf-8", ".css": "text/css",
  ".jpg": "image/jpeg", ".png": "image/png", ".pdf": "application/pdf",
  ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
};
const server = createServer(async (request, response) => {
  const name = request.url.slice(base.length) || "index.html";
  if (request.url.startsWith(base) && /^(documents\/)?[\w-]+\.\w+$/.test(name)) {
    try {
      const file = await readFile("dist/" + name);
      response.writeHead(200, {"Content-Type": types[extname(name)]}).end(file);
      return;
    } catch {
      // Return the same 404 for all unavailable links.
    }
  }
  response.writeHead(404).end();
});

const sections = ["intro", "article", "motion", "summary", "flowcharts"];
const plain = text => text.replace(/\s+/g, " ").trim();
async function prose(name) {
  const source = await readFile("citizen-petition/" + name + ".md", "utf8");
  return plain(source.replace(/^(?:# |> ?)/gm, "").replaceAll("**", ""));
}

const browser = await puppeteer.launch({headless: "shell"});
try {
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const url = "http://127.0.0.1:" + server.address().port + base;
  const page = await browser.newPage();
  await page.setRequestInterception(true);
  page.on("request", request => request.url().startsWith(url) ? request.continue() : request.abort());
  for (const width of [390, 1280]) {
    await page.setViewport({width, height: 850});
    const response = await page.goto(url, {waitUntil: "load"});
    assert.equal(response.status(), 200);
    const result = await page.evaluate(() => ({
      fits: document.documentElement.scrollWidth <= innerWidth,
      sections: [...document.querySelectorAll("main > section")].map(el => el.id),
      toc: [...document.querySelectorAll("nav a")].map(el => el.hash.slice(1)),
      article: [...document.querySelectorAll("#article > h3, #article > p")].map(el => el.innerText).join(" "),
      motion: [...document.querySelectorAll("#motion > p, #motion > blockquote")].map(el => el.innerText).join(" "),
      headings: document.querySelectorAll("#summary h3").length,
      comparison: [...document.querySelectorAll("#flowcharts tr")].map(row =>
        [...row.cells].map(cell => cell.textContent)),
      downloads: [...document.querySelectorAll('main a[href^="documents/"]')]
        .filter(el => el.innerText.trim()).map(el => [el.closest("section").id, el.getAttribute("href")]),
      images: [...document.images].filter(img => img.complete && img.naturalWidth && img.alt).map(img => img.src),
      chartLinks: [...document.images].map(img => img.closest("a").href),
      urls: [...document.querySelectorAll("link, a")].filter(el => !el.hash).map(el => el.href),
    }));
    assert.ok(result.fits);
    assert.deepEqual(result.sections, sections);
    assert.deepEqual(result.toc, sections);
    assert.equal(plain(result.article), await prose("warrant-article"));
    assert.equal(plain(result.motion), await prose("motion"));
    assert.equal(result.headings, 3);
    const chart = await readFile("citizen-petition/flowchart.md", "utf8");
    const rows = chart.split("\n").filter(line => line.startsWith("| ") && !line.startsWith("| ---"))
      .map(line => line.split("|").slice(1, -1).map(cell => cell.trim()));
    assert.equal(rows.length, 4);
    assert.deepEqual(result.comparison, rows);
    assert.equal(result.images.length, 1);
    assert.deepEqual(result.chartLinks, [url + "documents/flowchart.pdf"]);
    assert.deepEqual(result.downloads, [
      ["article", "documents/article.pdf"],
      ...["motion", "redline", "amended-bylaw"].flatMap(slug =>
        ["pdf", "docx"].map(ext => ["motion", `documents/${slug}.${ext}`])),
      ["summary", "documents/summary.pdf"],
      ["flowcharts", "documents/flowchart.pdf"],
    ]);
    for (const id of [...sections, "contents"]) {
      await page.click('a[href="#' + id + '"]');
      await page.waitForFunction(target => location.hash === "#" + target &&
        document.getElementById(target).getBoundingClientRect().top < innerHeight, {}, id);
    }
    const paths = new Set([...result.urls, ...result.images, url + "index.html", url + "documents/article.docx"]);
    assert.equal(paths.size, 13);
    for (const href of paths) {
      assert.ok(href.startsWith(url));
      const name = href.slice(url.length);
      const file = await fetch(href);
      assert.equal(file.status, 200);
      assert.equal(file.headers.get("content-type"), types[extname(name)]);
      assert.deepEqual(Buffer.from(await file.arrayBuffer()), await readFile("dist/" + name));
    }
    if (process.argv[2]) {
      await page.screenshot({path: process.argv[2] + "/" + width + ".png", fullPage: true});
    }
    console.log("Checked 13 paths and page layout at " + width + "px.");
  }
} finally {
  server.close();
  await browser.close();
}
