from faktacuil.steps.plan import group_of


def test_group_of_reserves_cta_and_ignores_blank_subject():
    base = {"beat": 2}
    assert group_of({**base, "subject": "Hook"}) == ("subject-hook", "Hook")
    assert group_of({**base, "subject": "CTA"}) == ("subject-cta", "CTA")
    assert group_of({**base, "subject": "   "}) == ("beat-3", "beat 3")
    assert group_of({**base, "subject": "kucing", "cta": True}) == ("cta", "CTA")
