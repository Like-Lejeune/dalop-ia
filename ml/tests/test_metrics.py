# SPDX-License-Identifier: AGPL-3.0-or-later
from ml.eval.metrics import Counts, Report, Span, accumulate, match_spans, percentile


def test_counts():
    c = Counts(tp=8, fp=2, fn=8)
    assert c.precision == 0.8
    assert c.recall == 0.5
    assert round(c.f1, 4) == 0.6154
    assert Counts().f1 == 0.0


def test_exact_vs_overlap():
    gold = [Span(0, 10, "PERSON")]
    pred = [Span(0, 8, "PERSON")]
    assert match_spans(gold, pred, "exact")["PERSON"] == Counts(tp=0, fp=1, fn=1)
    assert match_spans(gold, pred, "overlap")["PERSON"] == Counts(tp=1, fp=0, fn=0)


def test_type_must_match():
    counts = match_spans([Span(0, 9, "CM_PHONE")], [Span(0, 9, "CM_CNI")])
    assert counts["CM_PHONE"].fn == 1 and counts["CM_CNI"].fp == 1


def test_uncovered_types_excluded_from_micro_but_count_at_doc_level():
    report = Report(covered_types=frozenset({"EMAIL"}))
    accumulate(report, [Span(0, 5, "PERSON")], [], "exact")         # texte sensible manqué
    accumulate(report, [Span(0, 5, "EMAIL")], [Span(0, 5, "EMAIL")], "exact")
    accumulate(report, [], [Span(0, 3, "EMAIL")], "exact")           # fausse alerte
    assert report.micro == Counts(tp=1, fp=1, fn=0)
    assert report.doc_level.sensitive_missed == 1
    assert report.doc_level.recall == 0.5
    assert report.doc_level.false_alarm_rate == 1.0


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert percentile([], 0.95) == 0.0
