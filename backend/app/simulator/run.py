import argparse
import logging
import random
import time

from app.core.config import get_settings
from app.simulator.engine import simulator_manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [NEXUS-SIM] %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="NEXUS Industrial Sensor Simulator")
    parser.add_argument(
        "--interval",
        type=int,
        default=settings.SIMULATOR_INTERVAL_SECONDS,
        help="Simulation interval in seconds",
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=0,
        help="Number of cycles to run (0 = run continuously until Ctrl+C)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional random seed for reproducible simulation runs",
    )
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    logger.info(
        "Starting NEXUS sensor simulator (interval=%ss, cycles=%s, seed=%s)",
        args.interval,
        args.cycles or "infinite",
        args.seed,
    )
    cycle = 0
    try:
        while True:
            cycle += 1
            count = simulator_manager.run_once()
            logger.info("Cycle %d complete: ingested %d readings & updated ML predictions.", cycle, count)
            if args.cycles > 0 and cycle >= args.cycles:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        logger.info("Simulator stopped by user.")


if __name__ == "__main__":
    main()
