import unittest

import pandas as pd

from ml_engine.preprocessing import (
    CATEGORICAL_FEATURES,
    FAILURE_MODE_COLUMNS,
    IDENTIFIER_COLUMNS,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    load_dataset,
    make_preprocessor,
    prepare_features_and_target,
    validate_dataset,
)


class PreprocessingTests(unittest.TestCase):
    def test_source_dataset_has_expected_rows_and_failure_imbalance(self):
        frame = load_dataset()

        self.assertEqual(len(frame), 10_000)
        self.assertEqual(int(frame[TARGET_COLUMN].sum()), 339)
        self.assertEqual(int(frame.isna().sum().sum()), 0)

    def test_model_features_exclude_identifiers_and_failure_mode_flags(self):
        frame = load_dataset()
        features, target = prepare_features_and_target(frame)

        self.assertEqual(tuple(features.columns), MODEL_FEATURES)
        self.assertEqual(len(target), len(frame))
        self.assertTrue(set(IDENTIFIER_COLUMNS + FAILURE_MODE_COLUMNS).isdisjoint(features.columns))
        self.assertIn(CATEGORICAL_FEATURES[0], features.columns)
        self.assertEqual(set(NUMERIC_FEATURES).difference(features.columns), set())

    def test_preprocessor_handles_unseen_product_type(self):
        training = pd.DataFrame(
            {
                "Type": ["L", "M", "H"],
                "Air temperature [K]": [298.0, 300.0, 302.0],
                "Process temperature [K]": [308.0, 310.0, 312.0],
                "Rotational speed [rpm]": [1400, 1500, 1600],
                "Torque [Nm]": [35.0, 40.0, 45.0],
                "Tool wear [min]": [10, 20, 30],
            }
        )
        unseen = training.iloc[[0]].copy()
        unseen.loc[:, "Type"] = "X"
        preprocessor = make_preprocessor()
        preprocessor.fit(training)

        transformed = preprocessor.transform(unseen)

        self.assertEqual(transformed.shape, (1, len(NUMERIC_FEATURES) + 3))

    def test_validator_rejects_non_binary_target(self):
        frame = load_dataset().head(3).copy()
        frame.loc[frame.index[0], TARGET_COLUMN] = 2

        with self.assertRaisesRegex(ValueError, "only 0 and 1"):
            validate_dataset(frame)


if __name__ == "__main__":
    unittest.main()
