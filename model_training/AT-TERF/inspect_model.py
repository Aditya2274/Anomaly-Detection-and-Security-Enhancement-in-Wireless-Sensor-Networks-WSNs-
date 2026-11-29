
import joblib
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent

model_paths = [
    base_dir / "models" / "terf_wsn_model.joblib",
    base_dir / "results" / "terf_model.joblib"
]

for path in model_paths:

    print("\n" + "=" * 65)
    print("MODEL:", path)
    print("=" * 65)

    if not path.exists():
        print("File not found!")
        continue

    bundle = joblib.load(path)

    print("Object type:", type(bundle))

    if isinstance(bundle, dict):

        print("\nBundle keys:", list(bundle.keys()))

        for key, value in bundle.items():

            if key in ("model", "scaler"):
                print(f"\n{key} type:", type(value))

                if key == "model":
                    print("Model classes:", value.classes_)
                    print("Number of estimators:",
                          getattr(value, "n_estimators", "N/A"))

            elif key in ("features", "feature_cols", "feature_columns"):
                print(f"\n{key}:", value)

            else:
                print(f"\n{key}:", value)

    else:
        print("This file is not a dictionary bundle.")
