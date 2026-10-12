"""Rebuild static/custom/css/console_tailwind.css by running the bundled Tailwind runtime in headless Chrome
over every class-like token in our templates, JS and Python (form widget classes)."""
import glob
import html
import os
import re
import shutil
import subprocess
import tempfile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

SOURCES = (
    "templates/**/*.html", "apps/base/templates/**/*.html", "apps/cms/templates/**/*.html",
    "static/custom/js/*.js", "apps/base/**/*.py", "apps/cms/**/*.py",
)
OUTPUT = "static/custom/css/console_tailwind.css"
HEADER = ("/* Console Access: precompiled Tailwind (replaces the in-browser runtime on the user/group lists and user/role forms).\n"
          "   Regenerate after adding new Tailwind classes:  python manage.py build_console_css */\n")
CHROME_PATHS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "chromium-browser",
)


class Command(BaseCommand):
    help = "Rebuild the precompiled Tailwind CSS used by the Console Access pages (needs Chrome or Edge)."

    def add_arguments(self, parser):
        parser.add_argument("--chrome", help="Path to a Chrome/Edge executable.")

    def handle(self, *args, **opts):
        base = str(settings.BASE_DIR)
        chrome = opts.get("chrome") or next((p for p in CHROME_PATHS if os.path.exists(p) or shutil.which(p)), None)
        if not chrome:
            raise CommandError("Chrome/Edge not found; pass --chrome PATH.")

        tokens = set()
        for pattern in SOURCES:
            for path in glob.glob(os.path.join(base, pattern), recursive=True):
                text = open(path, encoding="utf-8", errors="ignore").read()
                for t in re.split(r"[\s\"'`<>{}()=,;]+", text):
                    if 1 < len(t) < 120 and re.match(r"^[!\-]?[a-z0-9@\[][\w\-:/\.\[\]#%,!&>*~+]*$", t, re.I):
                        tokens.add(t)

        runtime = os.path.join(base, "static/vendor/tailwindcss/tailwindcss.js").replace("\\", "/")
        page = f"""<!doctype html><html><head><script src="file:///{runtime}"></script>
<style type="text/tailwindcss">@import "tailwindcss" important;</style></head><body>
<div class="{html.escape(' '.join(sorted(tokens)))}"></div>
<script>setTimeout(function () {{
  var css = [].slice.call(document.querySelectorAll('style')).filter(function (s) {{ return s.type !== 'text/tailwindcss'; }})
    .map(function (s) {{ return s.textContent; }}).join('\\n');
  var pre = document.createElement('pre'); pre.id = 'twout'; pre.textContent = css; document.body.appendChild(pre);
}}, 4000);</script></body></html>"""
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "build.html")
            open(src, "w", encoding="utf-8").write(page)
            dom = subprocess.run(
                [chrome, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--virtual-time-budget=10000",
                 "--dump-dom", "file:///" + src.replace("\\", "/")],
                capture_output=True, text=True, encoding="utf-8",
            ).stdout
        match = re.search(r'<pre id="twout">(.*?)</pre>', dom, re.S)
        css = html.unescape(match.group(1)) if match else ""
        if "tailwindcss" not in css:
            raise CommandError("Tailwind runtime produced no CSS; nothing written.")
        open(os.path.join(base, OUTPUT), "w", encoding="utf-8").write(HEADER + css)
        self.stdout.write(self.style.SUCCESS(f"Wrote {OUTPUT} ({len(css) // 1024} KB from {len(tokens)} tokens)."))
