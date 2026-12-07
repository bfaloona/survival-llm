# Linux test desktop

An Ubuntu desktop in a Docker container that shows in a browser tab. It lets someone with a Mac or a Windows PC run Survival LLM on Linux and look at its window. It needs Docker (Docker Desktop on a Mac or a Windows PC) and the AI engine running on the host computer. The image is about 3.5 GB. A Linux host is not supported: there the desktop cannot reach an AI engine that listens on the host's own address only, as the engine does when it is installed.

## What it shows, and what it does not

It runs the app from source on Ubuntu, with the window kinds pywebview has on Linux (GTK and Qt), or with the page in a browser. The AI engine is the host computer's, so answers come at the host's speed.

It does not test the AI engine on Linux, an install script that downloads the engine, a packaged Linux build or its self-update, or a real graphics card. The web views draw in software. The desktop runs on the host's own processor type: ARM Linux on an Apple Silicon Mac, x86 Linux on most Windows PCs.

For those, use a whole Linux computer: WSL2 on a Windows PC (its WSLg part shows Linux windows), or a virtual machine such as UTM on a Mac.

## Security

`try-linux --pr` and `try-linux OWNER/REPO BRANCH` run code that someone else wrote. Read the diff before you run it. The container limits that code less than it may seem:

- The desktop's user can become the administrator of the container without a password (`sudo`).
- The container has internet access.
- The code can reach the host's AI engine, which lets it download models to the host and delete the host's models.
- The code can reach every other service that listens on the host computer, through the name `host.docker.internal`. That includes a service that listens on the host's own address (127.0.0.1) only, such as a database or a web server you are developing.
- The code can read the library folder, and a checkout you sent with `try-linux .` earlier.

The code cannot read the host's other files, and it cannot change the library. The desktop has no password, so its port is open to the host computer only. Do not open the AI engine to the network to make the connection work.

## Use

Start the AI engine on the host. Then, from the repo folder:

```bash
docker compose --project-directory tests/linux-desktop up -d --build
```

Open https://localhost:3001 and accept the self-signed certificate. The desktop draws at the browser tab's size.

To run the checkout you are in, use a terminal on the host (Git Bash on a Windows PC):

```bash
tests/linux-desktop/try-linux .          # the window kind the code picks
tests/linux-desktop/try-linux . gtk      # or qt, or browser
tests/linux-desktop/try-linux . --fresh  # erase this target's settings first, to see first-run setup
```

`--fresh` erases the target's whole settings folder. That folder also holds the target's "Your files" folder, and a library the app downloaded when the desktop started without `LINUX_TEST_LIBRARY`. A library download then starts over.

The window opens in the desktop, and the terminal shows the app's log. A run ends when you quit the app in its window, or when the next run starts: one app runs at a time. The script copies the files git tracks into the desktop, as they are now: it runs `git stash create` for a snapshot that includes your uncommitted changes, and sends that snapshot with `git archive`. Your files, branch and stash list stay as they are. A new file goes along once you `git add` it. Files git ignores, and the `.git` folder, never reach the desktop.

To run a pull request of the upstream project, give its number. This form and the next also work in the desktop's own terminal, as `try-linux`:

```bash
tests/linux-desktop/try-linux --pr N     # takes gtk, qt, browser and --fresh too
```

GitHub keeps a pull request's commits in the upstream project, so this works after the author deletes the fork. For a branch that has no pull request, name the GitHub copy and the branch:

```bash
tests/linux-desktop/try-linux OWNER/REPO BRANCH
```

Each target gets its own checkout and settings folder (with its own "Your files" folder), and a Python environment for each window kind, under the desktop's home folder. `try-linux` marks the run as a dev copy (`SURVIVAL_LLM_DEV`), so the code under test should not replace itself with a published update. Code written before the app had that mark does not read it. The terminal names the target and its commit, and so does the window title when the code shows the dev label.

The app lists every model the host's engine holds. Inside the container the app sees Docker's memory, not the host's, so it cannot pick a model by memory the way it does on a real computer. Pick the model under **Model**.

To use a library already built on the host, start the desktop with its folder (it is mounted read-only):

```bash
LINUX_TEST_LIBRARY="$HOME/path/to/Library" docker compose --project-directory tests/linux-desktop up -d
```

In PowerShell:

```powershell
$env:LINUX_TEST_LIBRARY = "C:\path\to\Library"
docker compose --project-directory tests/linux-desktop up -d
```

Settings that fit one computer only go in `tests/linux-desktop/compose.override.yaml`. Docker Compose reads that file when it is there, and git ignores it.

To try a branch's own install script instead, clone the branch in the desktop's terminal and follow its README. The engine address is already set (`OLLAMA_HOST`).

Stop the desktop with `docker compose --project-directory tests/linux-desktop down`. Add `-v` to erase its home folder (checkouts, settings, memory notes).
