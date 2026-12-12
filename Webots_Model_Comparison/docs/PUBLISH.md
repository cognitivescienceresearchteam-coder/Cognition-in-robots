# Publish to a new GitHub repository

1. Sign in and [create an empty repository](https://github.com/new). Choose visibility after checking that you may distribute the included research PDFs, historical results and third-party assets. Leave the README, license and gitignore boxes unchecked. This package includes its own README and ignore rules. No new project license has been selected.
2. Extract the ZIP. Open a terminal in the folder containing `README.md` and `run_webots.py`. Confirm that the hidden `.github`, `.gitignore` and `.gitattributes` entries were extracted. Run these commands for a fresh repository.

```bash
git init -b main
git add .
git status --short
git diff --cached --stat
```

3. Review the staged list. Keep the trained `habit_rl.soar`, model data, controller source and world. Local environments, compiled binaries, profiling traces, new trial outputs and downloaded wheels should be absent. Review changes to any historical datasets separately. If Git needs an author, set your name and email with `git config user.name "Your Name"` and `git config user.email "your-email"`.
4. Replace the URL below with the HTTPS URL copied from your empty repository.

```bash
git commit -m "Add Webots comparison of CLARION and Soar models"
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

5. Complete GitHub authentication when prompted. Check the README on the repository home page and review all three jobs under **Actions**. A successful workflow checks models and controller stubs. Run the visual pilot locally before collecting results.

If the remote already contains commits, clone it first, copy this package into the clone including the hidden project files, review conflicts and commit on a new branch. Avoid force-pushing over existing work.
