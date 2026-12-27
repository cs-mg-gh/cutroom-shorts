# Publish under your GitHub account

This is a repository-ready source tree, not a published repository. No credentials or tokens are required by Cutroom itself. GitHub publishing needs your own signed-in account.

1. Review source and docs. Check that no user footage, exports, credentials or private files are present. Decide a source-code license before granting reuse rights; there is no license assigned automatically.
2. From the extracted folder, run:

```bash
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Prepare Cutroom 2.1.1 engineering portfolio"
```

3. On GitHub, create a *new* repository named cutroom (public if you are comfortable with anyone seeing the code). Leave README, license and gitignore initialization unchecked. Replace YOUR_USERNAME with your actual GitHub username:

```bash
git remote add origin https://github.com/YOUR_USERNAME/cutroom.git
git push -u origin main
```

Authenticate using GitHub's supported flow if requested. Alternatively, with the GitHub CLI installed and authenticated: `gh repo create cutroom --public --source=. --remote=origin --push`. Do not paste tokens into chat or commit them.

4. Open the Actions tab and inspect the CI run. Local tests are verified, but hosted CI is not until GitHub executes it.
5. Review the public repository and use its actual URL on your resume. Add a version tag if desired (`git tag v2.1.1-portfolio`; `git push origin v2.1.1-portfolio`).

Be prepared to explain any AI assistance and demonstrate what you personally understand and have verified. Do not claim deployed hosting, completed CI runs, or measured gains before they exist.
