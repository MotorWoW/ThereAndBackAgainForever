# Releasing

How a version gets to GitHub (the desktop map for Linux and Windows, and the addon) and to CurseForge
(the addon). After the one-time setup below, a release is: bump the version, write its changelog,
push a tag.

## One-time setup

### 1. The GitHub repository

1. On GitHub, **New repository**: `MotorWoW/ThereAndBackAgainForever`, **public**, *without* a README,
   license or .gitignore (they're here already).
   - Description: *A desktop map for WoW Forever (Linux and Windows): what you've explored, what's
     left, and the quickest way round it.*
   - Topics: `world-of-warcraft`, `wow-forever`, `wow-addon`, `map`, `quickshell`, `niri`, `linux`, `windows`.
2. Push this folder:

   ```sh
   cd ThereAndBackAgainForever
   git init -b main
   git add .
   git commit -m "There and Back Again Forever 1.9.0"
   git remote add origin https://github.com/MotorWoW/ThereAndBackAgainForever.git
   git push -u origin main
   ```

3. **Settings → General**: tick **Issues** and **Wikis**. Under *Social preview*, upload
   `docs/images/social-preview.png`.
4. **Actions** should run the tests on that first push (the *Tests* workflow). It takes about 15
   minutes; its screenshots are attached to the run.

### 2. The wiki

GitHub only makes a wiki's repository once it has a page, so:

1. Open the repo's **Wiki** tab, **Create the first page**, and save it as it is.
2. Then replace it with the pages from `wiki/`:

   ```sh
   git clone https://github.com/MotorWoW/ThereAndBackAgainForever.wiki.git
   cp ThereAndBackAgainForever/wiki/*.md ThereAndBackAgainForever.wiki/
   cd ThereAndBackAgainForever.wiki
   git add . && git commit -m "The wiki" && git push
   ```

   Edit `wiki/` in the main repository and copy it across again whenever it changes.

### 3. The CurseForge project (the addon)

1. On [CurseForge's author site](https://authors.curseforge.com), **Create Project** → *World of
   Warcraft* → **Addon**.
2. Fill it in from `docs/curseforge/`:
   - **Name**: There and Back Again Forever
   - **Summary**: `summary.txt`
   - **Description**: `description.md` (switch the editor to Markdown first)
   - **Logo**: `logo-400.png`
   - **Categories**: *Map & Minimap* as the main one; *Achievements* and *Quests & Leveling* fit too.
   - **License**: GNU General Public License version 3 (GPLv3)
   - **Source**: `https://github.com/MotorWoW/ThereAndBackAgainForever`
   - **Issues**: `https://github.com/MotorWoW/ThereAndBackAgainForever/issues`
   - **Wiki**: `https://github.com/MotorWoW/ThereAndBackAgainForever/wiki`
3. **Images**: upload the `screenshot-*.jpg` files.
4. **Upload the first file by hand**: `dist/ThereAndBackAgainForever-1.9.0.zip` (from
   `python3 tools/package.py`, or the GitHub release), game version **WoW Forever** (the newest 1.60.x),
   release type *Release*, and paste the 1.9.0 section of `CHANGELOG.md` (Markdown) as its changelog.
5. The project then waits for CurseForge's moderators (they work Sunday to Thursday, 8:00–15:00 CET).

**Keep to CurseForge's rule on links:** a project page may not link straight to files to download
elsewhere. The description only points to the project's GitHub page (and the Source / Issues / Wiki
fields do the same); don't add links to the Releases page's zips or to `Install.cmd`.

If the project's address isn't `curseforge.com/wow/addons/there-and-back-again-forever`, change that
link in `README.md`, `wiki/Home.md` and `wiki/The-addon.md`.

### 4. Let GitHub upload to CurseForge from then on

1. CurseForge: **[API tokens](https://legacy.curseforge.com/account/api-tokens)** → make one (call it
   *GitHub*).
2. GitHub: **Settings → Secrets and variables → Actions**:
   - **Secrets** → *New repository secret*: `CF_API_TOKEN` = that token.
   - **Variables** → *New repository variable*: `CF_PROJECT_ID` = the project ID from the *About Project*
     box on the CurseForge page.

Without them, a release still goes to GitHub; the CurseForge step is skipped.

## Each release

1. Set the version in **both** `app/tabaf/__init__.py` (`__version__`) and
   `app/addon/ThereAndBackAgainForever/ThereAndBackAgainForever.toc` (`## Version:`).
   `tools/package.py` refuses if they differ.
2. Add a `## <version>` section at the top of `CHANGELOG.md`. It becomes the GitHub release's notes and
   the CurseForge file's changelog.
3. Check it builds: `python3 tools/package.py` (it writes `dist/`, which git ignores).
4. Commit, then tag and push:

   ```sh
   git commit -am "1.9.1"
   git tag v1.9.1
   git push && git push --tags
   ```

5. The **Release** workflow runs the tests, checks the tag matches the version, builds
   `ThereAndBackAgainForever-<v>.zip`, `tabaf-<v>-linux.tar.gz`, `tabaf-<v>-windows.zip` and
   `SHA256SUMS.txt`, makes the GitHub release with them, and uploads the addon's zip to CurseForge,
   tagged for WoW Forever. A tag with a dash (`v2.0.0-beta.1`) makes a pre-release, and a *beta* file on
   CurseForge.
6. If OpenMap's TOC `## Interface:` moves (a new WoW Forever patch), change the addon's `## Interface:`
   to match before releasing; the CurseForge upload picks the game version from it.

By hand, without GitHub: `python3 tools/package.py`, then
`CF_API_TOKEN=… CF_PROJECT_ID=… python3 tools/curseforge.py dist/ThereAndBackAgainForever-<v>.zip`
(`--dry-run` shows what it would send).
