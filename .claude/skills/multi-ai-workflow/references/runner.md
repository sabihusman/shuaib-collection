# Self-hosted CI runner (saves GitHub Actions minutes)
Skill version: 2026-12-18a. For C setting up CI on a new project, or moving jobs off GitHub's machines. Key in SKILL.md.

## When
- Repo is PRIVATE. Never on a public repo: outside PRs could run code on O's machine.
- O's machine is on during working hours. Off or asleep → its jobs queue; switch back for trips.
- Worth it for long jobs (browser/e2e suites, nightly). Quick checks optional.

## Safety
- The runner executes whatever code the AIs push. Private repos keep outsiders out, not a mistaken or misled AI.
- Use a Linux install (WSL distro) that exists only for the runner: no personal files, no saved logins, no SSH keys or cloud credentials.
- Docker access = full control of that install, and Docker Desktop can reach Windows drives: turn off file sharing of Windows drives for it.
- Secrets: none in the runner's environment or shell profile; jobs get only what GitHub passes them.

## O, once per machine (~15 min; tokens stay with O, never pasted to an AI)
1. Linux: on Windows, WSL Ubuntu (`wsl --install -d Ubuntu-24.04`), new user + password. Match the CPU: Snapdragon/ARM → ARM64; Intel/AMD → x64.
2. Docker Desktop → Settings → Resources → WSL integration → that Ubuntu on. In Ubuntu: `sudo usermod -aG docker $USER`, new shell, `docker ps` works.
3. One-time system packages the jobs need, so runs never need sudo. Browser suite: `sudo npx -y playwright@<a version that runs on the distro's Node> install-deps chromium`.
4. Repo → Settings → Actions → Runners → New self-hosted runner → Linux + the machine's arch. Fresh token (reload the page). In a new folder (`~/actions-runner`): the page's download + check + unpack lines, then
   `./config.sh --url <repo URL> --labels <project>-local --name <machine> --unattended --token <from the page>`
   Don't run `./run.sh`; C's startup task does.
5. Optional second runner for quick checks: own folder (`~/actions-runner-checks`), `--labels <project>-checks`, own name. Lets quick checks run alongside a long job.

## C, once per project
- CI, one PR (protected path: quote O's pick):
  - Each moved job: `runs-on: ${{ vars.<JOB>_RUNNER || 'ubuntu-latest' }}`. Unset = GitHub's machines; deleting the variable is the way back.
  - Self-hosted steps never need sudo: skip `--with-deps`-style installs when `$RUNNER_ENVIRONMENT` is `self-hosted`.
  - Long jobs that start servers/containers: an always-run cleanup step, self-hosted only, `timeout-minutes: 3`: stop only this run's processes (by PID and its children), take down its containers. The next checkout cleans the folder.
  - Review before merge (CI): unset variable changes nothing; cleanup can't fail a passing job.
- Startup task per runner: at O's login, hidden, restart on failure, no time limit. Windows: Task Scheduler running
  `wsl.exe -d <distro> -u <user> -- bash -lc 'cd ~/<runner folder> && exec ./run.sh'`.
- After the CI PR merges and `gh api repos/<repo>/actions/runners` shows the runner "online": set the variable(s), watch the first run end to end, report minutes saved to O.
- INDEX Settings "CI runners": names, labels, jobs moved, variables, how to switch back.

## Trade-offs to tell O
- Jobs wait when the machine is off/asleep. One runner = one job at a time (a second runner for quick checks helps).
- Each long run resets any local test stack on that machine (database containers).
- The machine runs the job: CPU busy, fans on, for the run's length.
- Fallback is instant: delete the repo variable.
