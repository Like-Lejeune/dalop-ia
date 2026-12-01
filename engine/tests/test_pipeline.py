# SPDX-License-Identifier: AGPL-3.0-or-later
from dlp_engine import Engine, Finding, Severity, redact, restore
from dlp_engine.fusion import merge, risk_score
from dlp_engine.layers.ner import GlinerDetector, chunk_text


def f(type_, start, end, score=0.9, layer=1, severity=Severity.HIGH) -> Finding:
    return Finding(type=type_, start=start, end=end, score=score, layer=layer, severity=severity)


def test_merge_prefers_rules_over_ner():
    rules = f("EMAIL", 0, 20, layer=1, severity=Severity.MEDIUM)
    ner = f("PERSON", 0, 10, layer=2, severity=Severity.HIGH, score=0.99)
    assert merge([ner, rules]) == [rules]


def test_merge_prefers_longer_span_at_same_severity():
    iban = f("IBAN", 0, 33, severity=Severity.CRITICAL, score=0.95)
    rib = f("CM_RIB", 5, 33, severity=Severity.CRITICAL, score=1.0)
    assert merge([rib, iban]) == [iban]


def test_merge_keeps_disjoint_sorted():
    a, b = f("EMAIL", 10, 20), f("PERSON", 0, 5)
    assert merge([a, b]) == [b, a]


def test_risk_score():
    assert risk_score([]) == 0.0
    assert risk_score([f("X", 0, 1, score=0.5, severity=Severity.CRITICAL)]) == 0.5


def test_redaction_is_consistent_and_reversible():
    text = "Jean Mbarga appelle Jean Mbarga au 699123456"
    findings = [
        f("PERSON", 0, 11),
        f("PERSON", 20, 31),
        f("CM_PHONE", 35, 44),
    ]
    result = redact(text, findings)
    assert result.text == "[PERSONNE_1] appelle [PERSONNE_1] au [TELEPHONE_1]"
    assert restore(result.text, result.mapping) == text


def test_session_shares_tokens_across_texts():
    from dlp_engine import RedactionSession

    session = RedactionSession()
    a = session.redact("Client : Jean Mbarga", [f("PERSON", 9, 20)])
    b = session.redact("Rappeler Jean Mbarga puis Awa Bello", [f("PERSON", 9, 20), f("PERSON", 26, 35)])
    assert a == "Client : [PERSONNE_1]"
    assert b == "Rappeler [PERSONNE_1] puis [PERSONNE_2]"
    assert session.restore("[PERSONNE_2] a payé") == "Awa Bello a payé"


def test_restore_handles_tokens_with_common_prefix():
    mapping = {"[PERSONNE_1]": "A", "[PERSONNE_10]": "B"}
    assert restore("[PERSONNE_10] et [PERSONNE_1]", mapping) == "B et A"


def test_chunk_text_offsets_cover_text():
    text = " ".join(f"mot{i}" for i in range(2000))
    chunks = chunk_text(text, max_chars=500, overlap=50)
    assert chunks[0][0] == 0
    for offset, chunk in chunks:
        assert text[offset : offset + len(chunk)] == chunk
    assert chunks[-1][0] + len(chunks[-1][1]) == len(text)


class FakeGliner:
    """Simule GLiNER : repère « Jean Mbarga » à chaque occurrence."""

    def predict_entities(self, text, labels, threshold=0.5):
        out, start = [], text.find("Jean Mbarga")
        while start != -1:
            out.append({"start": start, "end": start + 11, "label": "person", "score": 0.93, "text": "Jean Mbarga"})
            start = text.find("Jean Mbarga", start + 1)
        return out


def test_engine_with_ner_layer_and_layer_selection():
    engine = Engine([*Engine().detectors, GlinerDetector(model=FakeGliner(), model_name="fake")])
    text = "Virement de 50 000 FCFA à Jean Mbarga"
    full = engine.scan(text, with_redaction=True)
    assert [x.type for x in full.findings] == ["AMOUNT", "PERSON"]
    assert full.redaction.text == "Virement de [MONTANT_1] à [PERSONNE_1]"
    assert engine.available_layers == [1, 2]
    assert [x.type for x in engine.scan(text, layers=[1]).findings] == ["AMOUNT"]


def test_ner_offsets_in_long_text():
    detector = GlinerDetector(model=FakeGliner(), model_name="fake", max_chars=300)
    text = ("bla " * 200) + "Jean Mbarga" + (" bla" * 200)
    found = {(x.start, x.end) for x in detector.detect(text)}
    assert (800, 811) in found
