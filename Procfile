web: gunicorn --bind 0.0.0.0:8000 --workers 1 --threads 60 --timeout 90 --graceful-timeout 5 ura.web.app:app
tracker: python -m ura.tracker
leaderboard: python -m ura.jobs leaderboard
statupdate: python -m ura.jobs statupdate
wpnstatupdate: python -m ura.jobs wpnstatupdate
unrefupdate: python -m ura.jobs unrefupdate
drive: python -m ura.jobs drive
driveleaderboard: python -m ura.jobs driveleaderboard
