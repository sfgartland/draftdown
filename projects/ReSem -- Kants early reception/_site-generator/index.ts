import { readdir, readFile, mkdir, writeFile } from "fs/promises";
import { join, relative, dirname, basename, extname } from "path";
import MarkdownIt from "markdown-it";
import matter from "gray-matter";

const PROJECT_ROOT = join(import.meta.dir, "..");
const OUTPUT_DIR = join(PROJECT_ROOT, "_site");
const IGNORED_DIRS = new Set([
  "_site", "_site-generator", ".claude", "node_modules", ".git", ".zk",
]);

const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true,
}).enable("table");

// --- Types ---

interface FileNode {
  name: string;
  path: string;
  type: "file" | "dir";
  children?: FileNode[];
  title?: string;
}

// --- File discovery ---

async function walkDir(dir: string): Promise<FileNode[]> {
  const entries = await readdir(dir, { withFileTypes: true });
  const nodes: FileNode[] = [];

  const sorted = entries.sort((a, b) => {
    if (a.isDirectory() && !b.isDirectory()) return -1;
    if (!a.isDirectory() && b.isDirectory()) return 1;
    return a.name.localeCompare(b.name);
  });

  for (const entry of sorted) {
    const fullPath = join(dir, entry.name);
    const relPath = relative(PROJECT_ROOT, fullPath);

    if (entry.isDirectory()) {
      if (IGNORED_DIRS.has(entry.name) || entry.name.startsWith(".")) continue;
      const children = await walkDir(fullPath);
      if (children.length > 0) {
        nodes.push({ name: entry.name, path: relPath, type: "dir", children });
      }
    } else {
      const ext = extname(entry.name).toLowerCase();
      if (ext === ".md") {
        const content = await readFile(fullPath, "utf-8");
        const { data } = matter(content);
        const title = data.title || basename(entry.name, ext);
        nodes.push({ name: entry.name, path: relPath, type: "file", title });
      }
    }
  }

  return nodes;
}

// --- HTML helpers ---

function slugify(relPath: string): string {
  return relPath.replace(/\.md$/, ".html").replace(/\s+/g, "-");
}

