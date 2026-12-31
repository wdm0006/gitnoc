GitNOC
======

![Metrics Example](https://raw.githubusercontent.com/wdm0006/gitnoc/master/img/metrics_example.png)

A simple dashboard with Git statistics for teams and organizations. 
Currently in development, but somewhat operational. Is heavily
based on git-pandas.  The general architecture is:

 * Flask for the app itself
 * nvd3 for visualizations and stuff
 * datatables for tables
 * rq and redis for background tasks
 * Docker and docker-compose
 
The aim is to have a simple UI that can run on local host and visualize the interesting project-level analytics made possible
by git-pandas. Current functionality is:

 * Multiple settings profiles configurable, in each profile, you can set:
    * a git repository or group of git repositories to analyze
    * a set of file extensions to analyze
    * a set of directories to ignore outright
 * Cumulative Blame (processing done in the background, can be slow for large repos)   
    * organized by committer
    * organized by repository (if you have more than one repository in the profile)
 * File change rates (Risk measures)
    * net change rate (total insertions - total deletions over time)
    * abs change rate (total insertions + total deletions over time)
    * edit rate (abs change rate - net change rate)
    * coverage (if available)
    * LOC
    * Number of unique committers
 * Metrics Tab
    * Leader board for top weekly committers, extensions, and repositories
    * Aggregated punchcard for all projects in profile
    
In the future we aim to add more project level type of analysis for helping to manage groups of people all working in 
multiple git repositories towards some (hopefully) common goal.

TODO:

 * When no data is found for graphs, put something telling the user that on screen
 * When new data is being computed, put something telling the user that on screen
 * 
 
How to Use
==========

Docker Compose is used to orchestrate the web app, worker, and Redis. With a
current Docker installation, start the whole stack from the checkout with:

    export GITNOC_SECRET_KEY="$(uv run --no-project python -c 'import secrets; print(secrets.token_hex(32))')"
    docker compose up --build

Keep this secret stable across restarts and share it between web and worker.
Docker startup rejects a missing or empty `GITNOC_SECRET_KEY`. Changing it
invalidates existing sessions and CSRF tokens. Local development (`server-dev`)
uses a temporary random key with a warning when the variable is absent; set the
variable there too if sessions should survive restarts.

Then open http://localhost:5050.

GitNOC has no login, so Compose publishes the port on `127.0.0.1` only and the
app answers only requests addressed to `localhost` or `127.0.0.1`. To serve it
under another name, put an authenticating proxy in front and list the hostnames
in `GITNOC_TRUSTED_HOSTS` (comma separated).

This won't have access to the local file system, so will only work with
remote git repos. Future work is around making that process nicer, with
things like rsa-key integration and the like.

Screenshots
===========

![Metrics Example](https://raw.githubusercontent.com/wdm0006/gitnoc/master/img/metrics_example.png)

![Cumulative Blame Example](https://raw.githubusercontent.com/wdm0006/gitnoc/master/img/cumulative_blame_example.png)

![Risk Example](https://raw.githubusercontent.com/wdm0006/gitnoc/master/img/risk_example.png)

![Profile Select Example](https://raw.githubusercontent.com/wdm0006/gitnoc/master/img/profile_select_example.png)

![Settings Example](https://raw.githubusercontent.com/wdm0006/gitnoc/master/img/settings_example.png)