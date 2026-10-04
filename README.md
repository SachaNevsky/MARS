# MARS: Monitoring Arm Recovery after Stroke

This repo stores the code for the MARS web app, developed for the [MARS project](https://kclpure.kcl.ac.uk/portal/en/projects/developing-a-software-solution-embedded-into-electronic-health-re/).

## Prerequisites

- [Docker](https://docs.docker.com/get-started/get-docker/)
- [Node.js](https://nodejs.org/en) and [npm](https://docs.npmjs.com/downloading-and-installing-node-js-and-npm)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) - Python package manager
- [Git LFS](https://git-lfs.com/) - needed for the pipeline model checkpoint (about 170 MB)
- A bash shell

## First-time setup

1) Clone the repository
2) Run `git lfs install` and then `git lfs pull` inside the repo root
3) Run `./scripts/setup.sh` (`bash scripts/setup.sh` if you get a permission error)

    This script will:
    - Checks the prerequisites and the pipeline model checkpoint
    - Creates the `.env` file with a generated `JWT_SECRET`
    - Installs dependencies for the Python pipeline and frontend
    - Starts the Docker containers and sets up the database
    - Creates a development user: `test@test.com` / `testtest`
    - Reviews the `.env` file and change `POSTGRES_PASSWORD` / `DATABASE_URL` if needed

4) [Optional] Run `uv run --env-file .env python packages/api/scripts/demo_data.py` to generate a demo patient

## Running the app (every time)

1) Run `./scripts/start-infra.sh` - starts Docker if needed and brings up Postgres, Redis, the analysis pipeline and Adminer.
2) Then, in three separate terminals, run:
    - `./scripts/start-api.sh` - the web app API, running on https://localhost:8000
    - `./scripts/start-worker.sh` - analysis worker, queues and processes analysis jobs
    - `./scripts/start-frontend.sh` - the web app frontend, running on [https://localhost:5173](https://localhost:5173)
    - If running this via VS Code, I use the "Split terminal" option to have three terminals visible at the same time
3) Open [https://localhost:5173](https://localhost:5173)
    - To use the app from another device on the same network, check the terminal running `start-frontend.sh` for the IP address