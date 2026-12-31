"""Ticket 21 · Seam 3, quantities must keep their own units and calendar dates."""

import pytest

from ctu_assistant.ai.answer import check_numbers_and_dates
from ctu_assistant.ai.retrieval import EvidenceItem


@pytest.mark.parametrize(
    ("claim", "matches"),
    [
        ("Khoản 2 Điều 5 yêu cầu 270 giờ chuẩn mỗi năm.", True),
        ("Khoản 2 Điều 5 yêu cầu 270 giờ chuẩn mỗi tháng.", False),
        ("Khoản 2 Điều 5 yêu cầu 270 giờ chuẩn/tháng.", False),
        ("Hỗ trợ 500.000 đồng mỗi tháng.", False),
        ("Hỗ trợ 500.000 đồng mỗi năm.", True),
        ("Mỗi năm được hỗ trợ tối đa 500.000 đồng.", True),
        ("Mỗi tháng được hỗ trợ tối đa 500.000 đồng.", False),
        ("Khoản 2 Điều 5 yêu cầu 270 ngày mỗi năm.", False),
        ("Hỗ trợ 1.500.000 đồng.", True),
        ("Hỗ trợ 1.500.000 USD.", False),
        ("Hỗ trợ 1 triệu USD.", False),
        ("Hỗ trợ 1 triệu VND.", True),
        ("Hỗ trợ 1.500.001 đồng.", False),
        ("Hỗ trợ 20%.", True),
        ("Hỗ trợ 20 đồng.", False),
        ("Thời hạn 07 ngày làm việc.", True),
        ("Thời hạn 07 ngày.", False),
        ("Thời hạn 07 tháng.", False),
        ("Thời hạn 07 ngày làm việc và 270 đồng.", False),
        ("Áp dụng từ 2026-02-01.", True),
        ("Áp dụng từ ngày 02 tháng 01 năm 2026.", False),
        ("Hỗ trợ 2026 đồng.", False),
    ],
)
def test_claim_quantities_and_dates(claim: str, matches: bool) -> None:
    quote = (
        "Định mức 270 giờ chuẩn mỗi năm. Hỗ trợ 20% tối đa 1.500.000 đồng. "
        "Thời hạn 07 ngày làm việc. Áp dụng từ ngày 01/02/2026. Tạm ứng 1 triệu VND."
        " Hỗ trợ 500.000 đồng mỗi năm."
    )
    source = EvidenceItem(
        doc_id="d",
        doc_number=None,
        doc_title="Quy định thử",
        doc_issuer="CTU",
        unit_id="u",
        unit_path="Khoản 2 Điều 5",
        version_id="v",
        valid_from="2026-02-01",
        valid_to=None,
        quote=quote,
        fragment_id="f",
        source_sha256="a" * 64,
        page=1,
        offset=0,
        length=len(quote.encode()),
        source_ref="test",
        release_id="r",
    )
    assert check_numbers_and_dates(claim, [source]) is matches


@pytest.mark.parametrize(
    ("claim", "matches"),
    [
        ("Giảng viên phải nộp báo cáo.", True),
        ("Giảng viên và sinh viên phải nộp báo cáo.", False),
        ("Giảng viên chính phải nộp báo cáo.", False),
        ("Trợ giảng phải nộp báo cáo.", False),
        ("Đối với kỹ thuật viên, phải nộp báo cáo.", False),
    ],
)
def test_all_subjects_must_be_grounded(claim: str, matches: bool) -> None:
    from ctu_assistant.ai.rules import subjects_match_source

    assert subjects_match_source(claim, "Giảng viên phải nộp báo cáo.") is matches


@pytest.mark.parametrize(
    ("claimed", "stated"),
    [
        ("Giảng viên", "Giảng viên chính"),
        ("Trưởng khoa", "Phó trưởng khoa"),
        ("Cán bộ", "Cán bộ hợp đồng"),
        ("Giảng viên hợp đồng", "Chuyên viên hợp đồng"),
    ],
)
def test_specific_group_does_not_authorize_a_different_group(claimed: str, stated: str) -> None:
    from ctu_assistant.ai.rules import subjects_match_source

    assert not subjects_match_source(f"{claimed} phải nộp báo cáo.", f"{stated} phải nộp báo cáo.")


@pytest.mark.parametrize("group", ["giảng viên", "cán bộ", "học viên"])
def test_an_excluded_group_cannot_become_the_subject(group: str) -> None:
    from ctu_assistant.ai.rules import subjects_match_source

    assert not subjects_match_source(
        f"{group.capitalize()} phải nộp báo cáo.", f"Người không phải là {group} phải nộp báo cáo."
    )


@pytest.mark.parametrize(
    ("suffix", "independent"),
    [
        ("; mức này chỉ dành cho trường hợp đặc biệt.", False),
        ("; việc này trong trường hợp đặc biệt bị tạm ngừng.", False),
        ("; việc chi trả trong trường hợp đặc biệt bị tạm ngừng.", False),
        (". Trong trường hợp đặc biệt, thực hiện theo hướng dẫn khác.", False),
        ("; việc hỗ trợ tài liệu trong trường hợp đặc biệt thực hiện theo hướng dẫn khác.", False),
        (
            "; việc miễn giảm giờ chuẩn trong trường hợp đặc biệt thực hiện theo quy định hiện hành.",
            True,
        ),
        (
            ". Việc miễn giảm giờ chuẩn trong trường hợp đặc biệt thực hiện theo quy định hiện hành.",
            True,
        ),
    ],
)
def test_a_second_clause_cannot_silently_limit_the_first(suffix: str, independent: bool) -> None:
    from ctu_assistant.ai.rules import preserves_case_condition

    first = "Hỗ trợ tài liệu là 300.000 đồng mỗi học kỳ"
    assert preserves_case_condition(first + ".", first + suffix) is independent


def test_tenure_and_probation_cannot_be_dropped_from_an_entitlement() -> None:
    from ctu_assistant.ai.rules import preserves_case_condition

    source = (
        "Viên chức giảng dạy có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự "
        "được hưởng phụ cấp thâm niên là 1.000.000 đồng mỗi tháng."
    )
    assert preserves_case_condition(source, source)
    assert not preserves_case_condition(
        "Viên chức giảng dạy được hưởng phụ cấp thâm niên là 1.000.000 đồng mỗi tháng.",
        source,
    )


@pytest.mark.parametrize(
    "text",
    [
        "Cán bộ được nghỉ 03 ngày mỗi năm.",
        "Giảng viên được Hội đồng khoa học đánh giá xuất sắc được thưởng hội đồng 1.500.000 đồng.",
    ],
)
def test_entitlement_requires_advice_even_for_a_general_lookup(text: str) -> None:
    from ctu_assistant.ai.answer import needs_disclaimer
    from ctu_assistant.ai.public import Claim

    claim = Claim(
        claim_id="leave",
        kind="summary",
        text=text,
        evidence_refs=["v"],
    )
    assert needs_disclaimer([claim], ["lookup_content"])
    assert not needs_disclaimer([claim.model_copy(update={"kind": "quote"})], ["lookup_content"])


def test_verifier_can_review_a_paraphrase_that_retains_an_exception() -> None:
    from ctu_assistant.ai.rules import preserves_case_condition

    source = "Cán bộ được hỗ trợ đi lại, trừ trường hợp đã được thanh toán."
    assert preserves_case_condition(
        "Cán bộ được hỗ trợ đi lại, trừ khi đã được thanh toán.", source
    )
    assert not preserves_case_condition("Cán bộ được hỗ trợ đi lại.", source)
