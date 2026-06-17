#!/bin/bash

echo "==================================================="
echo "     AGROSAATHI GITHUB DEPLOYMENT & GIT COMMIT"
echo "==================================================="
echo

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo "[ERROR] Git is not installed or not in your PATH."
    echo "Please install Git and try again."
    exit 1
fi

REPO_URL="https://github.com/Premsagarkar/AgroSaathi.git"
echo "Target repository: $REPO_URL"
echo

# Initialize Git repository if not already done
if [ ! -d ".git" ]; then
    echo "[1/3] Initializing Git repository..."
    git init || { echo "[ERROR] Failed to initialize git repository."; exit 1; }
else
    echo "[1/3] Git repository already initialized."
fi

# Set remote URL
git remote remove origin 2>/dev/null
git remote add origin "$REPO_URL" || { echo "[ERROR] Failed to add remote origin."; exit 1; }
echo "Remote origin set to $REPO_URL"
echo

echo "[2/3] Performing 5 incremental commits to build repository history..."
echo

# COMMIT 1: Documentation and Git configurations
echo "[Commit 1/5] Staging documentation & configurations..."
git add .gitignore README.md
git commit -m "Initial commit: add .gitignore and README documentation"
echo "Done."
echo

# COMMIT 2: Core Django settings and layout
echo "[Commit 2/5] Staging core Django configuration files..."
if [ -d "PBL/AgroSathiDjango" ]; then
    git add "PBL/AgroSathiDjango/manage.py" "PBL/AgroSathiDjango/AgroSathiDjango"
    git commit -m "Add core Django project settings and URLs"
    echo "Done."
else
    echo "[SKIP] PBL/AgroSathiDjango not found."
fi
echo

# COMMIT 3: Django app views, services, and models
echo "[Commit 3/5] Staging Django application logic (agro app)..."
if [ -d "PBL/AgroSathiDjango/agro" ]; then
    git add PBL/AgroSathiDjango/requirements*.txt "PBL/AgroSathiDjango/agro"
    git commit -m "Add agro app logic, database models, and service layer integration"
    echo "Done."
else
    echo "[SKIP] agro app directory not found."
fi
echo

# COMMIT 4: Machine learning models, training scripts, and Flask app
echo "[Commit 4/5] Staging machine learning components & scripts..."
if [ -d "PBL/AgroSathi-main" ]; then
    git add "PBL/AgroSathi-main"
    git commit -m "Add machine learning models, training scripts, and Flask application"
    echo "Done."
else
    echo "[SKIP] PBL/AgroSathi-main directory not found."
fi
echo

# COMMIT 5: Startup batch scripts and scripts folder
echo "[Commit 5/5] Staging startup scripts and remaining files..."
git add .
git commit -m "Add environment helper scripts and finalize project structure"
echo "Done."
echo

# Final Check of commits
echo "Git commit log:"
git log --oneline -n 5
echo

# Pushing to GitHub
echo "[3/3] Preparing to push to GitHub (main branch)..."
echo
git branch -M main

echo "Pushing main branch to remote origin..."
git push -u origin main

if [ $? -ne 0 ]; then
    echo
    echo "[WARNING] Push failed. If you have not authenticated, please run:"
    echo "    git push -u origin main"
    echo "in your terminal to authenticate with GitHub."
else
    echo
    echo "==================================================="
    echo "     SUCCESS: AgroSaathi pushed to GitHub!"
    echo "==================================================="
fi
