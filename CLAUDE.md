# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository state

This is a course/lab workspace with no application code yet. It contains only:

- `labs.pdf` — the lab instructions for the course (the commit message calls it "pdf met instructies"). Treat it as the source of truth for what to build; read it before starting any lab. Note that PDF page rendering needs `pdftoppm` (poppler), which is not installed on this machine.
- `venv/` — a Python 3.15 virtual environment (Windows layout: `venv/Scripts`, not `venv/bin`). It is not listed in a `.gitignore` (none exists), so avoid `git add -A` / `git add .` without excluding it.

There are no build, lint, or test commands, and no source architecture to describe. Update this file once lab code is added.

## Environment

- Platform: Windows 11 with Git Bash. Activate the venv with `source venv/Scripts/activate`.
- Install dependencies with `venv/Scripts/python -m pip install <pkg>`.
