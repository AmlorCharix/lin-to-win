# Upload this project to GitHub

This folder is a clean copy of the project for publishing. It includes the app, tests, packaging files, documentation, CI workflow, Wine source needed by the build script, and the supplied WinBoat source as a reference only. Lin-to-Win does not use WinBoat's VM or container code. The folder intentionally has no `.git` directory or generated build/package output.

Create an empty repository on GitHub, then open a terminal in this folder and run:

```bash
git init -b main
git add .
git add --chmod=+x -- app/lin-to-win scripts/build-wine.sh scripts/package.sh scripts/qa-linux.sh scripts/stage-app.sh scripts/test-wine.sh
git commit -m "Initial Lin-to-Win project"
git remote add origin https://github.com/YOUR-NAME/YOUR-REPOSITORY.git
git push -u origin main
```

Replace the remote URL with the URL GitHub gives you. Keep all original Wine and WinBoat license and notice files when publishing.
