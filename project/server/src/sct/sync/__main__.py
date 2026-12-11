"""Sync service: runs the source refreshes on their schedule (data-sync/data)."""
from apscheduler.schedulers.blocking import BlockingScheduler

from sct.heartbeat import beat


def main() -> None:
    scheduler = BlockingScheduler(timezone="Europe/Sofia")
    scheduler.add_job(beat, "interval", seconds=15, args=["sync"])
    beat("sync")
    scheduler.start()


if __name__ == "__main__":
    main()
