from sdoh_tract.acs_metadata import columns_matching_labels


def test_columns_matching_labels() -> None:
    labels = {
        "T_001E": "Estimate!!Total:",
        "T_002E": "Estimate!!No health insurance coverage!!Male:!!Under 6 years",
        "T_003E": "Margin of Error!!...",
    }
    got = columns_matching_labels(
        labels,
        ["No health insurance coverage"],
        exclude_regex=r"Margin of Error",
    )
    assert got == ["T_002E"]
