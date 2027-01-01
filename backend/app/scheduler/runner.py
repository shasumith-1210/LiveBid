
import logging
import time

from app import create_app
from .service import process_auctions


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

app = create_app()


def run_scheduler():
    logging.info("LiveBid auction scheduler started.")

    with app.app_context():
        while True:
            try:
                result = process_auctions()

                if result["activated"] or result["completed"]:
                    logging.info(
                        "Activated: %s | Completed: %s",
                        result["activated"],
                        result["completed"]
                    )

            except Exception:
                app.logger.exception("Scheduler encountered an error.")
                from app.extensions import db
                db.session.rollback()

            time.sleep(5)


if __name__ == "__main__":
    try:
        run_scheduler()
    except KeyboardInterrupt:
        logging.info("Auction scheduler stopped.")
