"""Consensus-aware weighting for the optional fourth video detector."""


MODEL_2_WEIGHT = 0.20
MODEL_3_WEIGHT = 0.55
# Keep the uncalibrated temporal model as a supporting signal until a labeled
# in-domain benchmark establishes its reliability.
MODEL_4_MAX_WEIGHT = 0.13

# These are safety gates, not accuracy claims. Calibrate them against the
# labeled video benchmark before changing production policy.
FULL_WEIGHT_GAP = 20.0
EXCLUDE_GAP = 45.0


def combine_visual_scores(model2_fake, model3_fake, model4_fake=None):
    """Blend visual scores while preventing an unvalidated outlier from dominating.

    Model 4 gets its full weight when it broadly agrees with the established
    Model 2/3 consensus. Its influence is linearly reduced for partial
    disagreement and becomes zero for an extreme disagreement.
    """
    baseline_models = [
        (MODEL_2_WEIGHT, model2_fake),
        (MODEL_3_WEIGHT, model3_fake),
    ]
    baseline_models = [
        (weight, score)
        for weight, score in baseline_models
        if score is not None
    ]

    if not baseline_models:
        return {
            "fake_probability": None,
            "model4_weight": 0.0,
            "model4_consensus_gap": None,
            "model4_status": "unavailable",
        }

    baseline_weight = sum(weight for weight, _ in baseline_models)
    baseline = (
        sum(score * weight for weight, score in baseline_models)
    ) / baseline_weight

    if model4_fake is None:
        return {
            "fake_probability": baseline,
            "model4_weight": 0.0,
            "model4_consensus_gap": None,
            "model4_status": "unavailable",
        }

    gap = abs(model4_fake - baseline)
    # Keep the optional model at or below ~15% of the final blend even when one
    # of the baseline detectors is unavailable.
    effective_max_weight = min(
        MODEL_4_MAX_WEIGHT,
        baseline_weight * 0.15 / 0.85,
    )
    if gap <= FULL_WEIGHT_GAP:
        model4_weight = effective_max_weight
        status = "aligned"
    elif gap >= EXCLUDE_GAP:
        model4_weight = 0.0
        status = "excluded_outlier"
    else:
        retained_fraction = (EXCLUDE_GAP - gap) / (EXCLUDE_GAP - FULL_WEIGHT_GAP)
        model4_weight = effective_max_weight * retained_fraction
        status = "downweighted"

    total_weight = baseline_weight + model4_weight
    combined = (
        sum(score * weight for weight, score in baseline_models)
        + model4_fake * model4_weight
    ) / total_weight
    return {
        "fake_probability": combined,
        "model4_weight": model4_weight,
        "model4_consensus_gap": gap,
        "model4_status": status,
    }


def combine_video_level_scores(baseline_fake, model4_fake=None):
    """Blend a temporal clip score into the frame-model video consensus.

    The temporal detector is limited to ``MODEL_4_MAX_WEIGHT`` and is
    downweighted or excluded when it strongly disagrees with the baseline.
    """
    if baseline_fake is None:
        return {
            "fake_probability": None,
            "model4_weight": 0.0,
            "model4_consensus_gap": None,
            "model4_status": "unavailable",
        }

    if model4_fake is None:
        return {
            "fake_probability": baseline_fake,
            "model4_weight": 0.0,
            "model4_consensus_gap": None,
            "model4_status": "unavailable",
        }

    gap = abs(model4_fake - baseline_fake)
    if gap <= FULL_WEIGHT_GAP:
        model4_weight = MODEL_4_MAX_WEIGHT
        status = "aligned"
    elif gap >= EXCLUDE_GAP:
        model4_weight = 0.0
        status = "excluded_outlier"
    else:
        retained_fraction = (
            (EXCLUDE_GAP - gap) / (EXCLUDE_GAP - FULL_WEIGHT_GAP)
        )
        model4_weight = MODEL_4_MAX_WEIGHT * retained_fraction
        status = "downweighted"

    combined = (
        baseline_fake + model4_fake * model4_weight
    ) / (1.0 + model4_weight)
    return {
        "fake_probability": combined,
        "model4_weight": model4_weight,
        "model4_consensus_gap": gap,
        "model4_status": status,
    }
