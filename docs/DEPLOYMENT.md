# Deployment guide

Status: this repository has been built and tested locally, including with `vercel dev`. It has **not** been deployed by its author tooling; follow the steps below and run the checklist.

## 1. Upload to GitHub
1. Unzip the project.
2. On github.com, create a new empty repository called `urbanops-ai` (no README).
3. In a terminal inside the unzipped folder:
```bash
git init
git add .
git commit -m "UrbanOps AI MVP"
git branch -M main
git remote add origin https://github.com/<your-username>/urbanops-ai.git
git push -u origin main
```
No terminal? Use GitHub Desktop: "Add local repository", create the repository, then "Publish".
Keep the folder structure and the hidden files (`.gitignore`, `backend/.python-version`).

## 2. Deploy on Vercel (one project, recommended)
Uses [Vercel Services](https://vercel.com/docs/services), which is in beta.
1. vercel.com → **Add New → Project** → import `urbanops-ai`.
2. Leave **Root Directory** as the repository root. `vercel.json` defines both services. If Vercel offers a framework choice, choose **Services**.
3. Optional: add `ANTHROPIC_API_KEY` under Environment Variables.
4. **Deploy**. After changing a variable later, redeploy.

## Fallback: two Vercel projects
Use this if the Services build fails. Import the same repository twice.
1. Project A: Root Directory `backend` (FastAPI). Add the API key here. Deploy and copy its URL.
2. Project B: Root Directory `frontend` (Next.js). Set `BACKEND_URL` to project A's URL. Deploy.

The browser still calls `/api/*` on project B, so no CORS setup is needed. Project A must be publicly reachable (check Deployment Protection).

## 3. Production checklist
- [ ] `/api/health` returns `"status":"ok"`, and `llm_configured` matches your setup
- [ ] Overview: all eight KPI cards show values; each filter changes them
- [ ] Each chart's Table button works
- [ ] Demand & Supply: heatmap, category filter and market comparison work
- [ ] Simulator: +5 partners in Sector 56 shows about 72% → 84%; Reset works
- [ ] Simulator: borrowing from a nearby market changes the city columns
- [ ] Copilot: all seven suggested questions answer
- [ ] With a key: answers are labelled as written by a language model
- [ ] Phone width: no sideways page scrolling
- [ ] The "simulated data" disclaimer is visible

## Troubleshooting
| Symptom | Check |
|---|---|
| Pages load but show "Could not load data" | Open `/api/health`. In two-project mode check `BACKEND_URL`, then redeploy |
| Copilot says the AI service did not respond | Key, billing, model name; see the function logs |
| First request is slow | Normal cold start |

## Costs and safety
Vercel's Hobby plan is for non-commercial use. The API key is billed by Anthropic separately from any Claude subscription. The copilot is public once deployed, so set a monthly spending limit.
