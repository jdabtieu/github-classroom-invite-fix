# GitHub Classroom Invite Fixer
1. In GitHub settings, create a new OAuth App. The authorization callback URL should be the same as the homepage URL, plus `/oauth`. Copy the client ID and client secret
2. In GitHub settings, create a new fine-grained Personal Access Token for the affected organization. Select All repositories, and add the "Administration" read/write premission under the repositories tab.
3. Create a `.env` file in `src/` with the following contents:
```
GITHUB_CLIENT_ID=from step 1
GITHUB_CLIENT_SECRET=from step 1
SECRET_KEY=a long randomly generated string
BASE_URL=the domain the web app lives under, without a trailing slash, e.g. http://localhost:5000
GITHUB_PAT=from step 2
```
4. Update the globals at the top of `main.py`
```
GH_ORG_NAME = "name of your GitHub organization"
REPO_TEMPLATES = ["pset template names. for example with write-a-story-STUDENTUSERNAME, use write-a-story"]
BASE_PATH = "/base-path-of-this-app"
COURSE_NAME = "course name"
```
5. Deploy with docker compose.