function escapeHtml(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function renderTree(nodes: FileNode[], currentHref: string, depth = 0): string {
  let html = "";
  for (const node of nodes) {
    if (node.type === "dir") {
      const isAncestor = currentHref.startsWith(node.path.replace(/\s+/g, "-") + "/");
      html += `
        <div>
          <details ${depth === 0 || isAncestor ? "open" : ""}>
            <summary class="cursor-pointer py-1.5 px-2 rounded hover:bg-slate-100 dark:hover:bg-slate-800 font-medium text-sm text-slate-700 dark:text-slate-300">
              <span class="ml-1">${escapeHtml(node.name)}/</span>
            </summary>
            <div class="ml-3 border-l border-slate-200 dark:border-slate-700 pl-2">
              ${renderTree(node.children || [], currentHref, depth + 1)}
            </div>
          </details>
        </div>`;
    } else {
      const href = slugify(node.path);
      const active = href === currentHref;
      html += `
        <a href="/${href}"
           class="block py-1.5 px-2 rounded text-sm truncate transition-colors
             ${active
               ? "bg-blue-100 dark:bg-blue-900/30 text-blue-800 dark:text-blue-200 font-medium"
               : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-slate-900 dark:hover:text-slate-200"}"
           title="${escapeHtml(node.title || node.name)}">
          ${escapeHtml(node.title || node.name)}
        </a>`;
    }
  }
  return html;
}

function renderFrontmatter(data: Record<string, unknown>): string {
  const parts: string[] = [];
  if (data.created) parts.push(`<span>Created: ${data.created}</span>`);
  if (data.updated) parts.push(`<span>Updated: ${data.updated}</span>`);
  if (data.tags && Array.isArray(data.tags) && data.tags.length > 0) {
    const tags = data.tags.map((t: string) =>
      `<span class="inline-block bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 rounded px-2 py-0.5 text-xs">${escapeHtml(String(t))}</span>`
    ).join(" ");
    parts.push(tags);
  }
  if (parts.length === 0) return "";
  return `<div class="flex flex-wrap items-center gap-3 text-sm text-slate-500 dark:text-slate-400 mb-6 pb-4 border-b border-slate-200 dark:border-slate-700 not-prose">${parts.join("")}</div>`;
}

function pageTemplate(
  title: string,
  bodyHtml: string,
  tree: FileNode[],
  currentHref: string,
  frontmatterHtml: string,
): string {
  const breadcrumbs = currentHref.split("/").filter(Boolean);
  const breadcrumbHtml = breadcrumbs.length > 0
    ? `<nav class="text-sm text-slate-500 dark:text-slate-400 mb-6 not-prose">
        <a href="/index.html" class="hover:text-blue-600 dark:hover:text-blue-400">Home</a>
        ${breadcrumbs.map((part, i) => {
          const isLast = i === breadcrumbs.length - 1;
          const label = part.replace(/\.html$/, "").replace(/-/g, " ");
          return `<span class="mx-1.5 text-slate-300 dark:text-slate-600">/</span><span class="${isLast ? "text-slate-700 dark:text-slate-200" : ""}">${label}</span>`;
        }).join("")}
      </nav>`
    : "";

  return `<!DOCTYPE html>
<html lang="en" class="h-full">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${escapeHtml(title)} — ReSem</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'media',
    }
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:ital,wght@0,400;0,600;1,400;1,600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    body { font-family: 'Inter', system-ui, sans-serif; }

    /* Prose typography */
    .prose {
      font-family: 'Source Serif 4', 'Georgia', serif;
      font-size: 1.1rem;
      line-height: 1.8;
      color: #334155;
    }
    .dark .prose { color: #cbd5e1; }

    .prose h1, .prose h2, .prose h3, .prose h4, .prose h5, .prose h6 {
      font-family: 'Inter', system-ui, sans-serif;
      font-weight: 600;
      color: #0f172a;
      margin-top: 2em;
      margin-bottom: 0.75em;
    }
    .dark .prose h1, .dark .prose h2, .dark .prose h3,
    .dark .prose h4, .dark .prose h5, .dark .prose h6 { color: #f1f5f9; }

    .prose h1 { font-size: 1.875rem; margin-top: 0; }
    .prose h2 { font-size: 1.5rem; padding-bottom: 0.3em; border-bottom: 1px solid #e2e8f0; }
    .dark .prose h2 { border-bottom-color: #334155; }
    .prose h3 { font-size: 1.25rem; }
    .prose h4 { font-size: 1.1rem; }

    .prose p { margin-bottom: 1.25em; }

    .prose a { color: #2563eb; text-decoration: underline; text-underline-offset: 2px; }
    .dark .prose a { color: #60a5fa; }
    .prose a:hover { color: #1d4ed8; }

    .prose strong { color: #0f172a; font-weight: 600; }
    .dark .prose strong { color: #f1f5f9; }

    .prose em { font-style: italic; }

    .prose blockquote {
      border-left: 3px solid #6366f1;
      padding: 0.5em 1em;
      margin: 1.5em 0;
      background: #f8fafc;
      border-radius: 0 0.375rem 0.375rem 0;
    }
    .dark .prose blockquote { background: #1e293b; border-left-color: #818cf8; }
    .prose blockquote p { margin-bottom: 0.5em; }
    .prose blockquote p:last-child { margin-bottom: 0; }

    /* Lists */
    .prose ul { list-style-type: disc; padding-left: 1.5em; margin: 1em 0; }
    .prose ol { list-style-type: decimal; padding-left: 1.5em; margin: 1em 0; }
    .prose li { margin-bottom: 0.4em; }
    .prose li > ul, .prose li > ol { margin: 0.3em 0; }

    /* Tables */
    .prose table {
      font-family: 'Inter', system-ui, sans-serif;
      font-size: 0.875rem;
      line-height: 1.5;
      width: 100%;
      border-collapse: collapse;
      margin: 1.5em 0;
    }
    .prose th {
      background: #f1f5f9;
      font-weight: 600;
      text-align: left;
      padding: 0.625rem 0.75rem;
      border: 1px solid #e2e8f0;
    }
    .dark .prose th { background: #1e293b; border-color: #334155; }
    .prose td {
      padding: 0.625rem 0.75rem;
      border: 1px solid #e2e8f0;
      vertical-align: top;
    }
    .dark .prose td { border-color: #334155; }
    .prose tr:nth-child(even) td { background: #f8fafc; }
    .dark .prose tr:nth-child(even) td { background: #0f172a; }

    /* Code */
    .prose code {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.85em;
      background: #f1f5f9;
      padding: 0.15em 0.35em;
      border-radius: 0.25rem;
    }
    .dark .prose code { background: #1e293b; }
    .prose pre {
      background: #1e293b;
      color: #e2e8f0;
      padding: 1em 1.25em;
      border-radius: 0.5rem;
      overflow-x: auto;
      margin: 1.5em 0;
    }
    .prose pre code { background: none; padding: 0; font-size: 0.85em; }

    /* HR */
    .prose hr { border: none; border-top: 1px solid #e2e8f0; margin: 2em 0; }
    .dark .prose hr { border-top-color: #334155; }

    /* Sidebar */
    details > summary { list-style: none; }
    details > summary::-webkit-details-marker { display: none; }
    details > summary::before {
      content: '\\25B8';
      display: inline-block;
      width: 1em;
      transition: transform 0.15s ease;
      font-size: 0.7em;
      vertical-align: middle;
    }
    details[open] > summary::before { transform: rotate(90deg); }

    .sidebar::-webkit-scrollbar { width: 4px; }
    .sidebar::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 2px; }
    .dark .sidebar::-webkit-scrollbar-thumb { background: #475569; }
  </style>
</head>
<body class="h-full bg-white dark:bg-slate-900">
  <div class="flex h-full">
    <!-- Sidebar -->
    <aside id="sidebar" class="sidebar hidden lg:block w-72 flex-shrink-0 border-r border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 sticky top-0 h-screen overflow-y-auto">
      <div class="p-4">
        <a href="/index.html" class="block text-base font-semibold text-slate-800 dark:text-slate-100 mb-1 px-2">ReSem</a>
        <p class="text-xs text-slate-500 dark:text-slate-500 px-2 mb-4">Kant's Early Reception</p>
        <div class="space-y-0.5">
          ${renderTree(tree, currentHref)}
        </div>
      </div>
    </aside>

    <!-- Main content -->
    <main class="flex-1 min-w-0">
      <div class="max-w-3xl mx-auto px-6 py-8 lg:px-12 lg:py-12">
        ${breadcrumbHtml}
        ${frontmatterHtml}
        <article class="prose">
          ${bodyHtml}
        </article>
      </div>
    </main>
  </div>

  <!-- Mobile sidebar toggle -->
  <button onclick="document.getElementById('sidebar').classList.toggle('hidden')"
    class="lg:hidden fixed bottom-4 right-4 z-50 bg-slate-800 dark:bg-slate-200 text-white dark:text-slate-800 p-3 rounded-full shadow-lg hover:scale-105 transition-transform">
    <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
      <path fill-rule="evenodd" d="M3 5a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zM3 10a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zM3 15a1 1 0 011-1h6a1 1 0 110 2H4a1 1 0 01-1-1z" clip-rule="evenodd"/>
    </svg>
  </button>
</body>
</html>`;
}

// --- Index page ---

function renderIndexContent(tree: FileNode[]): string {
  function renderList(nodes: FileNode[]): string {
    let list = "<ul>";
    for (const node of nodes) {
      if (node.type === "dir") {
        list += `<li><strong>${escapeHtml(node.name)}/</strong>${renderList(node.children || [])}</li>`;
      } else {
        const href = slugify(node.path);
        list += `<li><a href="/${href}">${escapeHtml(node.title || node.name)}</a></li>`;
      }
    }
    list += "</ul>";
    return list;
  }

  return `<h1>ReSem — Kant's Early Reception</h1>
<p>Project files and research materials.</p>
<hr>
${renderList(tree)}`;
}

// --- Build ---

async function build() {
  const start = performance.now();
  console.log("Scanning project folder...");
  const tree = await walkDir(PROJECT_ROOT);

  await mkdir(OUTPUT_DIR, { recursive: true });

  let pageCount = 0;
  async function processNodes(nodes: FileNode[]) {
    for (const node of nodes) {
      if (node.type === "dir") {
        await processNodes(node.children || []);
      } else {
        const srcPath = join(PROJECT_ROOT, node.path);
        const content = await readFile(srcPath, "utf-8");
        const { data, content: body } = matter(content);

        const title = data.title || node.title || basename(node.path, ".md");
        const htmlBody = md.render(body);
        const href = slugify(node.path);
        const outPath = join(OUTPUT_DIR, href);
        const fmHtml = renderFrontmatter(data as Record<string, unknown>);

        await mkdir(dirname(outPath), { recursive: true });
        await writeFile(outPath, pageTemplate(title, htmlBody, tree, href, fmHtml));
        pageCount++;
      }
    }
  }

  await processNodes(tree);

  // Index page
  const indexHtml = pageTemplate(
    "Home",
    renderIndexContent(tree),
    tree,
    "index.html",
    "",
  );
  await writeFile(join(OUTPUT_DIR, "index.html"), indexHtml);

  const elapsed = (performance.now() - start).toFixed(0);
  console.log(`Built ${pageCount} pages + index in ${elapsed}ms → _site/`);
  console.log(`Open: file://${join(OUTPUT_DIR, "index.html")}`);
}

build().catch(console.error);
