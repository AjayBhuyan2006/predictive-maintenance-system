# Publishing to GitHub (Windows)

1. Install [Git](https://git-scm.com/download/win), then reopen the terminal and check `git --version`.
2. On github.com choose **New repository**, name it `predictive-maintenance-system`, start with **Private**, and do
   **not** add a README, .gitignore or licence.
3. In the project folder:

```
git config --global user.name "Your Name"
git config --global user.email "your-github-noreply-address"
git init
git add .
git status
```

The no-reply address is shown under GitHub Settings → Emails; it keeps your personal email out of the history.

4. **Read the `git status` list before committing.** It must not contain `.env`, `frontend/.env`, `venv`,
   `node_modules`, a `.dump` file or anything personal. To unstage one: `git rm -r --cached <name>`, then add it to
   `.gitignore`.
5. Commit and push (replace `YOUR-USERNAME`):

```
git commit -m "Predictive maintenance system"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/predictive-maintenance-system.git
git push -u origin main
```

A browser window opens to sign in. GitHub does not accept your account password on the command line.

**Later changes:** `git add .`, `git status`, `git commit -m "what changed"`, `git push`.

**Problems**

- `remote origin already exists`: `git remote set-url origin <url>`.
- Push rejected because the remote has commits: you added files when creating the repository. Run
  `git pull --rebase origin main`, then push again.
- A secret was pushed: change the password at once. Deleting the file in a later commit does not remove it from history.

**Before making it public:** check the notebooks' outputs for personal paths; choose a licence (without one, others
have no permission to reuse the code); keep the dataset attribution in the README (CC BY 4.0).
