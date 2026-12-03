
# Tatweer Coastguard AI

AI-powered satellite monitoring system for detecting suspected marine pollution and visualizing affected areas.

## 1. Project Structure

| Directory | Responsibility |
|---|---|
| `satellite/` | Satellite data acquisition and preprocessing |
| `ml/` | AI model training and inference |
| `backend/` | Backend API and system integration |
| `frontend/` | Web application and visualization |
| `data/` | Sample data |
| `tests/` | Unit and integration tests |
| `docs/` | Technical documentation |

## 2. Branch Structure

```mermaid
gitGraph
    commit id: "Initial setup"
    branch feature/satellite-api
    commit id: "Satellite development"
    checkout main
    branch feature/ml-model
    commit id: "AI development"
    checkout main
    branch feature/backend
    commit id: "Backend development"
    checkout main
    branch feature/frontend
    commit id: "Frontend development"
    checkout main
    merge feature/satellite-api
    merge feature/ml-model
    merge feature/backend
    merge feature/frontend
```

- `main` — stable, integrated version of the project.
- `feature/satellite-api` — satellite data acquisition.
- `feature/ml-model` — machine learning and detection.
- `feature/backend` — backend and integration.
- `feature/frontend` — user interface.

Do not push directly to `main`. All changes must be submitted through pull requests.

## 3. Initial Setup

### Prerequisites

- Git
- Python 3.12 (recommended)
- PyCharm or VS Code
- Node.js and npm (frontend developers)

### Clone the repository

Copy the HTTPS URL from the GitHub repository.

```bash
git clone <repository-url>
cd tatweer-coastguard-ai
```

### Switch to your assigned branch

```bash
git fetch origin
git switch feature/backend
```

Replace `feature/backend` with your assigned branch.

### Create a Python virtual environment

```bash
python -m venv .venv
```

Activate the environment:

**Windows (PowerShell):**

```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

In PyCharm, select the `.venv` Python executable as the project interpreter.

### Install dependencies

```bash
python -m pip install -r requirements.txt
```

Each developer must create their own local virtual environment.

## 4. Dependency Management

Install new Python libraries using:

```bash
python -m pip install package-name
```

Add newly required libraries and their versions to `requirements.txt`.

Review dependency changes before committing them. Do not overwrite the shared requirements file with unrelated local packages.

After pulling changes, update your environment:

```bash
python -m pip install -r requirements.txt
```

Frontend dependencies are managed separately through `package.json` and `package-lock.json`.

## 5. Daily Development Workflow

### Before starting work

Ensure your working directory is clean, then:

```bash
git switch feature/backend
git pull
git fetch origin
git merge origin/main
```

Replace the branch name with your assigned branch.

### After making changes

```bash
git status
git add <changed-files>
git commit -m "feat: describe your changes"
git push
```

Commit regularly and use descriptive commit messages.

### Submit changes

1. Open the repository on GitHub.
2. Create a pull request.
3. Set `main` as the base branch.
4. Select your feature branch as the compare branch.
5. Describe and test your changes.
6. Request a review from another team member.

Merge only after approval and successful testing.

For subsequent tasks, create new feature branches from the latest `main`.

## 6. Commit Message Convention

| Prefix | Purpose |
|---|---|
| `feat:` | New functionality |
| `fix:` | Bug fix |
| `docs:` | Documentation |
| `refactor:` | Code restructuring |
| `test:` | Testing |
| `chore:` | Configuration or maintenance |

Example:

```bash
git commit -m "feat: implement satellite image retrieval"
```

## 7. Team Rules

- Work on your assigned branch and component.
- Keep your branch synchronized with `main`.
- Test your code before submitting a pull request.
- Discuss shared interface changes with the team.
- Never commit API keys, passwords or `.env` files.
- Never commit virtual environments or large datasets.
- Track tasks and bugs using GitHub Issues.
- Communicate blockers and progress regularly.

## 8. Environment Variables

If environment variables are required, copy `.env.example` to `.env` and configure your local credentials.

Only `.env.example` should be committed to GitHub.

## 9. Team

Developed for the Tatweer Hackathon.
