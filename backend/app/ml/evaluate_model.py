import json
from app.ml.predictor import ml_predictor


def main() -> None:
    metrics = ml_predictor.get_metrics()
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
