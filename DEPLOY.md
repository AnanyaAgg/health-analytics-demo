# Deploy this demo publicly (free, ~5 minutes)

Because **all data is synthetic**, the repo can be **public** and no password or
secrets are needed. This is the easy path.

## Step 1 — Push to GitHub (public is fine)
Create a new repo on github.com (e.g. `health-analytics-demo`, **Public**), then:

```bash
cd ~/mira-health-demo
git remote add origin https://github.com/<your-username>/health-analytics-demo.git
git branch -M main
git push -u origin main
```

## Step 2 — Deploy on Streamlit Community Cloud
1. Go to **https://share.streamlit.io** and sign in with GitHub (free).
2. Click **New app** → **Deploy from repo**.
3. Fill in:
   - **Repository:** `<your-username>/health-analytics-demo`
   - **Branch:** `main`
   - **Main file path:** `src/app.py`
4. Click **Deploy**.

After ~1–2 minutes you get a public URL like
`https://health-analytics-demo.streamlit.app` — **send that to anyone.**
No login, no password: it just opens.

## Updating it later
Any push to `main` auto-redeploys:

```bash
git add -A && git commit -m "update" && git push
```

## Notes
- The whole app regenerates its synthetic data at load with fixed seeds, so
  everyone sees the same numbers.
- Free tier sleeps after inactivity; the first visit after a nap takes ~30s to
  wake, then it's fast.
