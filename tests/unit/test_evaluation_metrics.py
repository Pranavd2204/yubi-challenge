from src.evaluation.metrics import evaluate_detection_pipeline


def test_synthetic_dataset_evaluation_metrics(db_session):
    report = evaluate_detection_pipeline(db_session)
    assert report.total_samples >= 10
    assert report.precision == 1.0
    assert report.recall == 1.0
    assert report.f1_score == 1.0
    assert report.false_positive_rate == 0.0
    assert report.policy_match_accuracy == 1.0
