import os
import secrets
from urllib.parse import urlencode

import requests
from flask import (
    Flask,
    redirect,
    render_template,
    request,
    session,
    url_for,
    flash,
)

from flask_session import Session

from flask_wtf import FlaskForm, CSRFProtect
from wtforms import SelectField, SubmitField
from wtforms.validators import DataRequired

from dotenv import load_dotenv

# -----------------------------
# Configuration
# -----------------------------
load_dotenv()
GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET")
SECRET_KEY = os.getenv("SECRET_KEY")
BASE_URL = os.getenv("BASE_URL")
GITHUB_PAT = os.getenv("GITHUB_PAT")

app = Flask(__name__)
app.secret_key = SECRET_KEY

# Sessions
app.config.update(
    SESSION_TYPE="filesystem",
    SESSION_PERMANENT=False,
)
Session(app)

# CSRF protection
CSRFProtect(app)

# -----------------------------
# Forms
# -----------------------------
REPO_TEMPLATES = ["write-a-story", "buffer-overflows", "reverse-engineering-2024", "sandboxing"]
class SelfServiceForm(FlaskForm):
    repo = SelectField("Repository", choices=[(r, r) for r in REPO_TEMPLATES], validators=[DataRequired()])
    submit = SubmitField("Submit")

# -----------------------------
# Helpers
# -----------------------------
def _exchange_code_for_token(code: str) -> str:
    data = {
        "client_id": GITHUB_CLIENT_ID,
        "client_secret": GITHUB_CLIENT_SECRET,
        "code": code,
        "redirect_uri": BASE_URL + url_for("oauth_callback"),
    }
    resp = requests.post("https://github.com/login/oauth/access_token", data=data, headers={"Accept": "application/json"}, timeout=10)
    resp.raise_for_status()
    return resp.json()["access_token"]


def _fetch_github_username(token: str) -> str:
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    r = requests.get("https://api.github.com/user", headers=headers, timeout=10)
    r.raise_for_status()
    return r.json()["login"]

# -----------------------------
# Routes
# -----------------------------
@app.route("/cs2630-gh-self-service", methods=["GET", "POST"])
def cs2630_self_service():
    """If not logged in, kick off OAuth. If logged in, render the self‑service form.
    POST to this route to submit the selection (with CSRF via Flask‑WTF).
    """
    username = session.get("gh_username")

    if request.method == "GET" and not username:
        # Start OAuth
        state = secrets.token_urlsafe(24)
        session["oauth_state"] = state
        params = {
            "client_id": GITHUB_CLIENT_ID,
            "redirect_uri": BASE_URL + url_for("oauth_callback"),
            "state": state,
        }
        return redirect(f"https://github.com/login/oauth/authorize?{urlencode(params)}")

    # Logged in: show form or handle submission
    form = SelfServiceForm()
    if request.method == "GET":
        return render_template(
            "main.html",
            username=username,
            repos=REPO_TEMPLATES,
            form=form,
        )

    if form.validate_on_submit():
        repo = form.repo.data
        success, message = process_self_service(repo, username)
        flash(message, "success" if success else "error")
        return redirect(url_for("cs2630_self_service"))
    else:
        flash("Form error", "error")
        return render_template(
            "main.html",
            username=username,
            repos=REPO_TEMPLATES,
            form=form,
        )

@app.route("/cs2630-gh-self-service/oauth")
def oauth_callback():
    # Error from GitHub
    if "error" in request.args:
        return f"GitHub returned an error: {request.args.get('error_description') or request.args.get('error')}", 400

    code = request.args.get("code")
    state = request.args.get("state")
    if not code or not state:
        return f"Missing 'code' or 'state' in OAuth callback.", 400

    # Validate state to protect against CSRF in the OAuth flow
    expected_state = session.get("oauth_state")
    if not expected_state or not secrets.compare_digest(expected_state, state):
        return "State mismatch. Please start the sign‑in again.", 400

    # Exchange code for token, fetch username
    try:
        token = _exchange_code_for_token(code)
        username = _fetch_github_username(token)
    except Exception as e:
        return "Failed to load user", 400

    # Store login state in server‑side session
    session["gh_username"] = username

    flash("Signed in with GitHub successfully.", "success")
    return redirect(url_for("cs2630_self_service"))


@app.route("/cs2630-gh-self-service/logout")
def logout():
    session.pop("gh_username", None)
    return redirect("/")


# -----------------------------
# Placeholder: implement your processing here
# -----------------------------

def process_self_service(repo: str, username: str) -> tuple[bool, str]:
    """Replace this stub with your real processing.
    Return (success: bool, message: str).
    """
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + GITHUB_PAT
    }
    r = requests.get(f"https://api.github.com/repos/harvard-cs263/{repo}-{username}/invitations?per_page=1", headers=headers)
    if r.status_code == 404:
        return False, "Repo does not exist. If you've already accepted the assignment, please make an Ed post"
    if r.status_code >= 300:
        return False, "API call failed, please make an Ed post"
    try:
        invite_id = r.json()[0]["id"]
    except:
        return False, "There is no pending invite. You may already have access. Otherwise, please make an Ed post"
    r = requests.delete(f"https://api.github.com/repos/harvard-cs263/{repo}-{username}/invitations/{invite_id}", headers=headers)
    if r.status_code >= 300:
        return False, "API call failed, please make an Ed post"
    r = requests.put(f"https://api.github.com/repos/harvard-cs263/{repo}-{username}/collaborators/{username}", headers=headers, json={"permission": "push"})
    if r.status_code >= 300:
        return False, "API call failed, please make an Ed post"
    return True, "Check your GitHub account email for a new invitation to the repo"

