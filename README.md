# UCI Leaderboard for Tronbyt

Pro road cycling results on your Tronbyt display: the top three from the latest
men's and women's WorldTour races, and a countdown to the next ones. During a
stage race it shows the latest stage and the overall standings.

![Preview](preview.gif)

![All pages](pages.png)

## Install

1. Download [uci_leaderboard.zip](https://github.com/Harv3yUpdyk3/uci-results/raw/main/uci_leaderboard.zip).
2. Upload it as a custom app on your Tronbyt server.
3. Add **UCI Leaderboard** to your display. No account or key is needed.

Settings: men, women or both, and the seconds per page. Leave **Results link**
blank. Made for 64x32 displays.

## How it works

A job in this repo reads uci.org every hour and saves `uci.json` when something
changed. The app reads only that file. How soon a result shows up depends on
when the UCI posts it; this is not live timing.

`update.py` is the job, and `app/` is the app's source.

This is an unofficial hobby project, not connected to or endorsed by the UCI.
Results and calendars come from uci.org and belong to the UCI.
