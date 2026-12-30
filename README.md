# Lexington demolition delay petition

The working draft for Lexington’s 2027 Annual Town Meeting uses Markdown in `citizen-petition/`. The proposed motion and its explanatory summary are separately authored. Both full versions of Chapter 19 are generated from the numbered motion and the verified reference text.

## Preview the layout while editing

After the one-time setup below, run `./preview` from the repository root and open [http://127.0.0.1:8002/](http://127.0.0.1:8002/). Use `./preview --port 8001` if that port is busy. Stop with Ctrl+C.

Save changes to `assets/style.css`, either HTML template, the article, motion, summary or revision dates. The browser reloads automatically. Restart the preview after editing Python code.

The first run builds `dist/` if it is missing. After that, the preview renders the page in memory and reuses the last build’s charts and downloads. Run `.venv/bin/python -IB scripts/build.py` to refresh those files. Only the local preview includes the reload script. Run the full checks below before committing or publishing.

## Regenerate one item locally

After the one-time setup below, run these commands from the repository root. For requests such as “regenerate the redline” or “regenerate the flowchart,” run only the matching command and link the local files it prints.

| Command | Files in `citizen-petition/preview/` |
| --- | --- |
| `./regenerate redline` | `redline.pdf`, `redline.docx` |
| `./regenerate flowchart` | `flowchart.pdf`, `flowchart.jpg` (proposed process) |
| `./regenerate amended-bylaw` | `amended-bylaw.pdf`, `amended-bylaw.docx` |
| `./regenerate motion` | `motion.pdf`, `motion.docx` |
| `./regenerate article` | `article.pdf`, `article.docx` |
| `./regenerate summary` | `summary.pdf` |

To keep multiple versions, append a tag to any item name. For example, “regenerate the redline as v3” runs `./regenerate redline-v3` and writes `redline-v3.pdf` and `redline-v3.docx`. Tags can contain letters, digits, periods, underscores and hyphens. The tag changes only the filenames. Reusing a tag replaces that version and leaves other versions and untagged files intact.

The command uses the saved working files, including uncommitted edits. It uses the same renderers and document checks as the site build. Only chart previews start Chrome. Reopen or reload the same file after each successful run. If rendering or validation fails, the previous preview remains in place.

Open the `preview/` folder in the `citizen-petition/` Obsidian vault to review the files. Git ignores both `citizen-petition/preview/` and the private workspace at `citizen-petition/supporting-docs/`. Each item reflects its own last successful run. Regenerating one item leaves the other previews and `dist/` untouched. Run the full checks below before committing or publishing.

## One-time setup

Use Python 3.12, Node.js 24.11.1 and Poppler utilities (`poppler-utils` on Fedora and Ubuntu). The pinned browser needs its normal Linux runtime libraries and sandbox. Run these commands from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
export PUPPETEER_CACHE_DIR="$PWD/node_modules/.cache/puppeteer"
node_modules/.bin/puppeteer browsers install chrome-headless-shell
```

## Build and check the full site

```sh
source .venv/bin/activate
export PUPPETEER_CACHE_DIR="$PWD/node_modules/.cache/puppeteer"
python -IB -m unittest discover -s tests -v
python -IB tests/render_trial.py "$(mktemp -d)/trial"
python -IB scripts/build.py
node tests/site.mjs
```

Each document links to its PDF. The motion also links to its Word file and both versions of Chapter 19 in PDF and Word. The chart image opens its PDF. The build keeps `documents/article.docx` available for existing links.

Open `dist/index.html` locally. The browser test serves only the preview on loopback and checks all 13 paths at phone and desktop widths. To save screenshots, pass an existing directory outside the site as the argument to `node tests/site.mjs`.

The build validates a temporary tree before updating `dist/`. For an independent preview, pass `--output` with a new directory name. The local preview and CI use the same public inputs. Keep generated files out of commits.

## Update a draft

- Edit only the approved source. Keep the motion link-free. Verify that the redline strikes through deletions and underlines additions, without color or highlighting. Check that both readings reconstruct correctly. The motion and redline PDFs and Word documents end with the bold revision date in parentheses, e.g. **(1/3/2027)**.
- The build applies each numbered instruction to the verified Chapter 19 text. Replacement prose, quoted strike and insert text, sub-steps and subsection letters come from the motion, so they can be edited, added or removed freely. Reletter sub-steps (a., b., …) and subsections (**A.**, **B.**, …) to stay consecutive. Each instruction heading must be listed in `REVIEWED` in `scripts/chapter.py`. Adding a heading or pointing one at a different provision needs a check of how it applies, plus an entry there. A failed build names the instruction and the text it could not apply.
- After editing a public source in `citizen-petition/`, check each affected provision in [`docs/cross-references.md`](docs/cross-references.md) and update the table when the motion's provisions change.
- Keep the article title and paragraphs in `warrant-article.md`. The homepage uses the article and motion directly, along with the title, introduction and three numbered sections from the summary. Update the appropriate date in `citizen-petition/revisions.json` for a new revision. Keep unresolved choices visible.
- The chart file `flowchart.md` contains a title, an optional subtitle, one Mermaid block and a three-column, three-row Markdown comparison table. It may end with a one-paragraph source note. Match the numbered rows to the highlighted decisions. The page and one-page PDF share the table and note, and the JPG shows the diagram alone. Check for clipped labels and misplaced arrows.
- Review the chart image, six PDFs and four Word files alongside the page. Keep existing paths stable.

## Verify the bylaw reference

[Chapter 19 in the Town Code](https://ecode360.com/10420961) is the source of the ordered provisions in `references/chapter-19.json`. The date in `references/source.json` records the download. Check the applicable edition before changing the baseline.

For an update, review the full original PDF, provision labels, history and transcription. Record the source URL, download date and SHA-256 hashes of the PDF and transcription in `references/source.json`. Verify the pair locally before committing either file.

```sh
python -IB scripts/check_reference.py /path/to/official-chapter-19.pdf
```

The comparison starts at the history note, omits page headers, footers and editor’s notes, normalizes quotes and spacing, and removes two footnote markers from article numbers. Review these assumptions when the edition changes. The normal build checks the transcription digest offline.

## Review and publication

All commits, branch previews and workflow logs must be suitable for public access. Review the full outgoing history before pushing. Pull requests build a downloadable site artifact. Their job summary lists the changed sources and generated files and shows text changes in each changed PDF compared with the base branch. It warns when content changes without a new date in `citizen-petition/revisions.json`. To build a branch without a pull request, run the workflow manually from the Actions tab. Only a successful push to `main` can deploy its own validated site to GitHub Pages. Configure Pages to use GitHub Actions and restrict the `github-pages` environment to `main` before cutover. Obtain authorization before pushing or merging. After deployment verify the revision and downloads signed out against the file hashes in the build summary.
